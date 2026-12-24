"""Draft order evidence for saved publications at or after the regular-season close."""

from collections import Counter
from math import isfinite
from typing import NamedTuple

from .draft_order_policy import resolve_draft_order_policy
from .postseason import BracketGame, verified_path


class ClosingDraftEvidence(NamedTuple):
    max_pf_slots: dict[str, int]
    elimination_path: tuple[BracketGame, ...]


def _synchronous(provenance, state):
    return (provenance is not None and provenance.effective_at == state.as_of
            and provenance.retrieved_at == state.as_of)


def closing_draft_evidence(state, playoff_rules) -> ClosingDraftEvidence | None:
    """Qualify saved rules and the championship path before resolving either band."""
    league = state.league
    year = league.season + 1
    cutoff = league.rules.fantasy_regular_season_end_week
    # Sleeper Max PF is regular-season-only; later playoff scoring cannot
    # move the settled band. Keep all other evidence checks on the saved State.
    if cutoff is None or (state.completed_through_week or 0) < cutoff:
        return None
    policy = resolve_draft_order_policy(
        state.draft_order_policies, league_id=league.league_id, draft_season=year, as_of=state.as_of
    )
    if not policy or policy.mechanism != "account_custom_draft_order_v1":
        return None
    terms = {p.name: p.value for p in policy.parameters}
    if len(terms) != len(policy.parameters) or terms.get("non_playoff_order") != "max_pf":
        return None
    carries = terms.get("origin_slot_carries_across_rounds")
    if carries is not True and not (carries is None and (league.league_id, year) == ("sleeper:1312071960615731200", 2027)):
        return None
    if state.rule_configuration:
        provider = state.rule_configuration.provider_rules
        if (provider.fantasy_regular_season_end_week != cutoff
                or provider.playoff_team_count != league.rules.playoff_team_count
                or provider.scoring != league.rules.scoring or provider.lineup != league.rules.lineup):
            return None
    games = verified_path(state, playoff_rules)
    if (not games or min(g.week for g in games) != cutoff + 1
            or league.rules.playoff_team_count not in (None, playoff_rules.playoff_team_count)):
        return None
    if not {"sleeper", "sleeper:winners_bracket_and_weekly_scores"} <= {
        p.source for p in state.provenance if _synchronous(p, state)
    }:
        return None
    known = {t.team_id for t in state.teams}
    closing = [g for g in state.matchups if g.week == cutoff]
    if len(known) != league.rules.team_count or Counter(
        t for g in closing for t in (g.team_a_id, g.team_b_id)
    ) != Counter(known) or any(
        p is None or not isfinite(p) for g in closing for p in (g.team_a_points, g.team_b_points)
    ):
        return None
    # A verified playoff exit does not depend on resolving other teams’ Max PF ties.
    elimination = (terms.get("playoff_order") == "elimination"
                   and terms.get("tiebreak") == "record_h2h_points_for"
                   and not terms.keys() - {"non_playoff_order", "playoff_order", "tiebreak",
                                          "origin_slot_carries_across_rounds"})
    return ClosingDraftEvidence(_max_pf_band(state, games, known), games if elimination else ())


def closing_max_pf_slots(state, playoff_rules):
    """Return only the original non-playoff band."""
    evidence = closing_draft_evidence(state, playoff_rules)
    return evidence.max_pf_slots if evidence else {}


def _max_pf_band(state, games, known):
    entrants = {team for g in games for team, feeder in ((g.left, g.left_from), (g.right, g.right_from))
                if feeder is None}
    totals = {}
    for row in state.team_states:
        p = row.max_points_for_provenance
        value = row.max_points_for
        if (row.team_id in totals or value is None or not isfinite(value) or value < 0
                or not _synchronous(p, state) or p.source != "sleeper:roster_settings:ppts"
                or p.source_version != "ppts+ppts_decimal"):
            return {}
        totals[row.team_id] = value
    if totals.keys() != known:
        return {}
    non_playoff = sorted(known - entrants, key=totals.__getitem__)
    if len({totals[t] for t in non_playoff}) != len(non_playoff):
        return {}
    return {team: slot for slot, team in enumerate(non_playoff, 1)}
