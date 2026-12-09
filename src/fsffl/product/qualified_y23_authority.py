"""Draft selector for one Y2/Y3 snapshot across Forecast consumers.

Only the admitted working-generation owner may assemble this selection, after
the existing scoped reader validates the saved candidate and its native
support. This module never acquires data, changes persistence or runs a fit.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from math import isclose, isfinite
from types import MappingProxyType

from fsffl.forecast.future_contract import (
    CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE as POINTS,
    FutureForecastContract,
    FuturePlayerHorizonForecast,
)
from fsffl.forecast.native_y23_distribution import NativeY23Distribution
from fsffl.persistence.contracts import canonical_fingerprint

from .qualified_y23_continuity import VERSION


_HORIZONS = frozenset((2, 3))
_SELECTION = "sitewide-annual-forecast-selection-v1"
_LEGACY_EVIDENCE = "y23:retained-incumbent:"


@dataclass(frozen=True)
class AnnualValuationForecast:
    contract: FutureForecastContract
    native_support: Mapping[tuple[str, int], NativeY23Distribution]
    fingerprint: str


@dataclass(frozen=True)
class SelectedAnnualForecast:
    contract: FutureForecastContract
    mode: str
    fingerprint: str
    native_support: Mapping[tuple[str, int], NativeY23Distribution] = field(
        default_factory=lambda: MappingProxyType({}), repr=False,
    )

    owner_scope: str | None = None

    def for_valuation(self, player_ids: frozenset[str]) -> AnnualValuationForecast:
        """Restrict to an existing valuation cohort without choosing new rows."""
        rows = tuple(row for row in self.contract.forecasts
                     if row.player_id in player_ids and row.year_index in _HORIZONS)
        represented = {(row.player_id, row.year_index) for row in rows}
        if represented != {(pid, horizon) for pid in player_ids for horizon in _HORIZONS}:
            raise ValueError("The selected annual Forecast does not cover this valuation cohort")
        scoped_native = {key: value for key, value in self.native_support.items()
                         if key in represented}
        return AnnualValuationForecast(
            self.contract.model_copy(update={"forecasts": rows}),
            MappingProxyType(scoped_native),
            self.fingerprint,
        )

    def source_for(self, player_id: str, year_index: int) -> str | None:
        if year_index not in _HORIZONS:
            return None
        row = next(iter(r for r in self.contract.rows_for_player(player_id)
                        if r.year_index == year_index), None)
        if row is None:
            return "unavailable"
        return "qualified" if row.model_version == VERSION else "previous_forecast"


def _index(contract: FutureForecastContract):
    return {(row.player_id, row.year_index): row for row in contract.forecasts}


def _label_incumbent(row: FuturePlayerHorizonForecast) -> FuturePlayerHorizonForecast:
    if (row.evidence_path or "").startswith(_LEGACY_EVIDENCE):
        return row
    return row.model_copy(update={"evidence_path": _LEGACY_EVIDENCE + (row.evidence_path or "no-path")})


def select_annual_forecast(
    incumbent: FutureForecastContract,
    qualified: FutureForecastContract | None,
    *,
    native_support: Mapping[tuple[str, int], NativeY23Distribution],
    exact_source_identity: str | None,
) -> SelectedAnnualForecast:
    """Join without mixing forecasts for one player or substituting other years.

    Missing qualified State uses one preceding policy across consumers. Once
    a candidate exists, a mismatched support or scoring coordinate instead
    rejects the attempted publication; the existing generation remains intact.
    The caller must supply the exact admitted artifact identity, not a UI
    value or unverified request identifier.
    """

    if incumbent.scoring_coordinate != POINTS:
        raise ValueError("Site-wide annual authority requires connected league points")
    if any(r.model_version == VERSION for r in incumbent.forecasts):
        raise ValueError("Incumbent may not depend on the candidate being selected")
    if qualified is None:
        if native_support or exact_source_identity:
            raise ValueError("Native support has no owned Forecast")
        return SelectedAnnualForecast(
            incumbent, "previous_forecast",
            canonical_fingerprint(_SELECTION, "previous", incumbent.model_dump(mode="json")),
        )
    if (
        not exact_source_identity or not exact_source_identity.strip()
        or qualified.forecast_model_version != VERSION
        or qualified.scoring_coordinate != incumbent.scoring_coordinate
        or qualified.evaluation_season != incumbent.evaluation_season
    ):
        raise ValueError("Unqualified annual Forecast identity or scoring coordinate")

    base = _index(incumbent)
    admitted = _index(qualified)
    approved_keys = {key for key, row in admitted.items() if row.model_version == VERSION}
    if not approved_keys or approved_keys != set(native_support):
        raise ValueError("Saved qualified rows require complete matching native support")
    row_hashes = []
    for player_id in {p for p, _ in admitted}:
        pair = tuple(admitted.get((player_id, y)) for y in sorted(_HORIZONS))
        if (any(r is None for r in pair)
                or pair[0].position != pair[1].position
                or len({r.model_version == VERSION for r in pair}) != 1):
            raise ValueError("Site-wide authority requires coherent player Y2/Y3 pairs")
    for key, row in sorted(admitted.items()):
        if row.year_index not in _HORIZONS:
            raise ValueError("Qualified annual authority cannot replace another horizon")
        legacy = base.get(key)
        if legacy is not None and legacy.position != row.position:
            raise ValueError("Qualified annual authority does not match player position")
        if key in approved_keys:
            support = native_support[key]
            if (not isfinite(support.expected_points) or not isclose(
                support.expected_points, row.central_expectation, rel_tol=0, abs_tol=1e-8,
            )):
                raise ValueError("Native support differs from saved annual Forecast mean")
            # Per-row digest prevents extra support graphs from entering the
            # presentation contract or being serialized together in memory.
            row_hashes.append(canonical_fingerprint(key, support.points, support.probabilities))
        elif not (row.evidence_path or "").startswith(_LEGACY_EVIDENCE):
            raise ValueError("Remaining annual rows must be explicitly labeled fallback")
    combined = {
        key: (_label_incumbent(row) if key[1] in _HORIZONS else row)
        for key, row in base.items()
    }
    combined.update(admitted)
    contract = FutureForecastContract(
        evaluation_season=incumbent.evaluation_season,
        scoring_coordinate=incumbent.scoring_coordinate,
        forecast_model_version=VERSION,
        forecast_source=_SELECTION,
        forecasts=tuple(combined[key] for key in sorted(combined)),
        provenance={
            **qualified.provenance,
            "selected_snapshot": _SELECTION,
            "qualified_source_identity": exact_source_identity,
            "preserved_other_horizon_model": incumbent.forecast_model_version,
        },
    )
    return SelectedAnnualForecast(
        contract, "qualified",
        canonical_fingerprint(_SELECTION, exact_source_identity,
                              contract.model_dump(mode="json"), row_hashes),
        MappingProxyType(dict(native_support)),
    )


def complete_incumbent_roster_pairs(
    incumbent: FutureForecastContract, expanded: FutureForecastContract,
    *, eligible_players: frozenset[str], admitted_players: frozenset[str],
) -> FutureForecastContract:
    """Add only complete prior-model roster pairs absent from both authorities."""
    if (expanded.evaluation_season != incumbent.evaluation_season
            or expanded.scoring_coordinate != incumbent.scoring_coordinate):
        raise ValueError("Expanded prior roster forecast does not match annual scoring")
    existing = set(incumbent.player_ids) | admitted_players
    candidates = eligible_players - existing
    rows = _index(expanded)
    chosen = []
    for pid in sorted(candidates):
        pair = [rows.get((pid, y)) for y in sorted(_HORIZONS)]
        if any(row is None for row in pair):
            continue
        if pair[0].position != pair[1].position or any(row.model_version == VERSION for row in pair):
            raise ValueError("Expanded annual fallback must come from the previous model")
        chosen.extend(_label_incumbent(row) for row in pair)
    return incumbent.model_copy(update={"forecasts": (*incumbent.forecasts, *chosen)})


def annual_owner_scope(runtime) -> str | None:
    """Bind a selection to one exact runtime; not a publication pointer."""
    state = runtime.league_state
    if state is None:
        return None
    evidence = getattr(runtime, "forecast_evidence", None)
    captured = getattr(getattr(evidence, "runtime_result", None), "evaluation_as_of", None)
    return canonical_fingerprint(
        "annual-forecast-owner-scope-v1", runtime.user_id,
        state.league.league_id, state.state_id,
        getattr(runtime, "selected_team_id", None),
        state.league.rules.model_dump(mode="json"), getattr(evidence, "model_version", None),
        captured.isoformat() if captured is not None else None,
    )


def prepare_admitted_annual_forecast(
    persistence, runtime, incumbent: FutureForecastContract, *, owns_state,
) -> SelectedAnnualForecast | None:
    """Assemble once under the existing background publication admission.

    Return nothing after ownership is lost. If an approved sidecar exists but
    cannot be reconstructed, reject the new generation rather than letting one
    consumer fall back independently. No writes or provider acquisition.
    """
    from .qualified_y23_provider import rehydrate_owned_y23_native_support

    scope = annual_owner_scope(runtime)
    if scope is None or not owns_state(runtime):
        return None
    replay = rehydrate_owned_y23_native_support(
        persistence, runtime, require_complete_if_present=True,
    )
    if replay is None:
        selected = select_annual_forecast(
            incumbent, None, native_support={}, exact_source_identity=None,
        )
    else:
        selected = select_annual_forecast(
            incumbent, replay.contract, native_support=replay.by_player_year,
            exact_source_identity=replay.exact_source_identity,
        )
    return replace(selected, owner_scope=scope) if owns_state(runtime) else None
