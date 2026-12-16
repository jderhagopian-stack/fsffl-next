"""Draft order evidence for saved publications at or after the regular-season close."""

from collections import Counter
from math import isfinite

from .draft_order_policy import resolve_draft_order_policy
from .postseason import verified_path


def closing_max_pf_slots(state, playoff_rules):
    """Return exact non-playoff slots; never project, break a tie or guess a holder."""
    league = state.league
    year = league.season + 1
    cutoff = league.rules.fantasy_regular_season_end_week
    # Sleeper Max PF is regular-season-only; later playoff scoring cannot
    # move the settled band. Keep all other evidence checks on the saved State.
    if cutoff is None or (state.completed_through_week or 0) < cutoff:
        return {}
    policy = resolve_draft_order_policy(
        state.draft_order_policies, league_id=league.league_id, draft_season=year, as_of=state.as_of
    )
    if not policy or policy.mechanism != "account_custom_draft_order_v1":
        return {}
    terms = {p.name: p.value for p in policy.parameters}
    if len(terms) != len(policy.parameters) or terms.get("non_playoff_order") != "max_pf":
        return {}
    carries = terms.get("origin_slot_carries_across_rounds")
    if carries is not True and not (carries is None and (league.league_id, year) == ("sleeper:1312071960615731200", 2027)):
        return {}
    if state.rule_configuration:
        provider = state.rule_configuration.provider_rules
        if (provider.fantasy_regular_season_end_week != cutoff
                or provider.playoff_team_count != league.rules.playoff_team_count
                or provider.scoring != league.rules.scoring or provider.lineup != league.rules.lineup):
            return {}
    games = verified_path(state, playoff_rules)
    if not games or min(g.week for g in games) != cutoff + 1:
        return {}
    def synchronous(p):
        return p is not None and p.effective_at == state.as_of and p.retrieved_at == state.as_of

    if not {"sleeper", "sleeper:winners_bracket_and_weekly_scores"} <= {
        p.source for p in state.provenance if synchronous(p)
    }:
        return {}
    known = {t.team_id for t in state.teams}
    closing = [g for g in state.matchups if g.week == cutoff]
    if len(known) != league.rules.team_count or Counter(
        t for g in closing for t in (g.team_a_id, g.team_b_id)
    ) != Counter(known) or any(
        p is None or not isfinite(p) for g in closing for p in (g.team_a_points, g.team_b_points)
    ):
        return {}
    entrants = {team for g in games for team, feeder in ((g.left, g.left_from), (g.right, g.right_from))
                if feeder is None}
    totals = {}
    for row in state.team_states:
        p = row.max_points_for_provenance
        value = row.max_points_for
        if (row.team_id in totals or value is None or not isfinite(value) or value < 0
                or not synchronous(p) or p.source != "sleeper:roster_settings:ppts"
                or p.source_version != "ppts+ppts_decimal"):
            return {}
        totals[row.team_id] = value
    if totals.keys() != known:
        return {}
    non_playoff = sorted(known - entrants, key=totals.__getitem__)
    if len({totals[t] for t in non_playoff}) != len(non_playoff):
        return {}
    return {team: slot for slot, team in enumerate(non_playoff, 1)}
