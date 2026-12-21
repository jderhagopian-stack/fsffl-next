from datetime import UTC, datetime, timedelta

import pytest

from fsffl.state.models import Position
from scripts.research.historical_weekly_points import archived_weekly_point


def sample(row=None, **changes):
    date = datetime(2025, 10, 1, tzinfo=UTC)
    args = dict(player_id="qb1", position=Position.QB, week=7, team_has_game=True,
                week_start=date+timedelta(days=5), week_end=date+timedelta(days=10),
                published=date, decision=date+timedelta(days=2), completed=date+timedelta(days=3),
                retrieved=date+timedelta(days=100), version="example")
    base = {"position":"QB", "id":"p1", "bye_week":"8", "week_7_points":"12.5", "fantasy_points":"9999",
            "week_6_points":"8888"}
    return archived_weekly_point(base | (row or {}), **(args | changes))


def test_source_scale_and_future_cell_only():
    row, reason = sample()
    assert reason is None and row.distribution.mean == 12.5
    assert row == sample({"week_6_points":"-1000", "fantasy_points":"10"})[0]
    assert row.source == "research:espn-derived-ppr-export"


@pytest.mark.parametrize("row,game,reason", [
    ({"week_7_points":"0"}, True, "unverified nonpositive projection for scheduled game"),
    ({"week_7_points":"0","bye_week":"7"}, False, "verified bye"),
    ({"bye_week":"7"}, False, "nonzero bye projection"),
    ({}, False, "schedule and provider bye disagree"),
    ({"position":"TE"}, True, "position and identity disagree"),
    ({"bye_week":"0"}, True, "unknown source bye"),
    ({"week_7_points":""}, True, "missing weekly cell"),
    ({"week_7_points":"nan"}, True, "invalid weekly cell"),
])
def test_missing_byes_and_schedule(row,game,reason):
    assert sample(row,team_has_game=game) == (None,reason)


@pytest.mark.parametrize("field", ["published","completed"])
def test_late_source_and_started_week_rejected(field):
    with pytest.raises(ValueError):
        sample(**{field:datetime(2025,10,6,tzinfo=UTC)})
