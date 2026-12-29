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
from fsffl.forecast.models import ForecastObservation
from fsffl.persistence.contracts import ArtifactKey, ReusableArtifactRecord, canonical_fingerprint, utc_now

from .qualified_y23_continuity import VERSION


_HORIZONS = frozenset((2, 3))
_SELECTION = "sitewide-annual-forecast-selection-v2"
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
    approved_expanded_year_one: tuple[ForecastObservation, ...] = field(default=(), repr=False)
    coverage_later_archive: Mapping[str, str] | None = field(default=None, repr=False)
    coverage_revision: bool = False
    # Short-lived operator evidence for the first build only. No scored
    # economic values, launch secrets or research rows enter the display.
    coverage_inputs: Mapping[str, object] | None = field(default=None, repr=False)

    def for_valuation(self, player_ids: frozenset[str]) -> AnnualValuationForecast:
        """Restrict to an existing valuation cohort without choosing new rows."""
        rows = tuple(row for row in self.contract.forecasts
                     if row.player_id in player_ids and row.year_index in _HORIZONS)
        represented = {(row.player_id, row.year_index) for row in rows}
        if not represented:
            raise ValueError("The canonical annual Forecast does not cover this valuation cohort")
        covered = {pid for pid, _ in represented}
        if represented != {(pid, horizon) for pid in covered for horizon in _HORIZONS}:
            raise ValueError("The canonical annual Forecast has an incomplete valuation pair")
        scoped_native = {key: value for key, value in self.native_support.items()
                         if key in represented}
        if scoped_native.keys() != represented:
            raise ValueError("Canonical valuation cohort lacks exact native forecast support")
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
        return "qualified" if row.model_version == VERSION else "unavailable"


def _index(contract: FutureForecastContract):
    return {(row.player_id, row.year_index): row for row in contract.forecasts}


def select_annual_forecast(
    incumbent: FutureForecastContract | None,
    qualified: FutureForecastContract | None,
    *,
    native_support: Mapping[tuple[str, int], NativeY23Distribution],
    exact_source_identity: str | None,
) -> SelectedAnnualForecast:
    """Publish only modeled pairs from the owned Y2/Y3 policy.

    Legacy scored sidecars may still contain old preview rows. Validate their
    shape but never publish those rows as live forecasts or valuation inputs.
    The preceding contract can supply other horizons and position validation.
    """

    if incumbent is not None and incumbent.scoring_coordinate != POINTS:
        raise ValueError("Site-wide annual authority requires connected league points")
    if incumbent is not None and any(r.model_version == VERSION for r in incumbent.forecasts):
        raise ValueError("Incumbent may not depend on the candidate being selected")
    if qualified is None:
        if native_support or exact_source_identity:
            raise ValueError("Native support has no owned Forecast")
        raise ValueError("No canonical Y2/Y3 Forecast is available for this State")
    if (
        not exact_source_identity or not exact_source_identity.strip()
        or qualified.forecast_model_version != VERSION
        or qualified.scoring_coordinate != POINTS
        or (incumbent is not None and qualified.evaluation_season != incumbent.evaluation_season)
    ):
        raise ValueError("Unqualified annual Forecast identity or scoring coordinate")

    base = _index(incumbent) if incumbent is not None else {}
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
    combined = {key: row for key, row in base.items() if key[1] not in _HORIZONS}
    combined.update({key: admitted[key] for key in approved_keys})
    contract = FutureForecastContract(
        evaluation_season=qualified.evaluation_season,
        scoring_coordinate=qualified.scoring_coordinate,
        forecast_model_version=VERSION,
        forecast_source=_SELECTION,
        forecasts=tuple(combined[key] for key in sorted(combined)),
        provenance={
            **qualified.provenance,
            "selected_snapshot": _SELECTION,
            "qualified_source_identity": exact_source_identity,
            "preserved_other_horizon_model": incumbent.forecast_model_version if incumbent is not None else None,
        },
    )
    return SelectedAnnualForecast(
        contract, "qualified",
        canonical_fingerprint(_SELECTION, exact_source_identity,
                              contract.model_dump(mode="json"), row_hashes),
        MappingProxyType(dict(native_support)),
    )


def annual_coverage_counts(state, contract, rostered_lenses):
    """Aggregate gaps in the actual release. No identities, further reads or scoring."""
    positions = {p.player_id: p.position for p in state.players
                 if p.position.value in ("QB", "RB", "WR", "TE")}
    roster = {e.player_id for t in state.team_states for e in t.roster if e.player_id in positions}
    pairs = {r.player_id for r in contract.forecasts if r.year_index == 2
             and positions.get(r.player_id) == r.position} & {
        r.player_id for r in contract.forecasts if r.year_index == 3
        and positions.get(r.player_id) == r.position}
    three = {r["player_id"] for r in rostered_lenses if r.get("intrinsic_value_index") is not None}
    career = {r["player_id"] for r in rostered_lenses if r.get("career_intrinsic_index") is not None}
    return dict(
        state_week=state.completed_through_week, forecast_week=contract.provenance.get("completed_week"),
        rostered=len(roster), missing_pair=len(roster - pairs), unrostered_pairs=len(pairs - roster),
        paired_missing_three_year=len((roster & pairs) - three),
        paired_missing_career=len((roster & pairs) - career),
    )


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


def _source_locator_key(runtime, published_fingerprint):
    return ArtifactKey(
        "fsffl_canonical_y23_source_locator", "private_user_league",
        canonical_fingerprint(runtime.user_id, runtime.league_state.league.league_id),
        published_fingerprint, _SELECTION,
    )


def prepare_admitted_annual_forecast(
    persistence, runtime, incumbent: FutureForecastContract | None, *, owns_state,
    prior_published_fingerprint: str | None = None,
) -> SelectedAnnualForecast | None:
    """Rehydrate exact original inputs rather than tying model age to refresh age.

    The caller may name only a manifest-verified prior publication. A scoped
    locator stores just the exact original input keys, not private data in
    display provenance or numerical arrays in the presentation manifest.
    """
    from .qualified_y23_provider import rehydrate_owned_y23_native_support

    scope = annual_owner_scope(runtime)
    if scope is None or not owns_state(runtime):
        return None
    locator_key = None
    locator = None
    if prior_published_fingerprint is not None and persistence is not None:
        from .qualified_y23_coverage_authority import prepare_coverage_revision

        locator_key = _source_locator_key(runtime, prior_published_fingerprint)
        locator = persistence.get_reusable_artifact(locator_key)
        coverage = prepare_coverage_revision(
            persistence, runtime, prior_published_fingerprint, previous=locator, owns_state=owns_state,
        )
        if coverage is not None:
            return coverage
    replay = rehydrate_owned_y23_native_support(
        persistence, runtime, require_complete_if_present=True,
    )
    reused = False
    if replay is None and locator is not None:
        if locator.key == locator_key and locator.reusable:
            binding = locator.payload.get("binding")
            if not isinstance(binding, dict):
                raise ValueError("The published annual Forecast locator is invalid")
            replay = rehydrate_owned_y23_native_support(
                persistence, runtime, require_complete_if_present=True,
                source_binding=binding,
            )
            reused = True
    if replay is None:
        selected = select_annual_forecast(
            incumbent, None, native_support={}, exact_source_identity=None,
        )
    else:
        selected = select_annual_forecast(
            incumbent, replay.contract, native_support=replay.by_player_year,
            exact_source_identity=replay.exact_source_identity,
        )
    if reused and selected.fingerprint != prior_published_fingerprint:
        raise ValueError("Restored annual Forecast differs from its exact published source")
    if not owns_state(runtime):
        return None
    if replay is not None and not reused and persistence is not None:
        key = _source_locator_key(runtime, selected.fingerprint)
        payload = {"binding": dict(replay.source_binding)}
        before = persistence.get_reusable_artifact(key)
        if before is None:
            if not owns_state(runtime):
                return None
            persistence.put_artifact(ReusableArtifactRecord(
                key=key, payload=payload, computed_at=utc_now(),
            ))
        elif before.key != key or not before.reusable or before.payload != payload:
            raise ValueError("The annual Forecast locator is not immutable")
    return replace(selected, owner_scope=scope) if owns_state(runtime) else None
