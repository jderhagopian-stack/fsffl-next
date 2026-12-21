"""Offline descriptive study of completed moves and factual matchup scores.

The caller supplies a reconciled private ledger and a mapping from provider
rosters to historical franchises. This module neither fits nor promotes models.
"""
from collections import Counter, defaultdict
from math import isfinite
from statistics import mean


def season_panel(*, season, franchises, games, events, through_week):
    """Include idle franchises. Reject partial weeks and duplicate games/receipts."""
    scores = defaultdict(dict)
    opponents = {}
    for week, home, away, home_points, away_points in games:
        if not 1 <= week <= through_week:
            continue
        for team, opponent, points in ((home, away, home_points), (away, home, away_points)):
            if team == opponent or team in scores[week] or points is None or not isfinite(points):
                raise ValueError("invalid or duplicate factual team-week")
            scores[week][team] = points
            opponents[week, team] = opponent
    weeks = range(1, through_week + 1)
    if through_week < 1 or any(set(scores[w]) != set(franchises) for w in weeks):
        raise ValueError("incomplete observed season panel")

    seen = set()
    activity = Counter()
    for event, teams in events:
        if event in seen or len(teams) < 2 or len(set(teams)) != len(teams) or set(teams) - set(franchises):
            raise ValueError("invalid trade participation")
        seen.add(event)
        activity.update(teams)

    def result(a, b):
        return float(a > b) + 0.5 * (a == b)

    rows = []
    for team in franchises:
        points = [scores[w][team] for w in weeks]
        win_pct = mean(result(scores[w][team], scores[w][opponents[w, team]]) for w in weeks)
        all_play = mean(result(scores[w][team], p) for w in weeks for other, p in scores[w].items() if other != team)
        rows.append(dict(season=season, franchise=franchises[team], weeks=through_week,
                         trades=activity[team], points=sum(points), ppg=mean(points),
                         win_pct=win_pct, all_play=all_play, schedule_difference=win_pct-all_play))
    return rows


def within_group_slope(rows, metric, group):
    """Least-squares within-group association per trade. Undefined with no variation."""
    groups = defaultdict(list)
    for row in rows:
        groups[row[group]].append(row)
    xy = xx = 0.
    for items in groups.values():
        x = mean(row["trades"] for row in items)
        y = mean(row[metric] for row in items)
        for row in items:
            dx = row["trades"] - x
            xy += dx * (row[metric] - y)
            xx += dx * dx
    return xy / xx if xx else None


def trace_pick_returns(ledger):
    """Follow traded rights by original roster, year and round in the declared family.

    A later sale describes a package. Never assign the whole package to each
    component. A discontinuous holder chain cannot support a compounded return.
    """
    from datetime import datetime

    transfers = defaultdict(list)
    for trade in ledger:
        legs = trade["legs"]
        keys = {k for leg in legs for k in leg["gets"] if ":pick:" in k}
        for key in keys:
            buyer, = [leg for leg in legs if key in leg["gets"]]
            seller, = [leg for leg in legs if key in leg["sends"]]
            transfers[key].append((datetime.fromisoformat(buyer["completed"]), trade["transaction"],
                                   seller, buyer))
    paths = {}
    for key, moves in transfers.items():
        moves.sort(key=lambda x: (x[0], x[1]))
        path = []
        for i, (clock, event, seller, buyer) in enumerate(moves):
            step = dict(transaction=event, completed=clock.isoformat(), seller=seller["team"],
                        buyer=buyer["team"], seller_received=seller["gets"],
                        seller_disposed=seller["sends"], attribution="package")
            if i:
                prior_clock, _, _, prior_buyer = moves[i-1]
                step["continues_prior_holder"] = prior_buyer["team"] == seller["team"] and prior_clock < clock
            path.append(step)
        paths[key] = path
    return paths
