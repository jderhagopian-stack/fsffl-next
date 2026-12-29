"""Synthetic examples only. Never put the league transfer in the test suite."""
from types import SimpleNamespace as NS

import pytest

from fsffl.persistence.contracts import canonical_fingerprint
from fsffl.product import qualified_y23_value_inputs as gate
from fsffl.product import qualified_y23_coverage_replay as replay
from fsffl.product.qualified_y23_coverage_seed import _encode, _decode, VERSION
from fsffl.value.career_tail import CareerTailFeatures, CAREER_TAIL_SCORING_COORDINATE
from tests.test_qualified_y23_coverage_replay import year_one_case
from tests.test_career_forward_intrinsic import _canonical_p0_year_one, _current, _rules


def _policy_board():
    items = [dict(player_id="p1", position="WR", evaluation_season=2026,
                  year_index=h, target_season=2025 + h, policy_id=policy,
                  central_expectation=60., absolute_error_80=20., absolute_error_90=40.,
                  model_version="fixture", source="fixture", evidence_path="fixture")
             for h in range(4, 8) for policy in gate.LONG_HORIZON_POLICIES]
    tail = CareerTailFeatures(
        player_id="p1", position="WR", age_years=25, experience_years=3,
        current_points=155, prior_points=80, current_points_coordinate=CAREER_TAIL_SCORING_COORDINATE,
        prior_points_coordinate=CAREER_TAIL_SCORING_COORDINATE,
    )
    return {"policies": items, "features": [tail.model_dump(mode="json")]}


@pytest.mark.parametrize("fault", ["duplicate", "wrong_id", "wrong_year", "missing", "extra",
                                   "coordinate", "nonfinite", "point_change", "duplicate_tail"])
def test_only_complete_forecasts_and_matching_terminal_features_are_consumed(fault):
    proof = _policy_board()
    rows, tail = proof["policies"], proof["features"]
    years = {"p1": _canonical_p0_year_one()}
    result = gate._components(proof, years, _rules(), 2026)
    assert len(result.y4_y7["p1"]) == 16 and result.y8_plus["p1"].player_id == "p1"
    if fault == "duplicate":
        rows[0] = rows[1]
    if fault == "wrong_id":
        rows[0]["player_id"] = "p2"
    if fault == "wrong_year":
        rows[0].update(evaluation_season=2025, target_season=2028)
    if fault == "missing":
        tail.clear()
    if fault == "extra":
        tail[0]["raw_career_forward_reference"] = 10
    if fault == "coordinate":
        rows[0]["scoring_coordinate"] = "standard"
    if fault == "nonfinite":
        rows[0]["central_expectation"] = float("inf")
    if fault == "point_change":
        tail[0]["current_points"] += 1
    if fault == "duplicate_tail":
        tail *= 2
    with pytest.raises(ValueError):
        gate._components(proof, years, _rules(), 2026)


def test_transfer_rejects_rebinding_or_economic_overrides():
    h = "a" * 64
    body = dict(version=VERSION, observed_at="2026-12-28T00:00:00+00:00", later_archive=None,
                scope=dict(owner_fingerprint=h, league_id="league", state_id="state",
                           season=2026, completed_week=15, scoring_sha256=h, prior_forecast_fingerprint=h,
                           expires_at="2026-12-29T00:00:00+00:00"),
                source_decision_sha256=h, parent_receipt=h, identities=[{}], anchors=[{}, {}],
                capture=dict(season=2026, completed_week=15, asset_sha256=h, final_games_receipt_sha256=h,
                             game_count=1, player_week_rows=1, players=[{}]))
    years = {"p1": _canonical_p0_year_one()}
    components = gate._components(_policy_board(), years, _rules(), 2026)
    state = NS(completed_through_week=15, team_states=[NS(roster=[NS(player_id="p1")])])
    selected = NS(contract=NS(forecasts=tuple(years.values())))
    previous = dict(promotion_id=h, annual_forecast_fingerprint=h,
                    annual_current_input_fingerprint=h, career_input_fingerprint=h)
    replayed = NS(state_week=15, forecast_week=15, added_ids={"p1"}, missing_pairs={"p2"},
                  missing_year_one={"p3"}, current=_current(), career=_current())
    args = body, previous, h, state, selected, years, components, replayed
    body = _decode(*gate.qualified_transfer(*args))
    proof = body["value_inputs"]
    assert proof["rostered"] == canonical_fingerprint(["p1"])
    assert proof["gaps"] == gate._gap_digest({"p2"}, {"p3"})
    assert gate._components(proof, years, _rules(), 2026) == components
    replayed.forecast_week = 14
    with pytest.raises(ValueError, match="current-week"):
        gate.qualified_transfer(*args)
    assert _decode(*_encode(body)) == body
    for key in ("owner_fingerprint", "prior_forecast_fingerprint", "state_id"):
        with pytest.raises(ValueError, match="receipt"):
            _decode(*_encode({**body, "scope": {**body["scope"], key: "f"*64}}))
    with pytest.raises(ValueError, match="receipt"):
        _decode(*_encode({**body, "value_inputs": {**proof, "estimates": []}}))
    proof["features"][0]["experience_years"] += 1
    with pytest.raises(ValueError, match="receipt"):
        _decode(*_encode(body))


def test_missing_pair_or_year_one_is_allowed_only_for_the_reviewed_set(monkeypatch):
    case = year_one_case(monkeypatch)
    monkeypatch.setattr(gate, "career_reference_player_ids", replay.career_reference_player_ids)
    monkeypatch.setattr(replay, "utc_now", lambda: case["evaluation_as_of"])
    monkeypatch.setattr(gate, "utc_now", lambda: case["evaluation_as_of"])
    monkeypatch.setattr(replay, "_published_outlook", lambda *_: case["outlook"])
    state = case["state"]
    state.state_id, state.league.league_id = "state", "league"
    state.team_states[0].roster += (state.players[4],)
    selection = case["selected"]
    for p in selection.contract.forecasts:
        p.model_dump = lambda mode, pid=p.player_id: {"player_id": pid}
    rows, additions, gaps, missing = replay._year_one_rows(**case)
    assert additions == {"new"} and gaps == {"missing"} and missing == {"fa"}
    proof = dict(generation="served", previous_current="old-current", previous_career="old-career",
                 annual=gate._row_digest(selection.contract.forecasts), year_one_key="a"*64,
                 year_one=gate._row_digest(rows.values()), gaps=gate._gap_digest(gaps, missing))
    selection.coverage_inputs = proof
    stored = [r.model_dump(mode="json") for r in case["expanded"]]
    def lookup(key):
        assert key.input_fingerprint == proof["year_one_key"]
        assert key.scope_id == canonical_fingerprint("owner", "league")
        return NS(key=key, reusable=True, payload={"year_one": stored, "digest": canonical_fingerprint(stored)})
    args = dict(context=NS(user_id="owner", league_state=state), selection=selection,
                served=NS(user_id="owner", league_state=state, publication_generation_id="served"),
                dependencies=("annual", "old-current", "old-career"),
                prior=NS(estimates=state.players[:2]), persistence=NS(get_reusable_artifact=lookup),
                preseason=case["preseason"])
    assert {r.player_id for r in gate.checked_year_one(**args)} == {"new", "existing"}
    with pytest.raises(ValueError, match="publication"):
        gate.checked_year_one(**{**args, "dependencies": ("annual", "old-current", "other")})
    proof["gaps"] = gate._gap_digest(missing, gaps)
    with pytest.raises(ValueError, match="coverage"):
        gate.checked_year_one(**args)


def test_mismatched_game_or_partial_lens_cannot_publish():
    current = _current()
    proof = {"current": "a"*64, "career": "b"*64, "rostered": canonical_fingerprint(["p1"])}
    state = NS(team_states=[NS(roster=[NS(player_id=k) for k in ("p1","p2")])])
    context = NS(league_state=state, working_annual_forecast=NS(coverage_inputs=proof))
    with pytest.raises(ValueError, match="Current estimates"):
        gate.expanded_later_authority(context, current, None, None)
    with pytest.raises(ValueError, match="Career estimates"):
        gate.check_career(proof, current)
    players = [dict(player_id="p1", intrinsic_value_index=0., career_intrinsic_index=1.),
               dict(player_id="p2", intrinsic_value_index=None, career_intrinsic_index=None)]
    gate.check_rostered_values(proof, state, players)
    players[1]["career_intrinsic_index"] = 0
    with pytest.raises(ValueError, match="coverage"):
        gate.check_rostered_values(proof, state, players)
    players[1]["career_intrinsic_index"] = None
    players[0]["intrinsic_value_index"] = None
    with pytest.raises(ValueError, match="coverage"):
        gate.check_rostered_values(proof, state, players)
