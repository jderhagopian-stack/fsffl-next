from dataclasses import replace

from fsffl.persistence.account_rules import AccountRuleSettingsStore
from fsffl.product.native_pick_prior_runtime import published_pick_values
from fsffl.product.trade_center_view import build_trade_center_browser_view
from fsffl.product.trade_intrinsic_evidence import bind_trade_intrinsic_values
from fsffl.state.account_rules import DraftOrderSettings, LeagueRuleChanges, apply_account_rules
from fsffl.state.models import DraftPick, PickOwnership, Provenance
from fsffl.state.serialization import load_state_json
from fsffl.state.settled_draft_order import settled_origin_order
from tests.test_account_league_rules import state as other_league
from tests.test_native_pick_prior_production import fixture, read
from tests.test_postseason_continuity import rounds, saved_state


def configured(state, metric="max_pf", tie="record"):
    repo = AccountRuleSettingsStore()
    key = state.league.league_id
    season = state.league.season
    settings = repo.prepare(
        "owner",
        key,
        season,
        LeagueRuleChanges(),
        DraftOrderSettings(
            non_playoff_order=metric,
            playoff_order="elimination",
            tiebreak=tie,
            origin_slot_carries_across_rounds=True,
        ),
        saved_at=state.as_of,
        provider_rules=state.league.rules,
    )
    repo.save("owner", settings, expected_revision=None)
    return apply_account_rules(state, repo.get("owner", key, season))


def factual(state, totals):
    prov = Provenance(source="test-final-rosters", effective_at=state.as_of, retrieved_at=state.as_of)
    return state.model_copy(
        update={
            "regular_totals_confirmed": True,
            "final_regular_totals_week": state.league.rules.fantasy_regular_season_end_week,
            "team_states": tuple(
                row.model_copy(
                    update={
                        "max_points_for": value,
                        "max_points_for_provenance": prov if value is not None else None,
                        "final_regular_record": record,
                    }
                )
                for row, (value, record) in zip(state.team_states, totals, strict=True)
            ),
        }
    )


def test_correction_tiebreaks_traded_pick_and_official_disagreement():
    base = saved_state(14, rounds())
    team = lambda i: next(t.team_id for t in base.teams if t.provider_refs[0].external_id == str(i))
    nonplayoff = [3, 4, 6, 7, 10, 11]
    totals = {team(i): (100 + n // 2, (4 + n, 10 - n, 0)) for n, i in enumerate(nonplayoff)}
    base = factual(base, [totals.get(r.team_id, (250, (10, 4, 0))) for r in base.team_states])
    pick = DraftPick(
        pick_id="moved",
        league_id=base.league.league_id,
        season=2026,
        round=2,
        original_team_id=team(6),
        verified_slot=3,
    )
    owner = PickOwnership(pick_id=pick.pick_id, owner_team_id=team(9))
    state = configured(base.model_copy(update={"draft_picks": (pick,), "pick_ownership": (owner,)}))

    def slots(s):
        return {k: r.slot for k, r in settled_origin_order(s, 2026).items() if r.slot}

    assert slots(state) == {team(i): n for n, i in enumerate(nonplayoff, 1)}
    assert slots(load_state_json(state.canonical_json())) == slots(state)

    def option(s):
        return build_trade_center_browser_view(s, focal_team_id=team(9)).focal_team.assets[-1]

    assert (option(state).rule_slot, option(state).official_slot, option(state).slot_disagreement) == (
        3,
        3,
        False,
    )

    def corrected(**change):
        return state.model_copy(
            update={
                "team_states": tuple(
                    r.model_copy(update=change) if r.team_id == team(6) else r for r in state.team_states
                )
            }
        )

    revised = corrected(max_points_for=90)
    assert slots(revised)[team(6)] == 1 and revised.state_id != state.state_id
    assert option(revised).slot_disagreement and (
        option(revised).official_slot,
        option(revised).rule_slot,
    ) == (3, 1)
    tied = corrected(final_regular_record=totals[team(7)][1])
    assert team(6) not in slots(tied) and team(7) not in slots(tied) and slots(tied)[team(10)] == 5
    assert "Tied on final Max PF and regular-season record" in option(tied).detail
    assert "record is missing" in option(corrected(final_regular_record=None)).detail
    assert not slots(corrected(max_points_for=None, max_points_for_provenance=None))
    assert not slots(state.model_copy(update={"completed_through_week": 13}))
    assert not slots(state.model_copy(update={"winners_bracket": ()}))
    assert not slots(state.model_copy(update={"final_regular_totals_week": None}))
    assert settled_origin_order(state, 2027) == {}


def test_other_league_policy_and_explicit_unsupported(other_league):
    other = other_league
    assert settled_origin_order(configured(other, "record", "record_h2h_points_for"), 2027) == {}
    unresolved = settled_origin_order(configured(other, "record", "points_for"), 2027)
    assert all(row.slot is None and "unsupported" in row.reason for row in unresolved.values())


def test_exact_curve_flows_to_trade_without_simulation_and_conflict_withholds():
    from fsffl.state.postseason import BracketGame
    from fsffl.value.native_pick_prior import lineup_capacity_signature
    from fsffl.state.models import Team, TeamState

    runtime, artifact, proposal, release = fixture()
    state = runtime.league_state
    # Four franchises, two playoff entrants, a two-round curve is unnecessary.
    key = state.league.league_id
    teams = state.teams + tuple(Team(team_id=t, league_id=key, display_name=t) for t in ("gamma", "delta"))
    rows = state.team_states + tuple(TeamState(team_id=t, roster=()) for t in ("gamma", "delta"))
    rules = state.league.rules.model_copy(
        update={
            "team_count": 4,
            "playoff_team_count": 2,
            "playoff_start_week": 13,
            "fantasy_regular_season_end_week": 12,
        }
    )
    bracket = (
        BracketGame(
            game=1,
            week=13,
            left="gamma",
            right="delta",
            left_from=None,
            right_from=None,
            winner=None,
            loser=None,
            left_points=None,
            right_points=None,
        ),
    )
    state = state.model_copy(
        update={
            "league": state.league.model_copy(update={"rules": rules}),
            "teams": teams,
            "team_states": rows,
            "winners_bracket": bracket,
            "completed_through_week": 12,
        }
    )
    state = configured(factual(state, [(10 + i, (5, 7, 0)) for i in range(4)]))
    release = release.model_copy(
        update={
            "team_count": 4,
            "rules_signature": lineup_capacity_signature(rules),
            "slots": release.slots + tuple(s.model_copy(update={"rank": s.rank + 2}) for s in release.slots),
        }
    )
    runtime = replace(runtime, league_state=state, simulation_analytics=None)
    artifact.league_state_id = state.state_id
    projection = read(runtime, artifact, release, None)
    bound = bind_trade_intrinsic_values(runtime, proposal, projection)
    provisional = state.model_copy(update={"regular_totals_confirmed": False})
    provisional_values, _ = published_pick_values(replace(runtime, league_state=provisional), release, None)
    assert "pick:alpha" not in provisional_values["career"]
    assert bound["three_year"]["side_a"]["sent_mean"] == release.slot_point(
        round_number=1, slot=1, draft_season=2027, horizon="three_year"
    )
    assert bound["source"]["pick_sources"]["pick:alpha"]["rule_slot"] == 1
    assert bound["career"]["side_a"]["sent_mean"] == 240
    # Swap the holders. Both released references must still follow their origins.
    moved = state.model_copy(
        update={
            "pick_ownership": tuple(
                o.model_copy(update={"owner_team_id": "beta" if o.owner_team_id == "alpha" else "alpha"})
                for o in state.pick_ownership
            )
        }
    )
    moved_runtime = replace(runtime, league_state=moved)
    artifact.league_state_id = moved.state_id
    moved_read = read(moved_runtime, artifact, release, None)
    assert moved_read.pick_values == projection.pick_values
    assert moved_read.pick_sources["pick:alpha"]["owner_team_id"] == "beta"
    assert bind_trade_intrinsic_values(moved_runtime, proposal, moved_read)["status"] == "unavailable"
    # The finalist's pick remains owned by the buyer and takes the finalist's slot.
    completed_game = bracket[0].model_copy(
        update={
            "left": "alpha",
            "right": "delta",
            "winner": "delta",
            "loser": "alpha",
            "left_points": 98,
            "right_points": 107,
        }
    )
    playoff_state = moved.model_copy(
        update={"winners_bracket": (completed_game,), "completed_through_week": 13}
    )
    buyer = replace(runtime, league_state=playoff_state)
    artifact.league_state_id = playoff_state.state_id
    buyer_read = read(buyer, artifact, release, None)
    from fsffl.trade_decision.models import TradeLeg

    traded = proposal.model_copy(
        update={
            "side_a": TradeLeg(
                team_id="alpha", sends=(proposal.side_a.sends[0].model_copy(update={"pick_id": "pick:beta"}),)
            ),
            "side_b": TradeLeg(team_id="beta", sends=proposal.side_a.sends),
        }
    )
    from tests.test_native_trade_completion import seed, finish
    from tests.test_trade_intrinsic_roster_economics import resolutions

    economics = bind_trade_intrinsic_values(buyer, traded, buyer_read, roster_resolutions=resolutions())
    result = seed(buyer, artifact, traded)
    result["horizon_asset_economics"] = economics
    assert finish(buyer, traded, result)["native_completion"]["status"] == "complete"
    assert economics["source"]["pick_sources"]["pick:alpha"]["rule_slot"] == 3
    for horizon in ("three_year", "career"):
        assert economics[horizon]["side_b"]["sent_mean"] == release.slot_point(
            round_number=1, slot=3, draft_season=2027, horizon=horizon
        )
    conflict = state.model_copy(
        update={
            "draft_picks": tuple(
                p.model_copy(update={"verified_slot": 2}) if p.original_team_id == "alpha" else p
                for p in state.draft_picks
            )
        }
    )
    for wrong_state, wrong_release in [
        (conflict, release),
        (state, release.model_copy(update={"scoring_signature": "other"})),
    ]:
        values, _ = published_pick_values(replace(runtime, league_state=wrong_state), wrong_release, None)
        assert "pick:alpha" not in values["career"]


def test_sleeper_keeps_only_settled_regular_record():
    from fsffl.providers.sleeper import SleeperNormalizer
    from tests.test_sleeper_normalizer import bundle, AS_OF

    base = bundle()
    rosters = tuple(
        dict(r, settings={**r.get("settings", {}), "wins": 3, "losses": 1, "ties": 0}) for r in base.rosters
    )

    def normalize(week, scored=4):
        league = dict(
            base.league,
            settings={
                **base.league["settings"],
                "playoff_week_start": 5,
                "leg": week,
                "last_scored_leg": scored,
            },
        )
        return SleeperNormalizer().normalize(replace(base, league=league, rosters=rosters), as_of=AS_OF)

    assert all(r.final_regular_record is None for r in normalize(4).team_states)
    assert normalize(5, 3).final_regular_totals_week is None
    assert all(r.final_regular_record == (3, 1, 0) for r in normalize(5).team_states)


def test_first_post_correction_and_later_confirmation_without_a_board():
    from datetime import timedelta
    from fsffl.product.runtime import PrivateBetaRuntimeStore

    base = saved_state(14, rounds())
    origins = [r.team_id for r in base.team_states]
    base = factual(base, [(100 + i, (7, 7, 0)) for i in range(len(origins))])
    initial = base.model_copy(update={"regular_totals_observed_leg": 14, "regular_totals_confirmed": False})
    store = PrivateBetaRuntimeStore()
    first = configured(initial)
    order = settled_origin_order(first, 2026)
    a, b = sorted((k for k, v in order.items() if v.slot), key=lambda k: order[k].slot)[:2]
    assert (order[a].slot, order[b].slot) == (1, 2) and order[a].provisional
    store.set_league_state("owner", initial)
    moved = initial.model_copy(
        update={
            "as_of": initial.as_of + timedelta(days=1),
            "team_states": tuple(
                r.model_copy(update={"max_points_for": 0}) if r.team_id == b else r
                for r in initial.team_states
            ),
        }
    )
    posted = store.prepare_account_league_state("owner", moved)
    assert not posted.regular_totals_confirmed
    store.set_league_state("owner", posted)
    assert not store.prepare_account_league_state("owner", moved).regular_totals_confirmed
    final = moved.model_copy(
        update={"as_of": moved.as_of + timedelta(days=7), "regular_totals_observed_leg": 15}
    )
    checked = store.prepare_account_league_state("owner", final)
    order = settled_origin_order(configured(checked), 2026)
    assert checked.regular_totals_confirmed and (order[a].slot, order[b].slot) == (2, 1)
    assert not order[a].provisional


def test_playoff_finish_uses_verified_final_and_independent_origins():
    state = saved_state(17, rounds())
    ids = {int(t.provider_refs[0].external_id): t.team_id for t in state.teams}
    wins = {1: 7, 2: 10, 5: 9, 9: 8}
    totals = [
        (100 + i, (w, 14 - w, 0))
        for i, r in enumerate(state.team_states)
        for w in [wins.get(int(r.team_id.split(":")[-1]), 7)]
    ]
    state = configured(factual(state, totals).model_copy(update={"overall_record_standings": True}))

    def ranks(s):
        return {i: settled_origin_order(s, 2026)[ids[i]].slot for i in [9, 2, 1, 5, 12, 8]}

    assert list(ranks(state).values()) == list(range(7, 13))
    assert ranks(state.model_copy(update={"overall_record_standings": False}))[9] is None
    broken = state.winners_bracket[-1].model_copy(update={"winner": ids[12]})
    assert all(
        v is None
        for v in ranks(
            state.model_copy(update={"winners_bracket": (*state.winners_bracket[:-1], broken)})
        ).values()
    )
    tied = state.model_copy(
        update={
            "team_states": tuple(
                r.model_copy(update={"final_regular_record": (8, 6, 0)}) if r.team_id == ids[2] else r
                for r in state.team_states
            )
        }
    )
    assert list(ranks(tied).values()) == [None, None, 9, 10, 11, 12]


def test_standard_mechanism_with_different_playoff_terms_cannot_certify_slots():
    state = configured(saved_state(17, rounds()), "record", "record_h2h_points_for")
    policy = state.draft_order_policies[-1]
    changed = tuple(
        term.model_copy(update={"value": "custom_order"}) if term.name == "playoff_order_policy" else term
        for term in policy.parameters
    )
    state = state.model_copy(
        update={"draft_order_policies": (policy.model_copy(update={"parameters": changed}),)}
    )
    order = settled_origin_order(state, 2026)
    assert len(order) == state.league.rules.team_count
    assert all(row.slot is None and "unsupported" in row.reason for row in order.values())


def test_2027_board_and_controlled_36_asset_replay():
    from fsffl.state.settled_draft_order import pick_positions
    from fsffl.product.league_atlas import _pick_map
    from fsffl.product.runtime import league_material_fingerprint
    from tests.test_fsffl_rookie_rollover import packet, normalize
    from fsffl.providers.sleeper_rookie_window import acquire
    from fsffl.state.postseason import BracketGame

    # Input independent of the historical board. Two transferred firsts and
    # the third original franchise's second belong to the twelfth franchise.
    raw = packet("complete", used=8)
    league = dict(
        raw["league"],
        season="2026",
        settings=dict(
            draft_rounds=3, playoff_week_start=15, playoff_teams=6, divisions=0, last_scored_leg=17
        ),
    )
    raw["league"] = league
    raw["rosters"] = [dict(roster_id=i, owner_id=f"u{i}", players=[], starters=[]) for i in range(1, 13)]
    raw["traded_picks"] = [
        dict(season="2027", round=r, roster_id=i, owner_id=12) for i, r in ((3, 2), (2, 1), (9, 1))
    ]
    board = dict(
        league_id="next",
        season="2026",
        draft_id="regular",
        type="linear",
        status="complete",
        settings=dict(teams=12, rounds=3),
        draft_order={f"u{i}": 13 - i for i in range(1, 13)},
    )
    rows = [
        dict(
            pick_no=i,
            round=1 + (i - 1) // 12,
            draft_slot=1 + (i - 1) % 12,
            draft_id="regular",
            player_id=str(i),
        )
        for i in range(1, 37)
    ]

    def snapshot(*drafts):
        data = {"/league/next/drafts": [board, *drafts], "/draft/regular/picks": rows}
        return normalize({**raw, **acquire(data.__getitem__, league)})

    state = snapshot()
    assert len(state.draft_picks) == 108
    assert not any(p.verified_slot for p in state.draft_picks)
    team = lambda n: f"sleeper:next:team:{n}"
    path = tuple(
        g.model_copy(
            update={
                k: team(int(getattr(g, k).split(":")[-1])) if getattr(g, k) else None
                for k in ("left", "right", "winner", "loser")
            }
        )
        for g in saved_state(17, rounds()).winners_bracket
    )
    state = configured(
        factual(
            state.model_copy(
                update=dict(winners_bracket=path, overall_record_standings=True, completed_through_week=17)
            ),
            [(100 + i, (i, 14 - i, 0)) for i in range(1, 13)],
        ),
        tie="record_h2h_points_for",
    )
    order = [3, 4, 6, 7, 10, 11, 2, 9, 1, 5, 12, 8]
    positions = pick_positions(state)
    expected = {f"sleeper:next:pick:2027:{r}:{n}": j for r in range(1, 4) for j, n in enumerate(order, 1)}
    assert {k: v.slot for k, v in positions.items() if v.slot} == expected
    target = "sleeper:next:pick:2027:2:3"
    trade = build_trade_center_browser_view(state, focal_team_id=team(12))
    assert next(a.label for a in trade.focal_team.assets if a.pick_id == target) == "2027 2.01"
    atlas = next(row for t in _pick_map(state)["teams"] for row in t["owned"] if row["pick_id"] == target)
    assert (atlas["owner_team_id"], atlas["position_label"]) == (team(12), "2027 2.01")
    policy = state.draft_order_policies[-1]
    restricted = policy.model_copy(
        update={
            "parameters": tuple(p for p in policy.parameters if p.name != "origin_slot_carries_across_rounds")
        }
    )
    limited = state.model_copy(update={"draft_order_policies": (restricted,)})
    assert pick_positions(limited)[target].slot is None
    assert league_material_fingerprint(limited) != league_material_fingerprint(state)
    upcoming = dict(
        board,
        season="2027",
        draft_id="rookies",
        status="pre_draft",
        draft_order={f"u{i}": i for i in range(1, 13)},
    )
    official = snapshot(upcoming)
    assert len([p for p in official.draft_picks if p.verified_slot]) == 36
    assert pick_positions(official)[target].status == "official"
    assert pick_positions(official)[target].slot == 3
    for wrong in (
        dict(upcoming, type="snake"),
        dict(upcoming, league_id="foreign"),
        dict(upcoming, slot_to_roster_id={"1": 3}),
    ):
        assert not any(p.verified_slot for p in snapshot(wrong).draft_picks)
    combined = state.model_copy(update={"draft_picks": official.draft_picks})
    assert pick_positions(combined)[target].status == "conflict"
    partial = state.model_copy(update={"draft_picks": tuple(
        p.model_copy(update={"verified_slot": 2}) if p.pick_id == target else p
        for p in state.draft_picks
    )})
    disputed = pick_positions(partial)
    # Claiming 2.02 for the first origin also disputes the second origin.
    assert {k for k, v in disputed.items() if v.status == "conflict"} == {
        key for key, slot in expected.items() if slot in (1, 2)
    }
    assert league_material_fingerprint(state) != league_material_fingerprint(combined)


def test_cold_recovery_same_leg_and_correction_after_confirmation():
    from datetime import timedelta
    from fsffl.state.history import InMemorySnapshotStore
    from fsffl.product.runtime import PrivateBetaRuntimeStore, league_material_fingerprint
    from fsffl.state.settled_draft_order import confirm_regular_totals

    state = factual(saved_state(14, rounds()), [(100 + i, (6, 8, 0)) for i in range(12)])
    base = state.model_copy(update=dict(regular_totals_observed_leg=14, regular_totals_confirmed=False))
    store = PrivateBetaRuntimeStore()
    store._state_history = InMemorySnapshotStore([load_state_json(base.canonical_json())])

    def next_report(prev, leg):
        return prev.model_copy(
            update=dict(
                as_of=prev.as_of + timedelta(days=1),
                regular_totals_observed_leg=leg,
                regular_totals_confirmed=False,
            )
        )

    assert not store.prepare_account_league_state("a", next_report(base, 14)).regular_totals_confirmed
    confirmed = store.prepare_account_league_state("a", next_report(base, 15))
    assert confirmed.regular_totals_confirmed
    assert load_state_json(confirmed.canonical_json()).regular_totals_confirmed
    revised = next_report(confirmed, 15).model_copy(
        update={
            "team_states": tuple(
                r.model_copy(update={"max_points_for": 200}) if i == 2 else r
                for i, r in enumerate(base.team_states)
            )
        }
    )
    assert not confirm_regular_totals(revised, confirmed).regular_totals_confirmed
    assert not confirm_regular_totals(next_report(revised, 15), revised).regular_totals_confirmed
    again = confirm_regular_totals(next_report(revised, 16), revised)
    assert again.regular_totals_confirmed
    assert league_material_fingerprint(again) != league_material_fingerprint(revised)
    assert not store.prepare_account_league_state("b", base).draft_order_policies


def test_official_pick_with_no_simulation_reaches_adjusted_final_decision():
    from fsffl.product.trade_intrinsic_evidence import build_trade_intrinsic_evidence
    from tests.test_trade_intrinsic_roster_economics import resolutions
    from tests.test_native_trade_completion import seed, finish

    runtime, record, proposal, release = fixture()
    before, _ = published_pick_values(runtime, release, "sim")
    assert [before[h]["pick:beta"] for h in ("three_year", "career")] == [110.67, 186.0]
    picks = tuple(
        p.model_copy(update={"verified_slot": i}) for i, p in enumerate(runtime.league_state.draft_picks, 1)
    )
    state = runtime.league_state.model_copy(
        update={
            "draft_picks": picks,
            "pick_ownership": (
                PickOwnership(pick_id="pick:alpha", owner_team_id="beta"),
                PickOwnership(pick_id="pick:beta", owner_team_id="alpha"),
            ),
        }
    )
    runtime = replace(runtime, league_state=state, simulation_analytics=None)
    proposal = proposal.model_copy(
        update={
            "side_a": proposal.side_a.model_copy(
                update={"sends": (proposal.side_a.sends[0].model_copy(update={"pick_id": "pick:beta"}),)}
            )
        }
    )
    record.league_state_id = state.state_id
    result = seed(runtime, record, proposal)
    cuts = resolutions("a1")
    result["roster_legality"] = [r.model_dump(mode="json") for r in cuts]
    economics = build_trade_intrinsic_evidence(
        runtime,
        proposal,
        record=record,
        publication_validator=lambda c, r: True,
        roster_resolutions=cuts,
        pick_release=release,
    )
    result["horizon_asset_economics"] = economics
    assert economics["source"]["pick_sources"]["pick:beta"]["owner_team_id"] == "alpha"
    for h in ("three_year", "career"):
        point = release.slot_point(round_number=1, slot=2, draft_season=2027, horizon=h)
        assert point == {"three_year": 14.28, "career": 24.0}[h]
        assert economics[h]["side_a"]["sent_mean"] == economics[h]["side_b"]["received_mean"] == point
        net = economics[h]["roster_adjusted"]["side_a"]
        assert (
            net["roster_adjusted_intrinsic_delta"]
            == economics[h]["side_a"]["mean_delta"] - net["mandatory_cut_intrinsic_cost"]
        )
        assert net["cut_player_ids"] == ["a1"]
    decision = finish(runtime, proposal, result)
    assert decision["native_completion"]["status"] == "complete"
    assert decision["availability"]["final_trade_disposition"]
    for missing in (None, release.model_copy(update={"evaluation_season": 2027, "draft_season": 2028})):
        assert not published_pick_values(runtime, missing, None)[1]


def test_renewal_retains_prior_account_finish_but_not_prior_holder_or_price():
    from datetime import timedelta
    from fsffl.state.history import InMemorySnapshotStore
    from fsffl.product.runtime import PrivateBetaRuntimeStore
    from fsffl.state.settled_draft_order import pick_positions
    from tests.test_fsffl_rookie_rollover import normalize, packet
    from fsffl.state.postseason import BracketGame

    now = normalize(packet(assigned=False))
    parent = now.previous_league_id
    old = now.league.league_id
    # Same four provider roster identities in the predecessor, issued as 2026 State.
    import json

    payload = json.loads(now.canonical_json().replace(old, parent))
    payload.update(previous_league_id=None, rookie_pick_window=None)
    payload["league"]["season"] = 2026
    payload["league"]["rules"].update(
        playoff_team_count=2, playoff_start_week=15, fantasy_regular_season_end_week=14
    )
    payload["pick_ownership"] = [
        dict(pick_id=p["pick_id"], owner_team_id=p["original_team_id"]) for p in payload["draft_picks"]
    ]
    old_state = load_state_json(json.dumps(payload))
    old_state = old_state.model_copy(
        update=dict(
            as_of=now.as_of - timedelta(days=10),
            completed_through_week=14,
            winners_bracket=(
                BracketGame(
                    game=1,
                    week=15,
                    left=parent + ":team:3",
                    right=parent + ":team:4",
                    left_from=None,
                    right_from=None,
                    winner=None,
                    loser=None,
                    left_points=None,
                    right_points=None,
                ),
            ),
        )
    )
    old_state = factual(old_state, [(100 - i, (7, 7, 0)) for i in range(4)])
    store = PrivateBetaRuntimeStore()
    store._state_history = InMemorySnapshotStore([old_state])
    repo = store.account_rule_settings
    rules = repo.prepare(
        "owner",
        parent,
        2026,
        LeagueRuleChanges(),
        DraftOrderSettings(non_playoff_order="max_pf", playoff_order="elimination", tiebreak="record"),
        saved_at=old_state.as_of,
    )
    repo.save("owner", rules, expected_revision=None)
    restored = store.prepare_account_league_state("owner", now)
    target = old + ":pick:2027:1:2"
    row = pick_positions(load_state_json(restored.canonical_json()))[target]
    assert (row.status, row.slot) == ("settled", 1)
    assert next(o.owner_team_id for o in restored.pick_ownership if o.pick_id == target) == old + ":team:4"
    assert not store.prepare_account_league_state("other", restored).linked_draft_finish
    assert (
        pick_positions(store.prepare_account_league_state("owner", normalize(packet())))[target].status
        == "conflict"
    )
    runtime, _, _, release = fixture()
    assert not published_pick_values(replace(runtime, league_state=restored), release, None)[1]


def test_saved_max_pf_h2h_tie_requires_complete_matchups():
    state = saved_state(14, rounds())
    totals = [(100 if int(r.team_id.split(":")[-1]) in (3, 4) else 200, (7, 7, 0)) for r in state.team_states]
    state = configured(factual(state, totals), tie="record_h2h_points_for")
    team = state.league.league_id + ":team:3"
    assert settled_origin_order(state, 2026)[team].slot == 1
    incomplete = state.model_copy(update={"matchups": tuple(m for m in state.matchups if m.week != 1)})
    assert settled_origin_order(incomplete, 2026)[team].slot is None


def test_sync_probe_observes_next_board_and_scoring_leg_without_a_new_fetch():
    from fsffl.providers.sleeper_live import SleeperLiveSource
    from tests.test_fsffl_rookie_rollover import NOW, PARENT

    league = dict(league_id=PARENT, season="2026", settings=dict(draft_rounds=3, last_scored_leg=14))
    drafts = []
    calls = []

    def fetch(url):
        calls.append(url)
        if url.endswith("/league/" + PARENT):
            return league
        if url.endswith("/drafts"):
            return drafts
        if url.endswith("/state/nfl"):
            return dict(season="2026", week=15)
        return []

    live = SleeperLiveSource(http_get_json=fetch, clock=lambda: NOW)

    def probe():
        calls.clear()
        value = live.fetch_sync_probe(league_external_id=PARENT).fingerprint
        assert len([url for url in calls if url.endswith("/drafts")]) == 1
        assert not any("/draft/" in url for url in calls)
        return value

    before = probe()
    drafts.append(
        dict(
            draft_id="upcoming",
            league_id=PARENT,
            season="2027",
            type="linear",
            status="pre_draft",
            settings=dict(rounds=3, teams=12),
            draft_order={"u1": 1},
        )
    )
    after = probe()
    assert before != after == probe()
    league["settings"]["last_scored_leg"] = 15
    assert after != probe()
