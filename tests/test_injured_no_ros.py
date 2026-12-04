"""Injury plus a missing provider row is an explicit season forecast assumption."""
from datetime import timedelta
from types import SimpleNamespace

import pytest

from fsffl.forecast.participation import INJURED_NO_ROS_APPROVED_AT
from fsffl.forecast.season_comparison import apply_participation_exceptions
from tests.test_practice_squad_participation import PID, row, state

NOW = INJURED_NO_ROS_APPROVED_AT


@pytest.mark.parametrize("status,healthy,observations,eligible", [
    ("injured", True, (row(),), True),
    ("pup", True, (row(),), True),
    ("active", True, (row(),), False),
    ("injured", False, (row(),), False),
    ("injured", True, (), False),
    ("injured", True, (row(), row(PID)), False),
])
def test_current_forecast_uses_injury_only_for_an_omitted_player(status, healthy, observations, eligible):
    snapshot = state(status=status)
    runtime = SimpleNamespace(source_observations=observations, fantasy_point_forecasts=(),
                              successful_source_ids=("provider",) if healthy else ())
    result = SimpleNamespace(current_runtime=runtime, completed_through_week=5, forward_forecasts=())
    assert not apply_participation_exceptions(snapshot, result, as_of=NOW-timedelta(seconds=1))
    explanations = apply_participation_exceptions(snapshot, result, as_of=NOW)
    assert (PID in explanations) == eligible
    if eligible:
        assert explanations[PID]["participation_basis"] == "injured_no_projection"
        assert explanations[PID]["participation_assumption"]
        assert result.forward_forecasts[0].distribution.mean == 0
    else:
        assert not result.forward_forecasts


def test_later_injury_evidence_cannot_change_earlier_forecast():
    snapshot = state(status="injured")
    status = snapshot.player_states[0]
    later = status.provenance.model_copy(update={"retrieved_at": NOW+timedelta(seconds=1)})
    snapshot = snapshot.model_copy(update={"player_states": (status.model_copy(update={"provenance": later}),)})
    runtime = SimpleNamespace(source_observations=(row(),), fantasy_point_forecasts=(), successful_source_ids=("provider",))
    result = SimpleNamespace(current_runtime=runtime, completed_through_week=5, forward_forecasts=())
    assert not apply_participation_exceptions(snapshot, result, as_of=NOW)


@pytest.mark.parametrize("injury", ["Out", "Out Indefinitely", "Injured"])
def test_active_nfl_roster_status_preserves_injury(injury):
    from fsffl.providers.sleeper import _normalize_sleeper_player_status
    from fsffl.state.models import PlayerStatus

    assert _normalize_sleeper_player_status({"status": "Active", "injury_status": injury}) == PlayerStatus.INJURED
