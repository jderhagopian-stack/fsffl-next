"""Private, offline qualification of a full Current and Career expansion.

Use the typed, publication-pinned inputs of the same owner and State. No
provider, storage, web startup or refresh hooks. A replay may study an older
issue. A transfer requires a current issue and pins any remaining gaps.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field, replace
from datetime import datetime
from math import isfinite
from typing import Mapping

from fsffl.forecast.models import ForecastHorizon, ForecastMetric, ForecastObservation
from fsffl.forecast.season_comparison import SEASON_COMPARISON_VERSION
from fsffl.forecast.season_rollforward import COMPLETED_ACTUALS_ONLY_MODEL_VERSION, ROLL_FORWARD_MODEL_VERSION
from fsffl.persistence.contracts import canonical_fingerprint, utc_now
from fsffl.value.career_forward_intrinsic import (
    CareerForwardIntrinsicShadowContract, append_dynamic_career_estimates, rebase_career_on_canonical_current,
)
from fsffl.value.live_intrinsic_calendar import (
    build_live_calendar_shapley_estimates, compose_live_intrinsic_calendar_from_forecast_contract,
)
from fsffl.value.shapley_intrinsic_contract import ShapleyIntrinsicContract, build_shapley_intrinsic_contract

from .career_presentation import career_reference_player_ids
from .dynamic_career_composition import compose_expanded_career_game
from .foundation4_career_forward_runtime import CAREER_INTRINSIC_ARTIFACT_KIND
from .foundation4_dynamic_candidate_runtime import (
    _accepted_materializer_manifest, materialize_foundation4_dynamic_candidates,
)
from .p0_live_candidate_runtime import valid_live_source_manifest
from .qualified_y23_authority import SelectedAnnualForecast
from .qualified_y23_coverage_authority import LOCATOR_VERSION, _coverage_inputs, _score_coverage, verified_successor
from .qualified_y23_coverage_seed import _decode, capsule_matches_issue
from .qualified_y23_provider import VERSION, offense_scoring_policy
from .season_comparison_runtime import SeasonComparisonService


@dataclass(frozen=True)
class AnnualValueReplay:
    current: ShapleyIntrinsicContract
    career: CareerForwardIntrinsicShadowContract
    added_ids: frozenset[str]
    missing_pairs: frozenset[str]
    forecast_week: int
    state_week: int
    missing_year_one: frozenset[str] = frozenset()
    qualified_transfer: tuple[str, str] | None = field(default=None, repr=False)

    @property
    def coverage_complete(self) -> bool:
        return not (self.missing_pairs or self.missing_year_one) and self.forecast_week == self.state_week


@dataclass(frozen=True)
class _CandidateSource:
    historical_gsis_id: str
    experience: int
    connected_league_y1_points: float


@dataclass(frozen=True)
class _AnnualCandidates:
    candidate_source_rows: Mapping[str, _CandidateSource]
    evaluation_as_of: datetime
    failures: Mapping[str, str]
    future: SelectedAnnualForecast
    evidence_source: str = "qualified-annual-current-and-foundation4"


def _index(rows):
    indexed = {}
    for row in rows:
        if row.player_id in indexed:
            raise ValueError("Duplicate Year 1 evidence")
        indexed[row.player_id] = row
    return indexed


def _year_one_rows(*, selected, state, incumbents, preseason, expanded, outlook, evaluation_as_of):
    """Keep established Year 1 inputs and require typed league evidence for additions."""
    reference = career_reference_player_ids()
    positions = {p.player_id: p.position for p in state.players if p.position.value in ("QB", "RB", "WR", "TE")}
    roster = {e.player_id for t in state.team_states for e in t.roster if e.player_id in positions}
    paired = {r.player_id: r.position for r in selected.contract.forecasts}
    if any(positions[pid] != paired[pid] for pid in roster & paired.keys()):
        raise ValueError("Roster and annual positions differ")
    active = (reference | roster) & paired.keys()
    additions = active - incumbents
    if not additions or not incumbents <= active or not incumbents & reference:
        raise ValueError("Expansion requires the entire prior game plus new coverage")
    baseline, saved, current = map(_index, (preseason, expanded, outlook))
    if not (incumbents & reference) <= baseline.keys() or saved.keys() != incumbents - reference:
        raise ValueError("Missing or unexpected prior Year 1 evidence")
    sources = {
        ROLL_FORWARD_MODEL_VERSION: "fsffl:completed-actuals-plus-ros",
        COMPLETED_ACTUALS_ONLY_MODEL_VERSION: "fsffl:completed-actuals-only",
    }
    rows = {}
    missing_year_one = set()
    for pid in sorted(active):
        row = baseline.get(pid) or saved.get(pid)
        if row is not None and pid in baseline and row.source != "fsffl:preseason_baseline_league_scored":
            raise ValueError("Expected preserved preseason league points")
        if row is None:
            row = current.get(pid)
            # A newly paired roster subject can have real annual evidence
            # without a saved season outlook. Keep that pairing, withhold
            # Value, and record the gap. Never drop an incumbent.
            if row is None and pid in additions and pid not in reference:
                missing_year_one.add(pid)
                continue
            if (pid in incumbents or row is None or sources.get(row.model_version) != row.source
                    or row.provenance.source_version != row.model_version or row.provenance.source != row.source
                    or (row.model_version == ROLL_FORWARD_MODEL_VERSION and row.as_of < state.as_of)
                    or row.provenance.retrieved_at > row.as_of
                    or (row.model_version == COMPLETED_ACTUALS_ONLY_MODEL_VERSION
                        and state.completed_through_week != 18)):
                raise ValueError("New subject lacks governed current-season evidence")
        if (row.horizon != ForecastHorizon.SEASON or row.metric != ForecastMetric.FANTASY_POINTS
                or row.position != paired[pid] or row.period_start.year != state.league.season
                or row.as_of > evaluation_as_of or row.provenance.effective_at > row.as_of
                or row.provenance.retrieved_at > evaluation_as_of or not isfinite(row.distribution.mean)):
            raise ValueError("Year 1 evidence is outside this annual game")
        rows[pid] = row
    if not additions - missing_year_one:
        raise ValueError("No new subject has complete Year 1 evidence")
    return rows, additions - missing_year_one, roster - paired.keys(), missing_year_one


def _current(selected, rows, rules):
    scoped = selected.for_valuation(frozenset(rows))
    calendar = compose_live_intrinsic_calendar_from_forecast_contract(
        live_year_one_forecasts=tuple(rows.values()), future_contract=scoped.contract,
        owned_native_support=scoped.native_support,
    )
    return build_shapley_intrinsic_contract(
        build_live_calendar_shapley_estimates(calendar, rules=rules),
        forecast_model_version=scoped.contract.forecast_model_version,
    )


def _candidate_sources(identities, rows, dynamic):
    """Use only the GSIS crosswalk from this issue and the pinned Foundation 4 panel."""
    manifest, _ = _accepted_materializer_manifest()
    needed = {r.gsis_id: r for r in identities if r.player_id in dynamic}
    sources = {}
    with open(manifest["players"], newline="", encoding="utf-8") as handle:
        for player in csv.DictReader(handle):
            identity = needed.get(player["gsis_id"])
            if identity is None:
                continue
            pid = identity.player_id
            if (pid in sources or player["position"] != identity.position
                    or not player["years_of_experience"].isdigit()):
                raise ValueError("Conflicting or incomplete Foundation 4 identity evidence")
            sources[pid] = _CandidateSource(
                identity.gsis_id, int(player["years_of_experience"]), rows[pid].distribution.mean,
            )
    if sources.keys() != dynamic:
        raise ValueError("Incomplete Foundation 4 player evidence")
    return sources


def _published_outlook(persistence, state, cutoff):
    key = SeasonComparisonService.key(state)
    record = persistence.get_reusable_artifact(key)
    if record is None or record.key != key or not record.reusable or record.computed_at > cutoff:
        raise ValueError("Saved season comparison is unavailable at the evaluation cutoff")
    data = record.payload
    basis = ("completed_actuals_only" if state.completed_through_week == 18
             else "current_rest_of_season")
    if (data["version"] != SEASON_COMPARISON_VERSION or data["league_state_id"] != state.state_id
            or data["season"] != state.league.season or data["evidence_basis"] != basis
            or data["completed_through_week"] != state.completed_through_week
            or datetime.fromisoformat(data["as_of"]) > cutoff):
        raise ValueError("Season comparison has a different State, week or input policy")
    return tuple(ForecastObservation.model_validate(row) for row in data["season_outlook"])


def _saved_career(publication, record):
    data = record.payload
    manifest = data.get("_career_source_manifest")
    dependency = publication["career_input_fingerprint"]
    if (not record.reusable or record.key.artifact_kind != CAREER_INTRINSIC_ARTIFACT_KIND
            or record.key.scope_id != publication["league_id"]
            or record.key.input_fingerprint != publication["annual_career_storage_fingerprint"]
            or data.get("_foundation4_dependency_fingerprint") != dependency
            or data.get("_career_expansion_complete") is not True
            or data.get("_career_retryable_batch_incomplete") is True
            or not valid_live_source_manifest(manifest)
            or data.get("_career_complete_input_fingerprint") != canonical_fingerprint(
                "career-complete-live-inputs-v1", dependency, manifest["digest"],
            )):
        raise ValueError("Missing complete published Career evidence")
    return CareerForwardIntrinsicShadowContract.model_validate(
        {key: value for key, value in data.items() if not key.startswith("_")}
    )


def replay_annual_value_expansion(
    context, *, persistence, locator, publication, career_record, prior_three_year,
    preseason, expanded, evaluation_as_of, candidate=None, transfer_year_one_key=None,
):
    """Reproduce both published Current slices before changing the full cohort.

    The optional successor is the (envelope, checksum) returned by the
    existing intake operator. Prior Three-Year values are
    the exact raw values from the manifest-bound Shapley contract.
    """
    state = context.league_state
    if (state is None or not context.publication_generation_id
            or publication["promotion_id"] != context.publication_generation_id
            or publication["league_id"] != state.league.league_id
            or publication["league_state_id"] != state.state_id
            or career_record.computed_at > evaluation_as_of
            or not state.as_of <= evaluation_as_of <= utc_now()):
        raise ValueError("Replay requires the exact saved league publication")
    if locator.get("coverage_locator") != LOCATOR_VERSION:
        raise ValueError("Expected a published annual expansion")
    prior_career = _saved_career(publication, career_record)
    outlook = _published_outlook(persistence, state, evaluation_as_of)
    base, material = _coverage_inputs(persistence, context, locator)
    prior = _verified_selection(context, locator, material, evaluation_as_of)
    if prior.fingerprint != publication["annual_forecast_fingerprint"]:
        raise ValueError("Annual issue differs from the saved publication")
    selected = prior
    if candidate is not None:
        body = _decode(*candidate)
        if not capsule_matches_issue(context, prior.fingerprint, body, evaluation_as_of):
            raise ValueError("Annual candidate is expired or outside the evaluated publication scope")
        locator, material = verified_successor(context, locator["binding"], base, material, body)
        selected = _verified_selection(context, locator, material, evaluation_as_of)
    old = {row.player_id: row.current_intrinsic_raw_y1_y3 for row in prior_career.estimates}
    rows, additions, missing, missing_year_one = _year_one_rows(
        selected=selected, state=state, incumbents=old.keys(), preseason=preseason,
        expanded=expanded, outlook=outlook, evaluation_as_of=evaluation_as_of,
    )
    baseline = _current(prior, {k: v for k, v in rows.items() if k in old}, state.league.rules)
    if ({r.player_id: r.raw_intrinsic_value for r in baseline.estimates} != prior_three_year
            or {r.player_id: sum(c.raw_shapley_contribution for c in r.contributions)
                for r in baseline.estimates} != old):
        raise ValueError("Prior Current and Career slices did not reproduce exactly")
    del baseline, prior
    reference = career_reference_player_ids()
    dynamic = rows.keys() - reference
    live = _AnnualCandidates(
        _candidate_sources(material.identities, rows, dynamic), evaluation_as_of,
        {**{pid: "No qualified annual pair" for pid in missing - reference},
         **{pid: "No governed Year 1 outlook" for pid in missing_year_one}}, selected,
    )
    components = materialize_foundation4_dynamic_candidates(context, live, tuple(sorted(dynamic)))
    if components.failures or set(components.y4_y7) != dynamic or set(components.y8_plus) != dynamic:
        raise ValueError("Incomplete expanded later-year evidence")
    current = _current(selected, rows, state.league.rules)
    full = compose_expanded_career_game(
        state=state, base_ids=reference & rows.keys(), expanded_current=current, components=components,
    )
    career = _append_and_rebase(prior_career, full, current, additions, missing | missing_year_one)
    result = AnnualValueReplay(current, career, frozenset(additions), frozenset(missing),
                               material.workload.completed_week, state.completed_through_week,
                               frozenset(missing_year_one))
    if transfer_year_one_key is not None:
        from .qualified_y23_value_inputs import qualified_transfer

        if candidate is None:
            raise ValueError("A transfer requires a verified successor")
        transfer = qualified_transfer(
            body, publication, transfer_year_one_key, state, selected, rows, components, result,
        )
        result = replace(result, qualified_transfer=transfer)
    return result


def _verified_selection(context, locator, material, cutoff):
    state = context.league_state
    scope = locator["coverage"]["scope"]
    if (locator["binding"]["user_id"] != context.user_id
            or scope["owner_fingerprint"] != canonical_fingerprint(context.user_id)
            or scope["league_id"] != state.league.league_id or scope["season"] != state.league.season
            or scope["completed_week"] != material.workload.completed_week
            or scope["completed_week"] > state.completed_through_week
            or material.receipt.captured_at > cutoff or not material.receipt.matches(material.workload)
            or material.receipt.scoring_sha256 != offense_scoring_policy(state.league.rules)[0]):
        raise ValueError("Annual source does not match the evaluation scope")
    return _score_coverage(context, locator, material)


def _append_and_rebase(prior, full, current, additions, missing):
    # Preserve every incumbent's approved later inputs. The expanded game
    # supplies only the new rows, then the normal shared Current rebase runs.
    later = append_dynamic_career_estimates(prior, full, candidate_player_ids=additions)
    result = rebase_career_on_canonical_current(
        current=current, later_authority=later, positions={r.player_id: r.position for r in full.estimates},
        annual_forecast_model_version=VERSION,
        required_player_ids=frozenset({r.player_id for r in full.estimates} | missing),
    )
    if {r.player_id for r in result.estimates} != {r.player_id for r in current.estimates}:
        raise ValueError("Expanded Career lost Current subjects")
    return result
