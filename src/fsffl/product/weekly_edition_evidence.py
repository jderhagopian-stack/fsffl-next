"""Small, bounded evidence helpers for The Weekly. No new forecast or simulation."""
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from itertools import product
from math import isfinite
import logging


from fsffl.persistence.contracts import ArtifactKey, ReusableArtifactRecord, canonical_fingerprint

_LOG = logging.getLogger(__name__)
_RANK_BASIS = "weekly-power-45-25-20-10-v1"


def _valid_ranks(ranks, ids):
    return (isinstance(ranks, dict) and set(ranks) == ids
            and all(type(v) is int for v in ranks.values())
            and set(ranks.values()) == set(range(1, len(ids) + 1)))


_POWER_COMPONENTS = ("projection", "season_form", "recent_form", "record")


def _valid_components(parts):
    return (isinstance(parts, dict) and set(parts) == set(_POWER_COMPONENTS)
            and all(type(v) in (int, float) and isfinite(v) for v in parts.values()))


def _rank_explanation(team, teams, prior_ranks, prior_parts, prior_means=None):
    """Describe movement only against a verified comparison team and score gap."""
    ident = team["id"]
    current = team.get("power_components")
    previous = prior_parts.get(ident)
    if not _valid_components(current) or not _valid_components(previous):
        return None

    delta = prior_ranks[ident] - team["rank"]
    for rival in sorted(teams, key=lambda r: (abs(team["rank"] - r["rank"]), r["rank"])):
        if rival["id"] == ident:
            continue
        rival_current = rival.get("power_components")
        rival_previous = prior_parts.get(rival["id"])
        if not _valid_components(rival_current) or not _valid_components(rival_previous):
            continue
        before = sum(previous.values()) - sum(rival_previous.values())
        after = sum(current.values()) - sum(rival_current.values())
        old_ahead = prior_ranks[ident] < prior_ranks[rival["id"]]
        now_ahead = team["rank"] < rival["rank"]
        # Strict, visible margins only. Don't tell a score-gap story about a tiebreak.
        if abs(before) < .05 or abs(after) < .05 or (before > 0) != old_ahead or (after > 0) != now_ahead:
            continue
        payload = {"rival": rival["id"], "before": round(before, 1), "after": round(after, 1)}
        if not delta:
            # For a hold, tell the story against the adjacent team, not an unrelated distant one.
            if abs(team["rank"] - rival["rank"]) == 1 and old_ahead == now_ahead:
                return payload
            continue
        if old_ahead == now_ahead or now_ahead != (delta > 0):
            continue
        swing = {k: (current[k] - rival_current[k]) - (previous[k] - rival_previous[k])
                 for k in _POWER_COMPONENTS}
        key = max(swing, key=lambda k: swing[k] * delta)
        if swing[key] * delta > .05:
            payload.update(component=key, swing=round(abs(swing[key]), 1))
            if key == "projection" and isinstance(prior_means, dict):
                a, b = prior_means.get(ident), prior_means.get(rival["id"])
                if all(type(v) in (int, float) and isfinite(v) for v in (a, b)):
                    payload["prior_projection_gap"] = a - b
        return payload
    return None


def add_weekly_rank_movement(issue, state, persistence, user_id):
    """Retain the first complete ranking printed for each account/league/season/week.

    One read of the prior issue, plus an idempotent first-writer operation on
    the small current rank record. Never store forecasts or refresh from here.
    """
    week = issue.get("preview_week")
    if persistence is None or not week or issue.get("missing_weeks"):
        return
    ranks = {row["id"]: row["rank"] for row in issue["teams"]}
    ids = set(ranks)
    if (not 2 <= len(ids) <= 32 or not _valid_ranks(ranks, ids)
            or not issue.get("ranking_scoring_basis") or not issue.get("matchups")):
        return
    configuration = state.rule_configuration
    if configuration and configuration.mode == "what_if":
        return
    # Equality of governed league rules (not their fetch timestamp) is required.
    scope = canonical_fingerprint(user_id, state.league.league_id, state.league.season,
                                  state.league.rules.model_dump(mode="json"),
                                  issue.get("ranking_scoring_basis"))
    key = ArtifactKey("weekly_rank_snapshot", "account_league_season", scope,
                      f"week:{week}", _RANK_BASIS)
    try:
        previous = persistence.get_reusable_artifact(replace(key, input_fingerprint=f"week:{week-1}"))
        if previous and previous.payload.get("week") == week - 1:
            older = previous.payload.get("ranks")
            if _valid_ranks(older, ids):
                issue["rank_comparison_week"] = week - 1
                old_parts = previous.payload.get("power_components")
                for row in issue["teams"]:
                    row["rank_delta"] = older[row["id"]] - row["rank"]
                    if isinstance(old_parts, dict):
                        explanation = _rank_explanation(row, issue["teams"], older, old_parts, previous.payload.get("preview_means"))
                        if explanation:
                            row["rank_explanation"] = explanation
        if persistence.get_reusable_artifact(key) is None:
            parts = {row["id"]: row.get("power_components") for row in issue["teams"]}
            payload = {"week": week, "state_id": state.state_id, "ranks": ranks}
            if all(_valid_components(item) for item in parts.values()):
                payload["power_components"] = parts
                payload["preview_means"] = {
                    row["id"]: mean for row in issue["teams"]
                    if type(mean := row.get("preview_mean")) in (int, float) and isfinite(mean)
                }
            persistence.put_immutable_artifact(ReusableArtifactRecord(key, payload, datetime.now(UTC)))
    except Exception:  # An optional display/archive failure cannot hide the edition.
        _LOG.warning("Weekly rank archive unavailable", exc_info=True)


def final_week_evidence(teams, games, completed, spots, rules):
    """Find a scorecard that witnesses a near-lock missing under supported seeding.

    Enumerates at most 256 win/loss slates. Scores are hypothetical and all six
    (or other league-sized) scores are rechecked. No probability is derived.
    """
    if (not rules or rules.qualification_unavailability_reason()
            or not 0 < (spots or 0) < len(teams) or not 2 <= len(games) <= 8):
        return None
    rows = {team["id"]: team for team in teams}
    if len(rows) != 2 * len(games) or {id_ for g in games for id_ in (g["a"], g["b"])} != rows.keys():
        return None
    if any(not t.get("record") or len(t["history"]) != completed for t in teams):
        return None

    # Tie-adjusted win credit and decimal-exact score comparisons at the cut.
    win = {i: t["record"][0] * 2 + t["record"][2] for i, t in rows.items()}
    pf = {i: sum((Decimal(str(h["points"])) for h in t["history"]), Decimal(0)) for i, t in rows.items()}
    opponents = {i: j for g in games for i, j in ((g["a"], g["b"]), (g["b"], g["a"]))}
    choices = []
    for subject in sorted(teams, key=lambda t: (-(t["playoff_odds"] or 0), t["id"])):
        if (subject["playoff_odds"] or 0) < .99:
            continue
        target = subject["id"]
        # A round score near the lower end of a normal week, not a forecast.
        baseline = max(40, round((subject["points_per_game"] or 125) * .8 / 10) * 10)
        opp = opponents[target]
        for slate in product((0, 1), repeat=len(games)):
            winners = {g[("a", "b")[side]] for g, side in zip(games, slate)}
            if target in winners:
                continue
            score = {i: (baseline + 20 if i in winners else baseline - 5) for i in rows}
            score[target] = baseline
            after_win = {i: win[i] + 2 * (i in winners) for i in rows}
            key = lambda i: (after_win[i], pf[i] + score[i])
            standings_key = (after_win[target], pf[target] + score[target])
            winners_needed = [
                (max(0, int((pf[target] + baseline - pf[i]) // 1) + 1 - score[i]), i)
                for i in winners if after_win[i] == after_win[target] and key(i) <= standings_key
            ]
            # Preserve each game's winner, including ties at integer thresholds.
            ahead = [i for i in rows if i != target and key(i) > standings_key]
            for extra, i in sorted(winners_needed):
                if len(ahead) >= spots:
                    break
                score[i] += extra
                if key(i) > standings_key:
                    ahead.append(i)
            if len(ahead) < spots or any(score[i] <= score[opponents[i]] for i in winners):
                continue
            decisive = [i for i in ahead if win[i] <= after_win[target]]
            if not decisive or not any(score[i]>=baseline+65 for i in decisive):
                continue  # a normal path is not a Longest Shot
            keys = {tuple(sorted((i, opponents[i]))) for i in [opp, *decisive]}
            example = []
            for pair in sorted(keys, key=lambda p: (target not in p, p)):
                a, b = sorted(pair, key=lambda i: -score[i])
                example.append({"winner": a, "loser": b, "winner_points": score[a], "loser_points": score[b]})
            choices.append(((-pf[target], max(score.values()), len(example), sum(score.values()), target), {
                "team": target, "games": example, "ahead_count": len(ahead),
                "conditional_rules": rules.bracket_authority == "settings_derived_standard",
            }))
    return min(choices, key=lambda row: row[0])[1] if choices else None


def final_week_routes(teams, games, spots, rules):
    """Prefer a short, sufficient no-tiebreak route to an exhaustive scenario list.

    A route works regardless of other game results (including ties), and
    does not rely on a points-for outcome.
    """
    if (not rules or rules.qualification_unavailability_reason()
            or not 0 < (spots or 0) < len(teams) or not 2 <= len(games) <= 8):
        return {}
    rows = {team["id"]: team for team in teams}
    if (len(rows) != 2 * len(games) or {i for g in games for i in (g["a"], g["b"])} != rows.keys()
            or any(not t.get("record") for t in teams)):
        return {}
    base = {i: t["record"][0]*2+t["record"][2] for i, t in rows.items()}
    slates = [tuple(g[("a","b")[bit]] for g, bit in zip(games, bits))
              for bits in product((0, 1), repeat=len(games))]
    routes = {}
    for team in teams:
        i = team["id"]
        if not .05 <= (team["playoff_odds"] or 0) <= .85:
            continue
        after = base[i]+2

        def safe(required):
            total = 0
            for g in games:
                a, b = g["a"], g["b"]
                def ahead(x, y):
                    return int(a != i and base[a]+x >= after) + int(b != i and base[b]+y >= after)
                total += ahead(2,0) if a in required else ahead(0,2) if b in required else max(
                    ahead(2,0), ahead(0,2), ahead(1,1))
            return total < spots

        candidates = []
        for winners in slates:
            if i not in winners or not safe(winners):
                continue
            required = set(winners)
            for winner in winners:
                if winner != i and safe(required-{winner}):
                    required.remove(winner)
            candidates.append(tuple(t for t in winners if t in required and t!=i))
        if candidates:
            required = min(candidates, key=lambda c: (len(c), c))
            routes[i] = [{"winner": t, "loser": next(
                g["b"] if g["a"] == t else g["a"] for g in games if t in (g["a"], g["b"]))}
                for t in required]
    return routes
