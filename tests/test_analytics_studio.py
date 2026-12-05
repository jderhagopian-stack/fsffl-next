from types import SimpleNamespace as NS

from fastapi.testclient import TestClient

from fsffl.product.analytics_studio import _lineup, _outlook, published_lineups, studio_dataset
from fsffl.product.runtime import PrivateBetaRuntimeStore
from fsffl.product.webapp import create_app, require_beta_user
from fsffl.product.weekly_report import build_weekly_report
from fsffl.state.models import Position
from tests.test_weekly_report import _three_completed_weeks


def regular_season():
    state = _three_completed_weeks()
    rules = state.league.rules.model_copy(update={"fantasy_regular_season_end_week": 14})
    return state.model_copy(update={"league": state.league.model_copy(update={"rules": rules})})


def test_studio_fences_account_state_and_matches_weekly_ties():
    state = regular_season()
    store = PrivateBetaRuntimeStore()
    store.set_league_state("first", state)
    app = create_app(runtime_store=store)
    account = ["first"]
    app.dependency_overrides[require_beta_user] = lambda: account[0]
    client = TestClient(app)
    params = {"state_id": state.state_id}
    url = "/api/analytics/studio"
    response = client.get(url, params=params)
    assert response.status_code == 200
    payload = response.json()
    assert payload["weeks"] == [1, 2, 3]
    weekly = {t["id"]: t for t in build_weekly_report(state, None)["teams"]}
    for team in payload["teams"]:
        original = weekly[team["id"]]
        assert team["lineup"] is None
        assert sum(w["credit"] for w in team["weeks"]) / 3 == original["all_play"]
    assert payload["picks"][0]["origin"] != payload["picks"][0]["owner"]
    assert client.get(url, params={"state_id": "other"}).status_code == 409
    account[0] = "second"
    assert client.get(url, params=params).status_code == 409


def test_missing_weeks_and_mismatched_publications_withhold_only_affected_data():
    state = regular_season()
    state = state.model_copy(update={"matchups": state.matchups[1:]})
    old = NS(context=NS(league_state_id="previous"))
    runtime = NS(league_state=state, publication_generation_id="new", simulation_analytics=NS(team_views=[old]))
    data = studio_dataset(runtime, state.state_id)
    assert data["missingWeeks"] == [1]
    assert data["weeks"] == [2, 3]
    assert all(team["lineup"] is None for team in data["teams"])


def test_age_family_preserves_complete_denominators_and_partial_projection():
    def player(age, points, starter):
        return NS(age_years=age, season_fantasy_points_projection=points, projected_starter=starter,
                  position=Position.QB, player_id=str(age), full_name=str(age))

    players = [player(20, 100, True), player(30, 200, True), player(40, None, False)]
    view = NS(players=players, known_age_count=3, roster_average_age=30, starter_average_age=25,
              known_starter_age_count=2)
    result = _lineup(view)
    assert result["pointsAge"] == (20 * 100 + 30 * 200) / 300
    assert result["starterAge"] == 25
    players[0].season_fantasy_points_projection = None
    assert _lineup(view)["pointsAge"] is None
    players[2].age_years = None
    view.known_age_count = 2
    assert _lineup(view)["rosterAge"] is None
    assert _lineup(view)["starterAge"] == 25
    players[0].season_fantasy_points_projection = 100
    assert _lineup(view)["pointsAge"] == result["pointsAge"]


def test_published_reader_admits_only_the_requested_vintage_and_in_scope_rows():
    metadata = {"league_state_id": "state", "league_id": "league"}
    team = dict(team_id="team", context=metadata, players=[], known_age_count=0, known_starter_age_count=0)
    slot = dict(team_id="team", slot="QB", league_rank=1, strength_index=100, configured_count=1,
                starter_count=1, status="ready", team_count=2)
    surface = dict(league_state_id="state", publication_generation_id="pub",
                   team_views=[team, None, {**team, "team_id": "other", "context": {**metadata, "league_id": "other"}}],
                   current_position_depth={**metadata, "strengths": [slot, {}]})
    views, slots = published_lineups(surface, "state", "pub", "league")
    assert list(views) == ["team"] and len(slots) == 1
    assert slots[0]["strength_index"] == 100
    assert published_lineups(surface, "state", "obsolete", "league") == ({}, [])
    assert published_lineups(surface, "stale", "pub", "league") == ({}, [])
    assert published_lineups(surface, "state", "pub", "different") == ({}, [])
    assert published_lineups({}, "state", "pub", "league") == ({}, [])


def test_studio_outlook_requires_matching_team_publication_and_available_event():
    row = dict(team_id="team", context=dict(league_state_id="state", league_id="league"),
               players=[], known_age_count=0, known_starter_age_count=0)
    outcome = dict(team_id="team", expected_wins=7.25, wins_stddev=1, first_place_probability=.1,
                   playoff_probability=.75, championship_probability=.2, bye_probability=.3,
                   bye_unavailability_reason="Unverified bracket", simulation_count=1000,
                   simulation_model_version="accepted")
    row["utility"] = {"competitive_outcome": outcome}
    surface = dict(league_state_id="state", publication_generation_id="gen", team_views=[row])
    def projected():
        views, _ = published_lineups(surface, "state", "gen", "league")
        return _outlook(views["team"], "team")
    assert projected() == {"expectedWins": 7.25, "playoffOdds": 75, "titleOdds": 20, "winsSpread": 1, "firstPlaceOdds": 10}
    row["outlook"] = outcome.copy()
    outcome["team_id"] = "neighbor"
    assert projected() == {}
    outcome.update(team_id="team", championship_probability=7)
    assert projected() == {}
