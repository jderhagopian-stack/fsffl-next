from copy import deepcopy
from datetime import UTC, datetime

import pytest

from fsffl.product.championship_edition import build_championship
from fsffl.product.championship_routes import ChampionshipArchive, _linked_league, _narratives


def _box(roster, points):
    return dict(roster_id=roster, points=points, matchup_id=1, starters=[str(roster)],
                starters_points=[points])


@pytest.fixture
def finished():
    return {
        "league": {"league_id": "10", "season": "2025", "status": "complete",
                   "settings": {"playoff_week_start": 3, "playoff_teams": 2, "last_scored_leg": 3}},
        "rosters": [{"roster_id": n, "owner_id": str(n)} for n in (1, 2)],
        "users": [{"user_id": str(n), "metadata": {"team_name": name}}
                  for n, name in ((1, "Foxes"), (2, "Hawks"))],
        "weeks": {"1": [_box(1, 90), _box(2, 101)], "2": [_box(1, 110), _box(2, 99)],
                  "3": [_box(1, 135), _box(2, 111)]},
        "bracket": [{"m": 20, "p": 1, "r": 1, "t1": 1, "t2": 2, "w": 1, "l": 2}],
        "transactions": [{"transaction_id": "16", "status": "complete", "type": "trade",
                          "adds": {"1": 1, "2": 2}, "drops": {"1": 2, "2": 1}, "status_updated": 1756338474472}],
    }


def _build(finished, *, final_cutoff=datetime(2025, 12, 26, tzinfo=UTC)):
    return build_championship([finished], {"1": "Test Starter", "2": "Other Starter"}, _narratives(),
                              final_cutoff=final_cutoff)


def test_magazine_uses_verified_winner_and_exact_receipt(finished):
    result = _build(finished)
    assert (result["champion"], result["runnerUp"], result["record"]) == ("Foxes", "Hawks", "1–1")
    assert result["leagueChampions"][-1]["finalScore"] == result["winningPoints"] == 135
    assert result["leagueChampions"][-1]["regularGames"] == 2
    assert result["streak"] == 2
    assert result["timeline"][-1]["games"] == 2
    assert result["allPlay"] == 1
    assert result["champion"] in result["stories"]["final"]["body"]
    assert result["featured"]["incoming"] == ["Test Starter"]
    assert result["featured"]["outgoing"] == ["Other Starter"]
    assert result == _build(finished)


@pytest.mark.parametrize("problem", ["missing", "wrong_winner", "unfinalized", "partial_week", "multi_week"])
def test_magazine_requires_factual_completed_results(finished, problem):
    if problem == "missing":
        finished["bracket"] = []
    elif problem == "wrong_winner":
        finished["bracket"][0].update(w=2, l=1)
    elif problem == "unfinalized":
        finished["league"]["status"] = "in_season"
    elif problem == "partial_week":
        finished["weeks"]["1"].pop()
    else:
        finished["league"]["settings"]["playoff_round_type"] = 1
    with pytest.raises(ValueError):
        _build(finished)


def test_missing_cutoff_withholds_claims_and_later_moves_do_not_replace_earlier_receipt(finished):
    post_final = deepcopy(finished["transactions"][0])
    post_final.update(transaction_id="17", status_updated=1769999999999)
    baseline = _build(finished)
    finished["transactions"].append(post_final)
    assert _build(finished)["featured"] == baseline["featured"]
    preview = _build(finished, final_cutoff=None)
    assert preview["winningPoints"] == 135
    assert not preview["hasAcquisitionHistory"]
    assert preview["featured"] is None


class MemoryStore:
    def __init__(self):
        self.rows = {}

    def get_reusable_artifact(self, key):
        return self.rows.get(key)

    def put_immutable_artifact(self, record):
        return self.rows.setdefault(record.key, record)


def test_archive_is_account_scoped_first_publication_and_links_exact_season(finished):
    repository = MemoryStore()
    archive = ChampionshipArchive(repository)
    edition = _build(finished)
    assert archive.freeze("bob", edition) == (edition, True)
    archive.link("bob", "20", 2025, "10")
    assert ChampionshipArchive(repository).read_link("bob", "20", 2025) == edition
    assert archive.read_link("bob", "30", 2025) is None
    assert archive.read_link("alice", "20", 2025) is None
    assert archive.read_link("bob", "20", 2024) is None

    corrected = deepcopy(edition)
    corrected["winningPoints"] += 1
    assert archive.freeze("bob", corrected) == (edition, True)
    assert archive.freeze("alice", corrected) == (corrected, True)


def test_linked_archive_requires_real_ancestor_and_matching_provider_identity(finished):
    rows = {
        "20": {"league_id": "20", "season": "2026", "previous_league_id": "10"},
        "10": finished["league"],
    }
    class LinkedSource:
        def fetch_championship_evidence(self, league):
            return rows[league]

    assert _linked_league(LinkedSource(), "20", 2025) == finished["league"]
    with pytest.raises(ValueError, match="connected league"):
        _linked_league(LinkedSource(), "20", 2024)
    rows["10"] = {**rows["10"], "league_id": "99"}
    with pytest.raises(ValueError, match="could not be verified"):
        _linked_league(LinkedSource(), "20", 2025)


def test_two_title_rosters_require_explicit_earlier_winner_and_complete_lineups(finished):
    finished["weeks"]["3"][0]["players"] = ["1", "3"]
    prior = deepcopy(finished)
    prior["league"].update(league_id="9", season="2023", metadata={"latest_league_winner_roster_id": "1"})
    prior["rosters"][0]["settings"] = dict(wins=1, losses=1, ties=0, fpts=199, fpts_decimal=36)
    prior["weeks"]["3"][0]["players"] = ["1", "4"]
    prior["weeks"]["3"][0]["starters_points"] = [81]
    prior["transactions"] = []
    prior["bracket"] = []

    def edition():
        return build_championship([finished, prior], {"1": "Returning Starter"}, _narratives(),
                                  final_cutoff=datetime(2025, 12, 26, tzinfo=UTC))

    result = edition()
    assert [row["year"] for row in result["timeline"] if row["title"]] == [2023, 2025]
    assert result["continuity"]["retained"] == ["Returning Starter"]
    assert result["continuity"]["returningStarters"][0]["before"] == 81
    assert result["continuity"]["returningStarters"][0]["after"] == 135

    prior["league"].pop("metadata")
    result = edition()
    assert result["continuity"] is None
    assert result["timeline"][0]["record"] == "1–1"
    assert result["timeline"][0]["games"] == 2
    finished["league"]["metadata"] = {"latest_league_winner_roster_id": "2"}
    with pytest.raises(ValueError, match="winner conflicts"):
        edition()


def test_pick_bill_counts_transfers_for_the_shown_classes_only(finished):
    from fsffl.product.championship_edition import _pick_spend

    trade = {"type": "trade", "draft_picks": [
        {"season": "2026", "round": 1, "roster_id": 2, "owner_id": 1, "previous_owner_id": 2},
        {"season": "2026", "round": 1, "roster_id": 1, "owner_id": 2, "previous_owner_id": 1},
        {"season": "2027", "round": 2, "roster_id": 2, "owner_id": 2, "previous_owner_id": 1},
        {"season": "2029", "round": 3, "roster_id": 1, "owner_id": 2, "previous_owner_id": 1},
    ]}
    owners = {1: "one", 2: "two"}
    moves = [(datetime(2025, 4, 17, tzinfo=UTC), "10", "first", 1, owners, trade),
             (datetime(2024, 4, 17, tzinfo=UTC), "9", "older", 1, owners, trade)]
    bill = _pick_spend(moves, finished["league"]["league_id"], 2025)
    assert bill["trades"] == 1
    assert bill["roundFlows"] == [
        {"round": 1, "received": 1, "sent": 1},
        {"round": 2, "received": 0, "sent": 1},
    ]


def test_title_week_bios_join_by_exact_identity_and_withhold_conflicts(monkeypatch):
    from fsffl.providers import trade_report_results

    def record(player, week="17", born="2000-10-01"):
        return {"season": "2025", "game_type": "REG", "week": week, "sleeper_id": player,
                "position": "RB", "birth_date": born, "status": "ACT"}

    monkeypatch.setattr(trade_report_results, "_rows", lambda _: iter([
        record("1"), record("1", week="16", born="1990-10-01"),
        record("2"), record("2", born="1999-10-01"),
        record("3", born="unknown"),
    ]))
    bios = trade_report_results.weekly_player_bios(2025, 17, {"1", "2", "3"})
    assert set(bios) == {"1"}
    assert bios["1"][0].isoformat() == "2000-10-01"


def test_repeat_outlook_uses_birthdays_at_the_title_date_and_keeps_missing_bench_scores():
    from datetime import date

    from fsffl.product.championship_edition import _runway

    starters = [{"id": "sleeper:player:1", "name": "Young Starter", "points": 12},
                {"id": "sleeper:player:2", "name": "Veteran Back", "points": 24}]
    bios = {"1": (date(2000, 12, 31), "QB", "ACT"),
            "2": (date(1996, 6, 1), "RB", "ACT"),
            "3": (date(2002, 1, 1), "RB", "RES")}
    box = {"players": ["1", "2", "3"], "starters": ["1", "2"]}
    result = _runway(starters, box, {"3": "Reserve Back"}, bios, date(2025, 12, 25), 36)
    assert result["young"][0]["age"] == 24
    assert result["veteranBacks"][0]["age"] == 29
    assert result["veteranShare"] == pytest.approx(2 / 3)
    assert result["benchBacks"] == [
        {"id": "sleeper:player:3", "name": "Reserve Back", "status": "Reserve", "points": None},
    ]

    assert _runway(starters, box, {}, {"1": bios["1"]}, date(2025, 12, 25), 36) is None
    adjusted = _runway(starters, box, {}, bios, date(2025, 12, 25), 40)
    assert adjusted["veteranShare"] is None


def test_season_contributions_count_starts_once_and_withhold_partial_scoring(finished):
    from fsffl.product.championship_edition import _starting_contributions

    finished["weeks"]["1"][0]["players_points"] = {"1": 90, "3": 200}
    assert _starting_contributions(finished, 1, 2, [3], {"1": "Starter"}) == [
        {"id": "sleeper:player:1", "name": "Starter", "regular": 200, "playoffs": 135},
    ]
    finished["weeks"]["2"][0]["starters_points"] = []
    assert _starting_contributions(finished, 1, 2, [3], {"1": "Starter"}) == []


def test_historical_title_week_score_requires_a_declared_winner_and_unique_pair(finished):
    from fsffl.product.championship_edition import _previous_champions

    franchises = {"10": {1: "Foxes", 2: "Hawks"}}
    finished["bracket"] = []
    assert _previous_champions([finished], franchises, "1") == ([], None)
    finished["league"]["metadata"] = {"latest_league_winner_roster_id": "1"}
    champions, earlier = _previous_champions([finished], franchises, "1")
    assert champions[0]["margin"] == 24
    assert earlier["games"] == [{"week": 3, "points": 135, "opponentPoints": 111, "opponent": "Hawks"}]
    finished["weeks"]["3"].append(_box(3, 59))
    champions, earlier = _previous_champions([finished], franchises, "1")
    assert "margin" not in champions[0]
    assert not earlier["games"]


def test_record_chart_finish_uses_verified_winners_bracket(finished):
    from fsffl.product.championship_edition import _season_finish

    finished["rosters"].append({"roster_id": 3, "owner_id": "3"})
    assert _season_finish(finished, 1, "1") == "Champion"
    assert _season_finish(finished, 2, "1") == "Runner-up"
    assert _season_finish(finished, 3, "1") == "Missed playoffs"
    assert _season_finish(finished, 1, "2") == "Finish unverified"
    finished["bracket"][0]["w"] = 2
    assert _season_finish(finished, 1, "1") == "Finish unverified"
    finished["bracket"] = []
    assert _season_finish(finished, 1, "1") == "Champion"
    assert _season_finish(finished, 2, "1") == "Finish unverified"


def test_trade_payoff_counts_only_final_starters_with_verified_receipt_identity():
    from fsffl.product.championship_edition import _linked_trade_payoff

    starters = [
        {"name": "Maye", "receipt": "two-seasons-ago", "points": 32.44},
        {"name": "Henry", "receipt": "deadline", "points": 45.60},
        {"name": "Kelce", "receipt": "deadline", "points": 6.10},
        {"name": "Other", "receipt": "different", "points": 104.36},
    ]
    result = _linked_trade_payoff(starters, "two-seasons-ago", "deadline", 188.50)
    assert result["players"] == ["Maye", "Henry", "Kelce"]
    assert result["points"] == 84.14
    assert result["share"] == pytest.approx(.446366)
    assert _linked_trade_payoff(starters, "two-seasons-ago", "deadline", 191)["share"] is None
    assert _linked_trade_payoff(starters, "missing", "deadline", 188.50) is None


def test_season_finish_distinguishes_first_round_and_semifinal_exits():
    from fsffl.product.championship_edition import _season_finish

    season = {
        "league": {"status": "complete", "settings": {
            "playoff_week_start": 3, "playoff_teams": 6, "last_scored_leg": 5,
        }},
        "rosters": [{"roster_id": team} for team in range(1, 7)],
        "weeks": {
            "3": [_box(3, 95), _box(6, 90), _box(4, 93), _box(5, 89)],
            "4": [_box(1, 101), _box(3, 95), _box(2, 98), _box(4, 93)],
            "5": [_box(1, 105), _box(2, 101)],
        },
        "bracket": [
            {"r": 1, "m": 1, "t1": 3, "t2": 6, "w": 3, "l": 6},
            {"r": 1, "m": 2, "t1": 4, "t2": 5, "w": 4, "l": 5},
            {"r": 2, "m": 3, "t1": 1, "t2": 3, "t2_from": {"w": 1}, "w": 1, "l": 3},
            {"r": 2, "m": 4, "t1": 2, "t2": 4, "t2_from": {"w": 2}, "w": 2, "l": 4},
            {"r": 3, "m": 5, "p": 1, "t1": 1, "t2": 2, "t1_from": {"w": 3},
             "t2_from": {"w": 4}, "w": 1, "l": 2},
        ],
    }
    assert _season_finish(season, 6, "1") == "Lost in Round 1"
    assert _season_finish(season, 3, "1") == "Lost in semifinal"


def test_reconstructed_finish_requires_known_rules_and_matching_opening_field():
    from fsffl.product.championship_edition import _standings_finish

    rosters = [{"roster_id": rid, "settings": {
        "wins": 1, "losses": 1, "ties": 0, "fpts": 100-rid, "fpts_decimal": 0,
        "fpts_against": 99, "fpts_against_decimal": 0,
    }} for rid in range(1, 7)]
    first = [_box(rid, 100-rid) for rid in range(1, 7)]
    for box in first:
        box["matchup_id"] = {1:1, 4:1, 2:2, 3:2, 5:3, 6:3}[box["roster_id"]]
    settings = {"divisions": 0, "playoff_seed_type": 0, "playoff_type": 0,
                "league_average_match": 0, "start_week": 1, "last_report": 2, "num_teams": 6,
                "playoff_week_start": 3, "playoff_teams": 4, "last_scored_leg": 4}
    season = {"league": {"status": "complete", "settings": settings},
              "rosters": rosters, "weeks": {"3": first}, "bracket": []}

    assert _standings_finish(season, 4, "1")["finish"] == "Lost in semifinal"
    assert _standings_finish(season, 5, "1") == {
        "finish": "Missed playoffs", "qualificationRank": 5, "qualificationCutoff": 4,
        "finishBasis": "standings_and_opening_scores",
    }
    assert _standings_finish(season, 5, "4") is None
    assert _standings_finish(season, 1, "1")["finish"] == "Made playoffs"

    settings["divisions"] = 2
    assert _standings_finish(season, 5, "1") is None
    settings["divisions"] = 0
    first[3]["matchup_id"] = 3
    assert _standings_finish(season, 5, "1") is None
    first[3]["matchup_id"] = 1
    rosters[4]["settings"]["fpts"] = rosters[3]["settings"]["fpts"]
    assert _standings_finish(season, 5, "1") is None
    rosters[4]["settings"]["fpts_against_decimal"] = 1
    assert _standings_finish(season, 5, "1") is None  # Points Against flips the field; scores no longer agree.

def test_narrative_uses_only_supplied_facts_and_preserves_real_zero():
    from fsffl.product.championship_edition import _story

    bank = {"final": ["The final\n{team} scored {points}.", "The margin\nWon by {margin}."]}
    facts = dict(team="Stars", points=0, margin=None)
    assert _story(bank, "final", "edition", **facts) == {
        "headline": "The final", "body": "Stars scored 0."}
    for missing in ("", "  ", None, float("nan")):
        assert _story(bank, "final", "edition", team="Stars", points=missing) is None


def test_scoring_rank_panel_uses_shared_ranks_and_omits_incomplete_seasons(finished):
    from fsffl.product.championship_edition import _scoring_ranks

    old = deepcopy(finished)
    old["league"].update(league_id="9", season="2024")
    old["weeks"]["2"].pop()
    panels = _scoring_ranks([finished, old], {"10": {1: "One", 2: "Two"}, "9": {1: "A", 2: "B"}},
                            {1: 200., 2: 200.})
    assert len(panels) == 1
    assert panels[0]["basis"] is None
    assert [t["rank"] for t in panels[0]["teams"]] == [1, 1]


def test_regular_rank_panel_uses_matchups_ties_and_provider_overrides(finished):
    from fsffl.product.championship_edition import regular_rank_panel

    finished["weeks"]["1"][0]["custom_points"] = 101
    panel = regular_rank_panel(finished, {1: "One", 2: "Two"})
    first, second = panel["teams"]
    assert first["values"] == dict(points=211, against=200, wins=1, winPct=75, allPlay=75,
                                   ppg=105.5, margin=5.5, peak=110, floor=101)
    assert first["ranks"]["against"] == 2
    assert second["ranks"]["wins"] == 2
    assert first["ranks"]["ppg"] == first["rank"] == 1
    finished["weeks"]["1"].pop()
    with pytest.raises(ValueError, match="complete scorecard"):
        regular_rank_panel(finished, {1: "One", 2: "Two"})


def test_rank_supplement_upgrades_frozen_editions_and_reuses_only_verified_league(finished):
    from types import SimpleNamespace as Ns
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from fsffl.product.championship_routes import install_championship_routes

    repository = MemoryStore()
    archive = ChampionshipArchive(repository)
    edition = _build(finished)
    for team in edition["scoringRanks"][0]["teams"]:
        del team["ranks"], team["values"]
    archive.freeze("first", edition)
    archive.link("first", "20", 2025, "10")
    calls = []
    class Source:
        def fetch_championship_evidence(self, league, part=""):
            calls.append((league, part))
            if not part:
                if league == "10":
                    return finished["league"]
                return dict(league_id=league, season="2026", previous_league_id="10" if league=="20" else None)
            if part in ("users", "rosters"):
                return finished[part]
            if part.startswith("transactions/"):
                return [dict(transaction_id="verified", type="trade", status="complete", roster_ids=[1, 2],
                             status_updated=1738368000000, draft_picks=[dict(round=1, previous_owner_id=1, owner_id=2)])]
            return finished["weeks"][part.split("/")[1]]

    user = ["first"]
    state = Ns(state_id="state", as_of=datetime(2026, 1, 20, tzinfo=UTC), league=Ns(season=2026, provider_refs=[Ns(provider="sleeper", external_id="20")]))
    store = Ns(get=lambda _: Ns(league_state=state))
    app = FastAPI()
    install_championship_routes(app, store, repository, lambda:user[0], source_factory=lambda **_:Source())
    client = TestClient(app)
    url = "/api/reports/championship/2025?state_id=state&rank_panel=true"
    response = client.post(url)
    assert response.status_code == 200
    assert response.json()["panel"]["teams"][0]["ranks"]["wins"] == 1
    assert ("10", "matchups/3") not in calls
    calls.clear()
    assert client.post(url).json() == response.json()
    assert not calls
    assert "ranks" not in client.post("/api/reports/championship/2025").json()["edition"]["scoringRanks"][0]["teams"][0]
    extra = client.post(url+"&activity=true")
    assert extra.status_code == 200
    assert extra.json()["panel"]["teams"][0]["values"]["firstsOut"] == 1
    assert sum(part.startswith("transactions/") for _, part in calls) == 18
    assert not any(part.startswith("matchups/") for _, part in calls)
    calls.clear()
    assert client.post(url+"&activity=true").json() == extra.json()
    assert not calls
    state.as_of = datetime(2025, 1, 1, tzinfo=UTC)
    assert client.post(url+"&activity=true").status_code == 409
    assert "deals" not in client.post(url).json()["panel"]["teams"][0]["values"]
    user[0] = "second"
    assert client.post(url).json() == response.json()
    assert calls == [("20", ""), ("10", "")]
    state.league.provider_refs[0].external_id = "30"
    assert client.post(url).status_code == 409
    assert client.post(url.replace("state_id=state","state_id=stale")).status_code == 409
