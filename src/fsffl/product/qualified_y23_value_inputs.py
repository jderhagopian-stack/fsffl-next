"""One-shot transfer from private annual qualification to the working publisher.

Only dynamic Forecast policy rows and terminal *features* cross the boundary.
Current, later Shapley values, terminal models and Career run under their
existing authorities. The transfer is discarded after admission.
"""
from math import isclose, isfinite

from fsffl.forecast.long_horizon_contract import LONG_HORIZON_POLICIES, LongHorizonPolicyForecast
from fsffl.forecast.models import ForecastObservation
from fsffl.forecast.nflverse_weekly_workload import HEX64
from fsffl.persistence.contracts import ArtifactKey, canonical_fingerprint, utc_now
from fsffl.value.career_tail import CareerTailFeatures, build_career_tail_authority

from .career_presentation import career_reference_player_ids
from .qualified_y23_continuity import POINTS

_PINS = {"generation", "previous_current", "previous_career", "year_one_key", "year_one",
         "annual", "gaps", "current", "career", "rostered"}
_VERSION = "qualified-annual-foundation4-inputs-v1"


def _row_digest(rows):
    # Avoid serializing a second cohort-sized graph alongside Current/Career.
    return canonical_fingerprint(sorted(
        canonical_fingerprint(row.model_dump(mode="json")) for row in rows
    ))


def _gap_digest(missing, missing_year_one):
    return canonical_fingerprint(sorted(missing), sorted(missing_year_one))


def validate_handoff(body):
    proof = body["value_inputs"]
    if (body["later_archive"] is not None or not isinstance(proof, dict)
            or set(proof) != _PINS | {"version", "policies", "features", "binding"}
            or proof["version"] != _VERSION
            or any(not isinstance(proof[k], str) or not HEX64.fullmatch(proof[k]) for k in _PINS)
            or not isinstance(proof["policies"], list) or not isinstance(proof["features"], list)
            or len(proof["policies"]) != 4 * len(LONG_HORIZON_POLICIES) * len(proof["features"])
            or proof["binding"] != canonical_fingerprint(
                {k: v for k, v in body.items() if k != "value_inputs"},
                {k: v for k, v in proof.items() if k != "binding"})):
        raise ValueError("Invalid annual valuation input receipt")


def qualified_transfer(body, publication, year_one_key, state, selection, rows, components, result):
    """Called by the offline replay after exact baseline and full-game checks."""
    from .qualified_y23_coverage_seed import _encode

    if ("value_inputs" in body or body["scope"]["prior_forecast_fingerprint"]
            != publication["annual_forecast_fingerprint"]
            or body["scope"]["completed_week"] != result.forecast_week
            or result.state_week != result.forecast_week or result.state_week != state.completed_through_week
            or not result.added_ids or components.failures):
        raise ValueError("Only an exact current-week successor can carry expanded evidence")
    roster = {r.player_id for team in state.team_states for r in team.roster}
    proof = {
        "version": _VERSION,
        "generation": publication["promotion_id"],
        "previous_current": publication["annual_current_input_fingerprint"],
        "previous_career": publication["career_input_fingerprint"],
        "year_one_key": year_one_key,
        "year_one": _row_digest(rows.values()),
        "annual": _row_digest(selection.contract.forecasts),
        "gaps": _gap_digest(result.missing_pairs, result.missing_year_one),
        "current": _row_digest(result.current.estimates),
        "career": _row_digest(result.career.estimates),
        "rostered": canonical_fingerprint(sorted(roster & rows.keys())),
        "policies": [row.model_dump(mode="json") for pid in sorted(components.y4_y7)
                     for row in components.y4_y7[pid]],
        "features": [components.y8_plus[pid].features.model_dump(mode="json")
                     for pid in sorted(components.y8_plus)],
    }
    proof["binding"] = canonical_fingerprint(body, proof)
    sealed = {**body, "value_inputs": proof}
    validate_handoff(sealed)
    return _encode(sealed)


def checked_year_one(*, context, selection, served, dependencies, prior, persistence, preseason):
    """Resolve authoritative observations locally, including predecessor-only Year 1 rows."""
    from .qualified_y23_coverage_replay import _published_outlook, _year_one_rows

    proof = selection.coverage_inputs
    state = context.league_state
    if (served.user_id != context.user_id or served.league_state is None
            or served.league_state.state_id != state.state_id
            or served.publication_generation_id != proof["generation"]
            or not dependencies or dependencies[1:] != (proof["previous_current"], proof["previous_career"])
            or _row_digest(selection.contract.forecasts) != proof["annual"]):
        raise ValueError("Qualified expansion no longer matches the served publication")
    key = ArtifactKey("fsffl_canonical_expanded_year_one", "private_user_league",
                      canonical_fingerprint(context.user_id, state.league.league_id),
                      proof["year_one_key"], "approved-expanded-y1-v1")
    record = persistence.get_reusable_artifact(key)
    if not record or record.key != key or not record.reusable:
        raise ValueError("Prior expanded Year 1 record unavailable")
    expanded = tuple(ForecastObservation.model_validate(r) for r in record.payload["year_one"])
    if record.payload["digest"] != canonical_fingerprint([r.model_dump(mode="json") for r in expanded]):
        raise ValueError("Prior expanded Year 1 digest mismatch")
    now = utc_now()
    rows, _, gaps, missing = _year_one_rows(
        selected=selection, state=state, incumbents={r.player_id for r in prior.estimates},
        preseason=preseason, expanded=expanded, outlook=_published_outlook(persistence, state, now),
        evaluation_as_of=now,
    )
    if _row_digest(rows.values()) != proof["year_one"] or _gap_digest(gaps, missing) != proof["gaps"]:
        raise ValueError("Year 1 evidence or coverage changed after qualification")
    return tuple(rows[p] for p in sorted(rows.keys() - career_reference_player_ids()))


def _components(proof, years, rules, season):
    from .dynamic_career_composition import DynamicCareerComponents

    policies = {pid: [] for pid in years}
    expected = {(h, policy) for h in range(4, 8) for policy in LONG_HORIZON_POLICIES}
    for data in proof["policies"]:
        row = LongHorizonPolicyForecast.model_validate(data)
        if (row.player_id not in years or row.position != years[row.player_id].position
                or row.scoring_coordinate != POINTS or row.evaluation_season != season
                or not all(map(isfinite, (row.central_expectation, row.absolute_error_80, row.absolute_error_90)))):
            raise ValueError("Incompatible annual policy forecast")
        policies[row.player_id].append(row)
    for group in policies.values():
        if len(group) != len(expected) or {(r.year_index, r.policy_id) for r in group} != expected:
            raise ValueError("Incomplete annual policy board")
    tails = {}
    for data in proof["features"]:
        features = CareerTailFeatures.model_validate(data)
        pid = features.player_id
        if (pid not in years or pid in tails or years[pid].position != features.position
                or not isclose(features.current_points, years[pid].distribution.mean, rel_tol=0, abs_tol=1e-10)):
            raise ValueError("Incompatible annual terminal features")
        tails[pid] = build_career_tail_authority(features, rules=rules)
    if tails.keys() != years.keys():
        raise ValueError("Incomplete annual terminal inputs")
    return DynamicCareerComponents({k: tuple(v) for k, v in policies.items()}, tails, {})


def expanded_later_authority(context, current, prior, persistence):
    """Append only new estimates from the full game. Never import a Value row."""
    from fsffl.value.career_forward_intrinsic import append_dynamic_career_estimates
    from .dynamic_career_composition import compose_expanded_career_game
    from .long_term_intrinsic_reuse import LongTermIntrinsicReuse

    state, selection = context.league_state, context.working_annual_forecast
    proof = selection.coverage_inputs
    if _row_digest(current.estimates) != proof["current"]:
        raise ValueError("Current estimates differ from qualified expansion")
    ids = {r.player_id for r in current.estimates}
    dynamic = {r.player_id: r for r in selection.approved_expanded_year_one}
    reference = career_reference_player_ids()
    if ids - reference != dynamic.keys():
        raise ValueError("Expanded Current and dynamic Forecast populations differ")
    components = _components(proof, dynamic, state.league.rules, state.league.season)
    full = compose_expanded_career_game(
        state=state, base_ids=reference & ids, expanded_current=current, components=components,
        long_term_loader=LongTermIntrinsicReuse(persistence) if persistence is not None else None,
    )
    return append_dynamic_career_estimates(
        prior, full, candidate_player_ids=ids - {r.player_id for r in prior.estimates},
    )


def check_career(proof, contract):
    if _row_digest(contract.estimates) != proof["career"]:
        raise ValueError("Career estimates differ from qualified expansion")


def check_rostered_values(proof, state, players):
    roster = {r.player_id for team in state.team_states for r in team.roster}
    for field in ("intrinsic_value_index", "career_intrinsic_index"):
        ids = [p["player_id"] for p in players if p["player_id"] in roster and p.get(field) is not None]
        if canonical_fingerprint(sorted(ids)) != proof["rostered"]:
            raise ValueError("Published player coverage differs from qualified expansion")
