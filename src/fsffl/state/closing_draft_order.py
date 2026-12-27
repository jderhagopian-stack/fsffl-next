"""Qualify pre-leg Sleeper snapshots without changing their publication identity."""
from collections import Counter
from datetime import timedelta
from math import isfinite
from hashlib import sha256

from .playoff_rules import resolved_playoff_rules_from_league_state
from .postseason import verified_path


# One-way identity of the league, year, account scope and saved rule approved for #699.
CONFIRMED_2027_RULE = "01bfebba3887b27a9b99a59e7528cd6ba6a0eafb4a76c298bf68cb19e0a7fa97"


def carries_across_rounds(state, policy):
    """An explicit answer always wins, including a saved 'no'.

    The accepted 2027 Weekly confirmed linear carry for one connected league.
    Restrict that evidence to its original account rule revision. No renewal,
    newly edited rule, other league or inferred prior draft inherits it.
    """
    if not policy:
        return False
    terms = {p.name: p.value for p in policy.parameters}
    if "origin_slot_carries_across_rounds" in terms:
        return terms["origin_slot_carries_across_rounds"] is True
    config = state.rule_configuration
    return bool(config and config.mode == "saved" and policy.policy_id == "account-draft-order"
                and policy.version == config.revision and policy.league_id == state.league.league_id
                and sha256(f"{policy.league_id}|2027|{config.account_scope}|{config.revision}".encode()).hexdigest()
                == CONFIRMED_2027_RULE
                and state.league.season == 2026 and policy.draft_season == 2027)


def _synchronous(provenance, state):
    stamp = state.rule_configuration.provider_as_of if state.rule_configuration else state.as_of
    return (provenance is not None and provenance.effective_at == stamp
            and provenance.retrieved_at == stamp)


def closing_results(state):
    """Legacy snapshots need a fully scored cutoff and a verified live bracket.

    The NFL clock, timestamp and league-week number alone prove nothing.
    """
    rules = state.league.rules
    cutoff = rules.fantasy_regular_season_end_week
    if not cutoff or (state.completed_through_week or 0) < cutoff:
        return None
    path = verified_path(state, resolved_playoff_rules_from_league_state(state))
    if (not path or min(g.week for g in path) != cutoff + 1
            or not {"sleeper", "sleeper:winners_bracket_and_weekly_scores"} <= {
                p.source for p in state.provenance if _synchronous(p, state)
            }):
        return None
    known = {t.team_id for t in state.teams}
    closing = [g for g in state.matchups if g.week == cutoff]
    if len(known) != rules.team_count or Counter(
        t for g in closing for t in (g.team_a_id, g.team_b_id)
    ) != Counter(known) or any(
        p is None or not isfinite(p) for g in closing for p in (g.team_a_points, g.team_b_points)
    ):
        return None
    return path


def _observation(state):
    path = closing_results(state)
    if not path:
        return None
    for row in state.team_states:
        p = row.max_points_for_provenance
        value = row.max_points_for
        if (value is None or not isfinite(value) or value < 0 or not _synchronous(p, state)
                or p.source != "sleeper:roster_settings:ppts" or p.source_version != "ppts+ppts_decimal"):
            return None
    field = frozenset(team for g in path for team, parent in
                      ((g.left, g.left_from), (g.right, g.right_from)) if parent is None)
    totals = tuple(sorted((row.team_id, row.max_points_for) for row in state.team_states))
    # Count only playoff weeks whose scores and advancing teams actually agree.
    leg = max((g.week for g in path if g.winner), default=state.league.rules.fantasy_regular_season_end_week)
    return leg, (state.league, field, totals)


def legacy_confirmed(state):
    witness = state._closing_witness
    return witness is not None and witness[1] is not None and witness == (state.as_of, _observation(state))


def corroborate_saved_close(state, history):
    """Only on activation of a pre-upgrade edition, never during page reads.

    Check adjacent archived publications newest first. Stop at any correction
    or gap. At most four earlier snapshots, streamed through the pooled store.
    """
    if (history is None or state.final_regular_totals_week or not state.winners_bracket
            or state._closing_witness or not state.draft_order_policies):
        return state
    from .account_rules import provider_rule_state

    base = provider_rule_state(state)
    current = _observation(base)
    if not current or current[0] <= base.league.rules.fantasy_regular_season_end_week:
        return state
    for old in history.iter_recent_at_or_before(
        base.league.league_id, base.as_of - timedelta(microseconds=1), limit=4
    ):
        prior = _observation(old)
        if (not prior or prior[1] != current[1] or prior[0] > current[0]
                or old.as_of >= base.as_of or old.final_regular_totals_week):
            break
        if prior[0] < current[0]:
            restored = state.model_copy()
            restored._closing_witness = (state.as_of, _observation(state))
            return restored
    return state


def closed_records(state):
    """Reconstruct standings only from one scored game per team per regular week."""
    cutoff = state.league.rules.fantasy_regular_season_end_week
    scores = {t.team_id: {} for t in state.teams}
    for g in state.matchups:
        if g.week > cutoff:
            continue
        a, b, x, y = g.team_a_id, g.team_b_id, g.team_a_points, g.team_b_points
        if (a == b or g.week < 1 or a not in scores or b not in scores
                or g.week in scores[a] or g.week in scores[b] or x is None or y is None
                or not isfinite(x) or not isfinite(y)):
            return {}
        scores[a][g.week], scores[b][g.week] = (x > y, x < y, x == y), (x < y, x > y, x == y)
    if any(len(row) != cutoff for row in scores.values()):
        return {}
    return {t: tuple(map(sum, zip(*row.values()))) for t, row in scores.items()}


def closing_max_pf_slots(state, playoff_rules):
    """Compatibility reader for the original report API."""
    from .settled_draft_order import settled_origin_order
    if not playoff_rules:
        return {}
    return {t: row.slot for t, row in settled_origin_order(state, state.league.season + 1).items()
            if row.slot and not row.provisional and row.model == "settled_non_playoff_max_pf_v1"}
