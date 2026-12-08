from types import SimpleNamespace

from fsffl.product.weekly_story_expansion import late_race_story, player_recap_pitches


def test_transaction_pitches_need_verified_starter_points_and_trade_opponent():
    games = [
        dict(a="A", b="B", a_points=124, b_points=115),
        dict(a="C", b="D", a_points=104, b_points=99),
    ]
    boxes = {"A": {"p1": 28, "fill": 96}, "C": {"p2": 20, "fill": 84}}
    receipts = {("A", "p1"): ("trade-reunion", "B"), ("C", "p2"): ("waiver-rescue", None)}
    players = {"p1": "Traded Starter", "p2": "Waiver Starter"}
    found = player_recap_pitches(games, boxes, receipts, players)
    assert found[("A", "B")][0]["cue"] == "trade-reunion"
    assert found[("C", "D")][0]["cue"] == "waiver-rescue"
    assert player_recap_pitches(games, {"A": {"p1": 28}}, receipts, players) == {}
    assert ("A", "B") not in player_recap_pitches(
        games, boxes, {**receipts, ("A", "p1"): ("trade-reunion", "D")}, players
    )
    assert ("A", "B") not in player_recap_pitches(
        [dict(games[0], b_points=80)], boxes, receipts, players
    )
    assert player_recap_pitches([dict(games[0], b_points=124)], boxes, receipts, players) == {}


def test_three_weeks_names_a_third_club_without_promising_a_playoff_berth():
    rules = SimpleNamespace(qualification_unavailability_reason=lambda: None)
    teams = [dict(id=i, record=[w, 11-w, 0]) for i,w in zip("ABCD", (7, 5, 4, 2))]
    slate = [[("A", "B"), ("C", "D")], [("A", "C"), ("B", "D")], [("A", "D"), ("B", "C")]]
    result = late_race_story(teams, slate, 3, 2, rules)
    assert result == dict(cue="rooting-interest", team="C", rival="B", help_winner="A",
                          opponent="D", moves_ahead=False)
    assert late_race_story(teams, slate[:-1], 3, 2, rules) is None
    assert late_race_story(teams, slate, 3, 2, None) is None
    assert late_race_story(teams, [slate[0], [("A", "C"), ("A", "D")], slate[2]], 3, 2, rules) is None


def test_two_week_clinch_counts_every_points_tiebreak_as_a_risk():
    rules = SimpleNamespace(qualification_unavailability_reason=lambda: None)
    teams = [dict(id=i, record=[w, 12-w, 0]) for i,w in zip("ABCD", (9, 6, 5, 5))]
    slate = [[("A", "D"), ("B", "C")], [("A", "B"), ("C", "D")]]
    result = late_race_story(teams, slate, 2, 2, rules)
    assert result == dict(cue="clinch", team="B", game=["B", "C"], help_winner="A", help_loser="D",
                          proof=dict(floor=[7, 7, 0], spots=2, rivals=1))
    teams[-1]["record"] = [6, 6, 0]  # D could tie B even with the named help.
    assert (late_race_story(teams, slate, 2, 2, rules) or {}).get("cue") != "clinch"


def test_receipts_reject_future_same_day_and_wrong_owner():
    from datetime import date, datetime, timezone
    from unittest.mock import patch

    from fsffl.product import weekly_story_expansion as expansion

    def at(day):
        return datetime(2026, 10, day, tzinfo=timezone.utc)

    asset = lambda ref: SimpleNamespace(kind="player", asset_ref=ref)
    def move(kind, day, ref, roster=1, owner="m1", dispose=False):
        return SimpleNamespace(completed_at=at(day), event=SimpleNamespace(
            kind=kind, owner_id=owner, roster_id=roster,
            acquired=() if dispose else (asset(ref),),
            disposed=(asset(ref),) if dispose else ()))

    recent = (
        move("waiver", 14, "valid"), move("waiver", 16, "on-kickoff"),
        move("waiver", 17, "after"), move("waiver", 14, "wrong-owner", owner="m2"),
    )
    activity = SimpleNamespace(season=2026, league_external_id="123", cutoff=at(20),
                               recent_moves=recent, waiver_examples=(recent[0],), missing_completion_count=0)
    profile = SimpleNamespace(league_family_id="fam", owner_id="m1", as_of=at(20), current_season_activity=activity)
    state = SimpleNamespace(as_of=at(20), league=SimpleNamespace(
        season=2026, provider_refs=[SimpleNamespace(provider="sleeper", external_id="123")]))
    record = SimpleNamespace(error=None, sleeper_league_external_id="123",
                             result=SimpleNamespace(league_family_id="fam", profiles=[profile],
                                                    current_owner_by_roster=[(1, "m1"), (2, "m2")]))
    trade = [move("trade", 10, "returning", roster=2, owner="m2", dispose=True),
             move("trade", 10, "returning")]
    with (
        patch.object(expansion, "weekly_kickoff_day", return_value=date(2026, 10, 16)),
        patch("fsffl.product.trade_edition.collect_trades", return_value=("123", {}, at(20), [trade])),
    ):
        assert expansion.receipt_evidence(state, record, {1: "A", 2: "B"}, 6) == {
            ("A", "valid"): ("waiver-rescue", None),
            ("A", "returning"): ("trade-reunion", "B"),
        }
        activity.recent_moves = (*recent, move("drop", 15, "valid", dispose=True))
        assert ("A", "valid") not in expansion.receipt_evidence(state, record, {1: "A", 2: "B"}, 6)
        activity.recent_moves = (*activity.recent_moves, move("free_agent", 15, "valid"))
        assert ("A", "valid") not in expansion.receipt_evidence(state, record, {1: "A", 2: "B"}, 6)
        activity.recent_moves = recent
        activity.missing_completion_count = 1
        assert expansion.receipt_evidence(state, record, {1: "A", 2: "B"}, 6) == {}
        activity.missing_completion_count = 0
        record.sleeper_league_external_id = "999"
        assert expansion.receipt_evidence(state, record, {1: "A", 2: "B"}, 6) == {}


def test_whole_playoff_field_distinguishes_clinched_path_in_play_and_out():
    from fsffl.product.weekly_story_expansion import playoff_race_field

    rules = SimpleNamespace(qualification_unavailability_reason=lambda: None)
    ids = "ABCDEF"
    teams = [dict(id=i, record=r) for i,r in zip(ids,
        [(10,2,0),(8,4,0),(7,5,0),(6,5,1),(6,6,0),(0,12,0)])]
    remaining = [[("A","F"),("B","E"),("C","D")], [("A","B"),("C","E"),("D","F")]]
    result = playoff_race_field(teams, remaining, 13, 3, rules)
    assert "A" in result["clinched"]
    assert result["eliminated"] == ["F"]
    assert {t["team"] for t in result["paths"]} | set(result["clinched"]) == set(ids)-{"F"}
    b = next(t for t in result["paths"] if t["team"]=="B")
    assert b["status"]=="clinch_this_week" and b["opponent"]=="E"
    # Missing a future game cannot yield an official-looking record path.
    assert playoff_race_field(teams, [remaining[0],remaining[1][:-1]], 13, 3, rules) is None
    assert playoff_race_field(teams, remaining, 13, 3, None) is None


def test_a_rival_who_could_tie_counts_against_a_guarantee():
    from fsffl.product.weekly_story_expansion import playoff_race_field

    rules = SimpleNamespace(qualification_unavailability_reason=lambda: None)
    teams = [dict(id=i, record=[w, 13-w,0]) for i,w in zip("ABCD", [9,7,7,6])]
    field = playoff_race_field(teams, [[("A","B"),("C","D")]], 14,2,rules)
    # D can draw level with B if B loses, but still cannot be proven out on record.
    assert not field["eliminated"]
    d=next(row for row in field["paths"] if row["team"]=="D")
    assert d["status"] == "in_play"


def test_sleeper_handle_is_not_used_as_a_publication_alias():
    from fsffl.product.weekly_report import build_weekly_report

    ida,idb="sleeper:42:team:1","sleeper:42:team:2"
    state=SimpleNamespace(
        teams=[SimpleNamespace(team_id=ida,display_name="privateHandle1"),
               SimpleNamespace(team_id=idb,display_name="privateHandle2")],
        league=SimpleNamespace(name="Sample",season=2026,rules=SimpleNamespace(
            fantasy_regular_season_end_week=14,playoff_team_count=None,
            playoff_rules=None,playoff_start_week=None)),
        matchups=[],as_of=__import__("datetime").datetime(2026,12,1),
        completed_through_week=None,state_id="test",players=[])
    edition=build_weekly_report(state,None,franchise_names={ida:"Chef Niners"})
    assert {r["name"] for r in edition["teams"]}=={"Chef Niners","Team 2"}
