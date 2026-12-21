"""Research-only comparison on a provider's published scoring scale."""

import math
from datetime import datetime

from fsffl.forecast.ingestion import HistoricalProjectionSnapshot
from fsffl.forecast.models import ForecastHorizon, ForecastMetric
from fsffl.state.models import Position


def archived_weekly_point(row, *, player_id: str, position: Position, week: int,
                          team_has_game: bool, week_start: datetime, week_end: datetime,
                          published: datetime, decision: datetime, completed: datetime,
                          retrieved: datetime, version: str):
    """Return a future weekly observation or an explicit exclusion.

    The source exporter mixed actuals and projected totals, and used zero for
    retrieval failures. Only use whole post-completion weeks and positive
    pregame values for scheduled players. A bye has no eligible lineup slot.
    No raw NFL statistics or calibrated uncertainty are present in this file.
    """
    if any(t.utcoffset() is None for t in (published, decision, completed, week_start, week_end, retrieved)):
        raise ValueError("timezone-aware receipt and football boundaries required")
    if not published < decision <= completed < week_start < week_end or retrieved < published:
        raise ValueError("source or game crosses the trade boundary")
    if not version.strip() or not row.get("id"):
        raise ValueError("version and provider identity required")
    if row.get("position") != position.value:
        return None, "position and identity disagree"
    bye_value = row.get("bye_week")
    try:
        listed_bye = int(bye_value)
    except (TypeError, ValueError):
        return None, "unknown source bye"
    if not 1 <= listed_bye <= 18:
        return None, "unknown source bye"
    if (listed_bye == week) == team_has_game:
        return None, "schedule and provider bye disagree"
    raw = row.get(f"week_{week}_points")
    try:
        points = float(raw)
    except (ValueError, TypeError):
        return None, "missing weekly cell"
    if not math.isfinite(points):
        return None, "invalid weekly cell"
    if not team_has_game:
        return None, "verified bye" if points == 0 else "nonzero bye projection"
    if points <= 0:
        return None, "unverified nonpositive projection for scheduled game"
    return HistoricalProjectionSnapshot(
        provider="research:espn-derived-ppr-export", external_id=row["id"], player_id=player_id,
        position=position, horizon=ForecastHorizon.WEEK, metric=ForecastMetric.FANTASY_POINTS,
        period_start=week_start, period_end=week_end, mean=points, issued_at=published,
        retrieved_at=retrieved, source_version=version,
    ).to_observation(), None
