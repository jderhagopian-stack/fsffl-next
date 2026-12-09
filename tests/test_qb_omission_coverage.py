from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from fsffl.forecast.models import ForecastDistribution, ForecastHorizon, ForecastMetric, ForecastObservation
from fsffl.forecast.season_comparison import _qb_omission_source, apply_participation_exceptions, canonical_week_window
from fsffl.state.models import LeagueState, Position, Provenance

NOW = datetime(2026, 12, 9, tzinfo=UTC)
START = canonical_week_window(2026, 14)[0]
END = canonical_week_window(2026, 18)[1]
CORE = (ForecastMetric.PASS_YARDS, ForecastMetric.PASS_TD, ForecastMetric.INTERCEPTIONS,
        ForecastMetric.RUSH_YARDS, ForecastMetric.RUSH_TD)
PID = "test:missing"


def _rows(count, provider="cbs", age=0):
    at = NOW - timedelta(days=age)
    return tuple(ForecastObservation(
        player_id=f"test:{i}", position=Position.QB, metric=m, source=provider,
        horizon=ForecastHorizon.REST_OF_SEASON, period_start=START, period_end=END,
        as_of=NOW, model_version="fixture-provider",
        distribution=ForecastDistribution(mean=10, stddev=0),
        provenance=Provenance(source=provider, retrieved_at=at, effective_at=at),
    ) for i in range(count) for m in CORE)


def _runtime(rows, forecasts=()):
    return SimpleNamespace(successful_source_ids=("cbs", "other", "razzball"),
                           source_observations=tuple(rows), fantasy_point_forecasts=forecasts)


def test_exactly_32_distinct_qbs_in_one_provider_revision_are_enough():
    eligible = _qb_omission_source(_runtime(_rows(32)), start=START, end=END, as_of=NOW)
    assert eligible and eligible[0] == "cbs"
    for rejected in (_rows(31) + _rows(1), _rows(20) + _rows(20, "other"),
                     _rows(32, age=7), _rows(32, "razzball"), _rows(32)[:-1],
                     tuple(row.model_copy(update={"period_end": END + timedelta(days=7)}) for row in _rows(32))):
        assert _qb_omission_source(_runtime(rejected), start=START, end=END, as_of=NOW) is None


def test_qb_omission_zero_does_not_depend_on_fantasy_ir_and_preserves_existing_projection():
    state = LeagueState.model_validate({
        "league": {"league_id": "test", "name": "Fixture", "season": 2026,
                   "rules": {"team_count": 2, "roster_size": 1, "lineup": [], "scoring": []}},
        "as_of": NOW, "completed_through_week": 13,
        "teams": [{"team_id": "one", "league_id": "test", "display_name": "Team One"}],
        "team_states": [{"team_id": "one", "roster": [{"player_id": PID, "slot": "IR"}]}],
        "players": [{"player_id": PID, "full_name": "Fixture QB", "position": "QB", "nfl_team": "NYG"}],
        "player_states": [{"player_id": PID, "as_of": NOW, "nfl_team": "NYG", "status": "active",
                           "provenance": {"source": "fixture", "retrieved_at": NOW, "effective_at": NOW}}],
    })
    for peers, proposed in ((31, False), (32, True)):
        result = SimpleNamespace(current_runtime=_runtime(_rows(peers)), forward_forecasts=(),
                                 completed_through_week=13)
        receipt = apply_participation_exceptions(state, result, as_of=NOW)
        assert bool(receipt) is proposed
        if proposed:
            assert result.forward_forecasts[0].distribution.mean == 0
            assert receipt[PID]["participation_basis"] == "qb_feed_omission"
            assert receipt[PID]["participation_assumption"]
        else:
            assert not result.forward_forecasts
    projection = _rows(1)[0].model_copy(update={"player_id": PID, "metric": ForecastMetric.FANTASY_POINTS})
    result = SimpleNamespace(current_runtime=_runtime(_rows(32), (projection,)),
                             forward_forecasts=(projection,), completed_through_week=13)
    assert not apply_participation_exceptions(state, result, as_of=NOW)
    assert result.forward_forecasts == (projection,)
