from datetime import timedelta
from types import SimpleNamespace as NS

import pytest

from fsffl.forecast.season_rollforward import ROLL_FORWARD_MODEL_VERSION
from fsffl.product import qualified_y23_coverage_replay as mod
from fsffl.product.dynamic_career_composition import DynamicCareerComponents, compose_expanded_career_game
from fsffl.state.models import Position
from fsffl.value.career_forward_intrinsic import build_career_forward_intrinsic_shadow
from fsffl.value.career_tail import (
    CAREER_TAIL_SCORING_COORDINATE, CareerTailFeatures, build_career_tail_authority,
)
from tests.test_career_forward_intrinsic import _canonical_p0_year_one, _current, _long_term, _rules


def year_one_case(monkeypatch):
    monkeypatch.setattr(mod, "career_reference_player_ids", lambda: frozenset({"p1"}))
    base = _canonical_p0_year_one().model_copy(update={"source": "fsffl:preseason_baseline_league_scored"})
    old = _canonical_p0_year_one().model_copy(update={"player_id": "existing"})
    source = "fsffl:completed-actuals-plus-ros"
    observation = old.model_copy(update={
        "player_id": "new", "source": source, "model_version": ROLL_FORWARD_MODEL_VERSION,
        "provenance": old.provenance.model_copy(update={
            "source": source, "source_version": ROLL_FORWARD_MODEL_VERSION,
        }),
    })
    players = tuple(NS(player_id=i, position=Position.WR) for i in ("p1", "existing", "new", "missing", "fa"))
    return dict(
        selected=NS(contract=NS(forecasts=(*players[:3], players[4]))),
        state=NS(players=players, league=NS(season=2026), as_of=base.as_of,
                 completed_through_week=15, team_states=(NS(roster=players[:4]),)),
        incumbents={"p1", "existing"}, preseason=(base,), expanded=(old,),
        outlook=(observation,), evaluation_as_of=base.as_of + timedelta(hours=1),
    )


def test_only_governed_rostered_additions_expand_the_game(monkeypatch):
    case = year_one_case(monkeypatch)
    live = case["outlook"][0]
    case["outlook"] += (live.model_copy(update={"player_id": "existing"}),)
    rows, additions, missing, without_year_one = mod._year_one_rows(**case)
    assert not without_year_one
    assert rows == {"p1": case["preseason"][0], "existing": case["expanded"][0], "new": live}
    assert additions == {"new"} and missing == {"missing"}
    assert "fa" not in rows


@pytest.mark.parametrize("fault", ["duplicate", "missing", "wrong_year", "wrong_position",
                                   "stale", "future", "card", "preseason", "lost_old"])
def test_unproven_inputs_do_not_expand_or_shrink_the_game(monkeypatch, fault):
    case = year_one_case(monkeypatch)
    row = case["outlook"][0]
    edits = {
        "wrong_year": {"period_start": row.period_start.replace(year=2025)},
        "wrong_position": {"position": Position.RB},
        "stale": {"as_of": row.as_of - timedelta(days=1)},
        "future": {"as_of": row.as_of + timedelta(days=1)},
        "card": {"source": "displayed points"},
    }
    if fault in edits:
        case["outlook"] = (row.model_copy(update=edits[fault]),)
    elif fault == "duplicate":
        case["outlook"] *= 2
    elif fault == "missing":
        case["outlook"] = ()
    elif fault == "preseason":
        case["preseason"] = (*case["preseason"], row)
    else:
        case["expanded"] = ()
    with pytest.raises(ValueError):
        mod._year_one_rows(**case)


def test_panel_crosswalk_requires_exact_unique_position_and_experience(tmp_path, monkeypatch):
    panel = tmp_path / "fixture.csv"
    monkeypatch.setattr(mod, "_accepted_materializer_manifest", lambda: ({"players": panel}, None))
    ids = (NS(gsis_id="gsis", player_id="p1", position="WR"),)
    rows = {"p1": _canonical_p0_year_one()}
    header = "gsis_id,position,years_of_experience\n"
    for lines in ("gsis,RB,1\n", "other,WR,0\n", "gsis,WR,\n", "gsis,WR,1\n" * 2):
        panel.write_text(header + lines)
        with pytest.raises(ValueError, match="Foundation 4"):
            mod._candidate_sources(ids, rows, {"p1"})
    panel.write_text(header + "gsis,WR,0\n")
    result = mod._candidate_sources(ids, rows, {"p1"})
    assert result["p1"].experience == 0 and result["p1"].connected_league_y1_points == 155


def test_later_authority_needs_disjoint_full_components():
    for ids in ({"p1"}, {"p2"}):
        with pytest.raises(ValueError, match="distinct complete"):
            compose_expanded_career_game(
                state=None, base_ids={"p1"}, expanded_current=None,
                components=DynamicCareerComponents(y4_y7={"p1": ()}, y8_plus={i: None for i in ids}, failures={}),
            )


def test_real_career_append_preserves_old_later_inputs_and_keeps_missing_explicit():
    current = _current()
    tail = build_career_tail_authority(
        CareerTailFeatures(
            player_id="p1", position=Position.WR, age_years=25, experience_years=3,
            current_points=100, prior_points=80, current_points_coordinate=CAREER_TAIL_SCORING_COORDINATE,
            prior_points_coordinate=CAREER_TAIL_SCORING_COORDINATE,
        ), rules=_rules(),
    )
    prior = build_career_forward_intrinsic_shadow(current, _long_term(), {"p1": tail})
    prior = prior.model_copy(update={"player_coverage_failures": {"new": "earlier gap"}})
    old = prior.estimates[0]
    new = old.model_copy(update={"player_id": "new"})
    full = prior.model_copy(update={
        "player_count": 2, "estimates": (old.model_copy(update={"terminal_raw_y8_plus_reference": 999}), new),
        "player_coverage_failures": {}, "input_fingerprint": "full",
    })
    row = current.estimates[0]
    updated = tuple(c.model_copy(update={
        "provenance": c.provenance.model_copy(update={"model_version": mod.VERSION}),
    }) for c in row.contributions)
    row = row.model_copy(update={"contributions": updated})
    current = current.model_copy(update={
        "forecast_model_version": mod.VERSION,
        "estimates": (row, row.model_copy(update={"player_id": "new"})),
    })
    result = mod._append_and_rebase(prior, full, current, {"new"}, {"missing"})
    assert result.player_count == 2 and set(result.player_coverage_failures) == {"missing"}
    assert result.estimates[0].terminal_raw_y8_plus_reference == old.terminal_raw_y8_plus_reference
    assert result.estimates[1].raw_career_forward_reference == new.raw_career_forward_reference
    value = mod.AnnualValueReplay(current, result, frozenset({"new"}), frozenset({"missing"}), 15, 15)
    assert not value.coverage_complete
    assert not mod.AnnualValueReplay(current, result, frozenset({"new"}), frozenset(), 13, 15).coverage_complete


def test_saved_year_one_is_a_single_same_state_read(monkeypatch):
    case = year_one_case(monkeypatch)
    state = case["state"]
    state.state_id = "scope"
    cutoff = case["evaluation_as_of"]
    payload = dict(version=mod.SEASON_COMPARISON_VERSION, season=2026, league_state_id=state.state_id,
                   evidence_basis="current_rest_of_season", completed_through_week=15,
                   as_of=state.as_of.isoformat(), season_outlook=[case["outlook"][0].model_dump(mode="json")])
    calls = []
    key = mod.SeasonComparisonService.key(state)
    record = NS(key=key, payload=payload, reusable=True, computed_at=cutoff)

    def read(requested):
        calls.append(requested)
        return record

    store = NS(get_reusable_artifact=read)
    assert mod._published_outlook(store, state, cutoff) == case["outlook"]
    assert calls == [key]
    for k, invalid in (("league_state_id", "another"), ("season", 2025), ("completed_through_week", 14),
                       ("evidence_basis", "preseason_remaining_prior"), ("version", "unknown")):
        record.payload = {**payload, k: invalid}
        with pytest.raises(ValueError, match="comparison"):
            mod._published_outlook(store, state, cutoff)
    record.payload = payload
    with pytest.raises(ValueError, match="cutoff"):
        mod._published_outlook(store, state, cutoff - timedelta(seconds=1))


@pytest.mark.parametrize("fault", ["key", "scope", "dependency", "complete", "receipt"])
def test_career_contract_must_belong_to_published_dependency(fault, monkeypatch):
    publication = dict(league_id="league", annual_career_storage_fingerprint="storage",
                       career_input_fingerprint="dependency")
    data = dict(_career_source_manifest={"digest": "digest"}, _foundation4_dependency_fingerprint="dependency",
                _career_expansion_complete=True,
                _career_complete_input_fingerprint=mod.canonical_fingerprint(
                    "career-complete-live-inputs-v1", "dependency", "digest"))
    record = NS(reusable=True, payload=data, key=NS(artifact_kind=mod.CAREER_INTRINSIC_ARTIFACT_KIND,
                                                  scope_id="league", input_fingerprint="storage"))
    monkeypatch.setattr(mod, "valid_live_source_manifest", lambda _: True)
    monkeypatch.setattr(mod, "CareerForwardIntrinsicShadowContract", NS(model_validate=lambda _: "typed"))
    assert mod._saved_career(publication, record) == "typed"
    if fault == "key":
        record.key.input_fingerprint = "unpublished"
    elif fault == "scope":
        record.key.scope_id = "other"
    elif fault == "dependency":
        data["_foundation4_dependency_fingerprint"] = "other"
    elif fault == "complete":
        data["_career_expansion_complete"] = False
    else:
        data["_career_source_manifest"]["digest"] = "changed"
    with pytest.raises(ValueError, match="published Career"):
        mod._saved_career(publication, record)


def test_different_generation_rejected_before_accessing_evidence(monkeypatch):
    case = year_one_case(monkeypatch)
    context = NS(league_state=case["state"], publication_generation_id="served")
    with pytest.raises(ValueError, match="exact saved"):
        mod.replay_annual_value_expansion(
            context, persistence=None, locator=None, publication={"promotion_id": "unpublished"},
            career_record=None, prior_three_year={}, preseason=(), expanded=(),
            evaluation_as_of=case["evaluation_as_of"],
        )


def test_annual_candidate_does_not_silently_accept_a_changed_prior(monkeypatch):
    case = year_one_case(monkeypatch)
    state = case["state"]
    state.state_id = "state"
    state.league.league_id = "league"
    context = NS(league_state=state, publication_generation_id="served")
    selection = case["selected"]
    selection.fingerprint = "prior"
    monkeypatch.setattr(mod, "_saved_career", lambda *_: NS(estimates=[
        NS(player_id=i, current_intrinsic_raw_y1_y3=0) for i in case["incumbents"]
    ]))
    monkeypatch.setattr(mod, "_published_outlook", lambda *_: case["outlook"])
    monkeypatch.setattr(mod, "_coverage_inputs", lambda *_: (None, None))
    monkeypatch.setattr(mod, "_verified_selection", lambda *_: selection)
    calls = []

    def changed_prior(_prior, rows, _rules):
        calls.append(set(rows))
        return NS(estimates=[NS(player_id=i, raw_intrinsic_value=1, contributions=()) for i in rows])

    state.league.rules = NS()
    monkeypatch.setattr(mod, "_current", changed_prior)
    with pytest.raises(ValueError, match="reproduce exactly"):
        mod.replay_annual_value_expansion(
            context, persistence=None, locator={"coverage_locator": mod.LOCATOR_VERSION},
            publication=dict(promotion_id="served", league_id="league", league_state_id="state",
                             annual_forecast_fingerprint="prior"),
            career_record=NS(computed_at=state.as_of), prior_three_year={"p1": 1, "existing": 2},
            preseason=case["preseason"], expanded=case["expanded"], evaluation_as_of=case["evaluation_as_of"],
        )
    assert calls == [case["incumbents"]]


def test_new_pair_without_outlook_is_tracked_apart_from_missing_annual_evidence(monkeypatch):
    case = year_one_case(monkeypatch)
    state = case["state"]
    case["selected"].contract.forecasts = state.players
    rows, additions, missing, unvalued = mod._year_one_rows(**case)
    assert set(rows) == {"p1", "existing", "new"}
    assert additions == {"new"}
    assert not missing and unvalued == {"missing"}
    result = mod.AnnualValueReplay(None, None, frozenset(additions), frozenset(), 15, 15, frozenset(unvalued))
    assert not result.coverage_complete


def test_operator_replay_does_not_qualify_an_expired_successor(monkeypatch):
    from fsffl.persistence.contracts import canonical_fingerprint

    case = year_one_case(monkeypatch)
    state = case["state"]
    state.state_id = "state"
    state.league.league_id = "league"
    context = NS(user_id="owner", league_state=state, publication_generation_id="served")
    prior = "a" * 64
    cutoff = case["evaluation_as_of"]
    scope = dict(owner_fingerprint=canonical_fingerprint("owner"), league_id="league", state_id="state",
                 season=2026, completed_week=15, scoring_sha256="f"*64,
                 prior_forecast_fingerprint=prior, expires_at=cutoff.isoformat())
    monkeypatch.setattr(mod, "_saved_career", lambda *_: None)
    monkeypatch.setattr(mod, "_published_outlook", lambda *_: ())
    monkeypatch.setattr(mod, "_coverage_inputs", lambda *_: (None, None))
    monkeypatch.setattr(mod, "_verified_selection", lambda *_: NS(fingerprint=prior))
    monkeypatch.setattr(mod, "_decode", lambda *_: dict(scope=scope, observed_at=state.as_of.isoformat()))
    monkeypatch.setattr(mod, "verified_successor", lambda *_: pytest.fail("expired input reached scoring"))
    with pytest.raises(ValueError, match="expired"):
        mod.replay_annual_value_expansion(
            context, persistence=None, locator={"coverage_locator": mod.LOCATOR_VERSION},
            publication=dict(promotion_id="served", league_id="league", league_state_id="state",
                             annual_forecast_fingerprint=prior),
            career_record=NS(computed_at=state.as_of), prior_three_year={}, preseason=(), expanded=(),
            evaluation_as_of=cutoff, candidate=("compressed", "checksum"),
        )
