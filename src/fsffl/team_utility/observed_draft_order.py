"""Read a closed regular season and verified championship results without running trials."""

from collections import defaultdict
from math import fsum, isfinite

from fsffl.state.closing_draft_order import closing_draft_evidence
from fsffl.state.models import LeaguePlayoffRules, LeagueState

from .simulation import _record_head_to_head_result, _regular_season_draft_order_groups


def observed_draft_slots(state: LeagueState, playoff_rules: LeaguePlayoffRules | None) -> dict[str, int]:
    """Only assign a unique position to an original franchise under qualified saved rules."""
    evidence = closing_draft_evidence(state, playoff_rules)
    if not evidence:
        return {}
    slots = dict(evidence.max_pf_slots)
    path = evidence.elimination_path
    if not path or not any(g.loser for g in path):
        return slots

    ids = [t.team_id for t in state.teams]
    index = {team: i for i, team in enumerate(ids)}
    size = len(ids)
    cutoff = state.league.rules.fantasy_regular_season_end_week
    scores = [{} for _ in ids]
    h2h_points = [[0.0] * size for _ in ids]
    h2h_games = [[0] * size for _ in ids]
    # Use completed regular-season games only. A missing or repeated team-week
    # cannot supply a record, even when the playoff scores themselves are final.
    for game in state.matchups:
        if game.week > cutoff:
            continue
        a, b = index.get(game.team_a_id), index.get(game.team_b_id)
        left, right = game.team_a_points, game.team_b_points
        if (a is None or b is None or a == b or game.week < 1
                or game.week in scores[a] or game.week in scores[b]
                or left is None or right is None or not isfinite(left) or not isfinite(right)):
            return slots
        scores[a][game.week], scores[b][game.week] = left, right
        _record_head_to_head_result(a, b, left, right, h2h_points, h2h_games)
    if any(len(row) != cutoff for row in scores):
        return slots
    wins = [sum(row) for row in h2h_points]
    points_for = [fsum(row.values()) for row in scores]
    exits = defaultdict(list)
    for game in path:
        if game.loser:
            exits[game.week].append(index[game.loser])
    # The field size fixes the first playoff slot even if a Max PF tie remains.
    slot = size - playoff_rules.playoff_team_count + 1
    for week in sorted(exits):
        groups = _regular_season_draft_order_groups(
            exits[week], wins=wins, points_for=points_for, games_by_team=[cutoff] * size,
            h2h_points=h2h_points, h2h_games=h2h_games, uniform_games=True,
        )
        for group in groups:
            if len(group) == 1:
                slots[ids[group[0]]] = slot
            slot += len(group)
    if path[-1].winner:
        slots[path[-1].winner] = size
    return slots
