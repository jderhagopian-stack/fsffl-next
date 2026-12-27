"""Resolve observed draft slots for the active league and draft-year policy."""

from dataclasses import dataclass, replace
from fractions import Fraction
from .draft_tiebreak import _record_head_to_head_result, _regular_season_draft_order_groups
from itertools import groupby
from math import isfinite

from .closing_draft_order import (
    carries_across_rounds, closed_records, closing_results, corroborate_saved_close, legacy_confirmed, _observation,
)
from .postseason import verified_championship_tree
from .draft_order_policy import (
    STANDARD_DRAFT_ORDER_MECHANISM_V1,
    STANDARD_PLAYOFF_ORDER,
    STANDARD_REGULAR_SEASON_TIEBREAK,
    resolve_draft_order_policy,
)


@dataclass(frozen=True)
class OriginOrder:
    slot: int | None
    reason: str

    provisional: bool = False
    allow_projection: bool = False
    model: str = "settled_non_playoff_max_pf_v1"


def confirm_regular_totals(current, previous):
    """Confirm only on a distinct scored publication with matching official totals."""
    from .account_rules import provider_rule_state

    if previous is None or not current.regular_totals_observed_leg or not current.final_regular_totals_week:
        return current
    if current is previous:
        return current
    old = provider_rule_state(previous)
    new = provider_rule_state(current)
    if old.final_regular_totals_week is None and old.league == new.league and old.as_of < new.as_of:
        # Bridge the last pre-upgrade publication to a new provider acquisition.
        # Never count another retrieval of the same scored week as confirmation.
        prior = _observation(old)
        now = _observation(new)
        if (prior and now and prior[1] == now[1] and
                (prior[0] < now[0] <= new.regular_totals_observed_leg
                 or (prior[0] == now[0] and legacy_confirmed(previous)))):
            return current.model_copy(update={"regular_totals_confirmed": True})
        return current
    if (
        old.league != new.league
        or not old.regular_totals_observed_leg
        or old.final_regular_totals_week != new.final_regular_totals_week
        or old.as_of > new.as_of
        or old.regular_totals_observed_leg > new.regular_totals_observed_leg
    ):
        return current

    def totals(state):
        return {r.team_id: (r.max_points_for, r.final_regular_record) for r in state.team_states}

    later_report = old.regular_totals_observed_leg < new.regular_totals_observed_leg and old.as_of < new.as_of
    if old.regular_totals_observed_leg < new.final_regular_totals_week or totals(old) != totals(new):
        return current.model_copy(update={"regular_totals_confirmed": False})
    if later_report or old.regular_totals_confirmed:
        return current.model_copy(update={"regular_totals_confirmed": True})
    return current


def _playoff_field(state, cutoff, count):
    # Read only entrants to the official championship tree. Later round scores
    # are unnecessary, and a team advancing from a feeder is not a new entrant.
    games = state.winners_bracket
    if not count or count < 2 or len(games) != count - 1 or not games:
        return None
    known = {team.team_id for team in state.teams}
    weeks = {}
    parents = set()
    entrants = set()
    for game in sorted(games, key=lambda g: g.week):
        if game.game in weeks or game.week <= cutoff:
            return None
        for team, parent in ((game.left, game.left_from), (game.right, game.right_from)):
            if parent is None:
                if team not in known or team in entrants or game.week > cutoff + 2:
                    return None
                entrants.add(team)
            elif parent in parents or weeks.get(parent) != game.week - 1:
                return None
            else:
                parents.add(parent)
        weeks[game.game] = game.week
    if min(weeks.values()) != cutoff + 1 or len(weeks.keys() - parents) != 1 or len(entrants) != count:
        return None
    rounds = (count - 1).bit_length()
    if (
        max(weeks.values()) != cutoff + rounds
        or sum(
            int(side is None)
            for game in games
            if game.week == cutoff + 2
            for side in (game.left_from, game.right_from)
        )
        != 2**rounds - count
    ):
        return None
    return entrants


def _tie_groups(state, ids, policy, cutoff, records):
    """Never use a partial schedule to break a tie. Earlier slots come first."""
    if len(ids) == 1 or policy == "unresolved":
        return [ids]
    if policy != "points_for":
        if not all(records.get(t) and sum(records[t]) for t in ids):
            return [ids]

        def percentage(t):
            w, l, ties = records[t]
            return Fraction(2 * w + ties, 2 * (w + l + ties))

        ordered = [list(g) for _, g in groupby(sorted(ids, key=percentage), key=percentage)]
        if policy == "record" or len(ordered) > 1:
            return [
                group
                for teams in ordered
                for group in (_tie_groups(state, teams, policy, cutoff, records) if policy != "record" else [teams])
            ]
    count = len(ids)
    index = {t: i for i, t in enumerate(ids)}
    points = [0] * count
    seen = [set() for _ in ids]
    results = [[0.0] * count for _ in ids]
    games = [[0] * count for _ in ids]
    for game in state.matchups:
        if game.week > cutoff:
            continue
        a, b = index.get(game.team_a_id), index.get(game.team_b_id)
        scores = game.team_a_points, game.team_b_points
        for i, score in zip((a, b), scores):
            if i is None:
                continue
            if game.week in seen[i] or score is None or not isfinite(score):
                return [ids]
            seen[i].add(game.week)
            points[i] += round(score * 100)
        if policy != "points_for" and a is not None and b is not None:
            _record_head_to_head_result(a, b, *scores, results, games)
    if any(len(weeks) != cutoff for weeks in seen):
        return [ids]
    groups = _regular_season_draft_order_groups(
        list(range(count)),
        wins=[0] * count,
        points_for=points,
        games_by_team=[cutoff] * count,
        h2h_points=results,
        h2h_games=games,
    )
    return [[ids[i] for i in group] for group in groups]


def playoff_finish_order(state, field, cutoff, terms):
    def pending(reason):
        return dict.fromkeys(field, OriginOrder(None, reason))

    if terms.get("playoff_order") != "elimination":
        return pending("The saved playoff order needs separate placement evidence or rules.")
    games = state.winners_bracket
    weeks = tuple(range(cutoff + 1, max(g.week for g in games) + 1))
    field_size = len(field)
    expected_rounds = (field_size - 1).bit_length()
    if len(weeks) != expected_rounds:
        return pending("The playoff format needs verification.")
    path = verified_championship_tree(state, weeks, field_size, 2**expected_rounds - field_size)
    if not path:
        return pending("Waiting for a completed championship bracket and matching scores.")
    model = "settled_playoff_elimination_v1"

    def settled(slot, reason):
        return OriginOrder(slot, reason, model=model)

    legacy = state.final_regular_totals_week is None
    records = closed_records(state) if legacy else {r.team_id: r.final_regular_record for r in state.team_states}
    result = {}
    first = state.league.rules.team_count - field_size + 1
    for week, group in groupby(path[:-1], key=lambda g: g.week):
        games_in_round = list(group)
        if any(not g.loser for g in games_in_round):
            break
        teams = [g.loser for g in games_in_round]
        if len(teams) == 1:
            result[teams[0]] = settled(first, f"Eliminated in Week {week}.")
        elif (
            (legacy or (state.final_regular_totals_week == cutoff
                        and state.regular_totals_confirmed and state.overall_record_standings))
            and all(records.get(t) and sum(records[t]) for t in teams)
        ):
            rank = first
            # The elimination rule orders by regular-season finish. A Max PF
            # tiebreak by itself cannot replace this with raw points.
            tie = terms.get("tiebreak", "record_h2h_points_for")
            if tie in ("points_for", "unresolved"):
                tie = "record"
            for tied in _tie_groups(state, teams, tie, cutoff, records):
                placement = (
                    settled(rank, f"Eliminated in Week {week} · lower regular-season finish picks earlier.")
                    if len(tied) == 1
                    else OriginOrder(None, "Same-round finish tied; official regular-season order needed.")
                )
                result.update(dict.fromkeys(tied, placement))
                rank += len(tied)
        else:
            result.update(
                dict.fromkeys(
                    teams, OriginOrder(None, "Confirmed regular-season finish needed for same-round teams.")
                )
            )
        first += len(teams)
    if not path[-1].winner:
        return {**pending("Awaiting verified playoff results."), **result}
    result[path[-1].loser] = settled(first, "Championship runner-up.")
    result[path[-1].winner] = settled(first + 1, "League champion.")
    return result


def settled_origin_order(state, draft_year):
    """An empty mapping delegates to the existing policy path."""
    policy = resolve_draft_order_policy(
        state.draft_order_policies,
        league_id=state.league.league_id,
        draft_season=draft_year,
        as_of=state.as_of,
    )
    if not policy or draft_year != state.league.season + 1:
        return {}
    teams = {team.team_id for team in state.teams}

    def unresolved(reason):
        return dict.fromkeys(teams, OriginOrder(None, reason))

    if len({p.name for p in policy.parameters}) != len(policy.parameters):
        return unresolved("Duplicate draft policy terms.")
    rules = state.league.rules
    if state.rule_configuration:
        provider = state.rule_configuration.provider_rules
        if (
            provider.fantasy_regular_season_end_week != rules.fantasy_regular_season_end_week
            or provider.playoff_team_count != rules.playoff_team_count
        ):
            return unresolved("Provider season totals do not verify the configured cutoff.")
        if provider.scoring != rules.scoring or provider.lineup != rules.lineup:
            return unresolved("Final results under the selected lineup and scoring rules are unavailable.")
    if policy.mechanism == STANDARD_DRAFT_ORDER_MECHANISM_V1:
        # Preserve the standard simulation path while the season is in progress.
        cutoff = rules.fantasy_regular_season_end_week
        if not cutoff or (state.completed_through_week or 0) <= cutoff:
            return {}
        field = _playoff_field(state, cutoff, rules.playoff_team_count)
        terms = {p.name: p.value for p in policy.parameters}
        if terms.get("placement_games_affect_order"):
            return {}  # The existing placement-game policy owns these picks.
        elimination_terms = {
            "non_playoff_tiebreak_policy": STANDARD_REGULAR_SEASON_TIEBREAK,
            "playoff_order_policy": STANDARD_PLAYOFF_ORDER,
            "origin_slot_carries_across_rounds": True,
        }
        if {k: v for k, v in terms.items() if k != "placement_games_affect_order"} != elimination_terms:
            return unresolved("The saved draft-order terms are unsupported.")
        if not field:
            return {}
        observed = playoff_finish_order(state, field, cutoff, {"playoff_order": "elimination"})
        return {team: replace(row, allow_projection=True) for team, row in observed.items()}
    if policy.mechanism != "account_custom_draft_order_v1":
        return unresolved("The saved draft-order rule is unsupported.")
    terms = {p.name: p.value for p in policy.parameters}
    tiebreak = terms.get("tiebreak")
    if (
        set(terms) - {"non_playoff_order", "playoff_order", "tiebreak", "origin_slot_carries_across_rounds"}
        or terms.get("non_playoff_order") != "max_pf"
    ):
        return unresolved("The saved ordering rule or tiebreak is unsupported.")
    cutoff = rules.fantasy_regular_season_end_week
    if not cutoff or (state.completed_through_week or 0) < cutoff:
        return unresolved("Waiting for final regular-season results.")
    field = _playoff_field(state, cutoff, rules.playoff_team_count)
    if field is None or len(teams) != rules.team_count or not teams - field:
        return unresolved("Waiting for a confirmed playoff field.")
    legacy = state.final_regular_totals_week is None
    if legacy and (state.regular_totals_confirmed or state.regular_totals_observed_leg or not closing_results(state)):
        return unresolved("Waiting for final regular-season roster totals.")
    supported = tiebreak in ("record", "unresolved", "record_h2h_points_for", "points_for")
    result = (playoff_finish_order(state, field, cutoff, terms) if supported else
              dict.fromkeys(field, OriginOrder(None, "Waiting for the playoff tiebreak rule.")))
    if not legacy and state.final_regular_totals_week != cutoff:
        result.update(
            dict.fromkeys(teams - field, OriginOrder(None, "Waiting for final regular-season roster totals."))
        )
        return result
    records = closed_records(state) if legacy else {r.team_id: r.final_regular_record for r in state.team_states}
    rows = [row for row in state.team_states if row.team_id not in field]
    if {r.team_id for r in rows} != teams - field or any(
        row.max_points_for is None or row.max_points_for < 0 or not isfinite(row.max_points_for) or not row.max_points_for_provenance for row in rows
    ):
        result.update(
            dict.fromkeys(teams - field, OriginOrder(None, "Final Max PF is missing for a non-playoff team."))
        )
        return result
    if not supported and len({r.max_points_for for r in rows}) != len(rows):
        result.update(dict.fromkeys(teams - field, OriginOrder(None, "Waiting for a Max PF tiebreak rule.")))
        return result
    first = 1
    for _, group in groupby(sorted(rows, key=lambda r: r.max_points_for), key=lambda r: r.max_points_for):
        tied = list(group)
        if len(tied) == 1:
            result[tied[0].team_id] = OriginOrder(first, "League rule · final Max PF")
        elif tiebreak == "points_for" or (
            tiebreak != "unresolved"
            and all(records.get(r.team_id) and sum(records[r.team_id]) for r in tied)
        ):
            start = first
            for same in _tie_groups(state, [r.team_id for r in tied], tiebreak, cutoff, records):
                order = (
                    OriginOrder(start, "League rule · final Max PF, then " + tiebreak.replace("_", " "))
                    if len(same) == 1
                    else OriginOrder(
                        None,
                        (
                            "Tied on final Max PF and regular-season record."
                            if tiebreak == "record"
                            else "Unresolved Max PF tiebreak."
                        ),
                    )
                )
                result.update(dict.fromkeys(same, order))
                start += len(same)
        else:
            reason = (
                "Tied on final Max PF."
                if tiebreak == "unresolved"
                else "Final regular-season record is missing."
            )
            result.update(dict.fromkeys((r.team_id for r in tied), OriginOrder(None, reason)))
        first += len(tied)
    if not (legacy_confirmed(state) if legacy else state.regular_totals_confirmed):
        for team in teams - field:
            if result[team].slot is not None:
                result[team] = OriginOrder(
                    result[team].slot, "Provisional Max PF slot · awaiting a confirming scoring report.", True
                )
    return result


@dataclass(frozen=True)
class PickPosition:
    """One resolution shared by inventory readers and released Value binding."""

    status: str
    slot: int | None
    rule_slot: int | None
    official_slot: int | None
    reason: str
    model: str | None

    def label(self, pick):
        if self.slot is not None:
            return f"{pick.season} {pick.round}.{self.slot:02d}"
        return f"{pick.season} Round {pick.round}"

    def display(self, pick):
        return {
            "position_status": self.status,
            "settled_slot": self.slot,
            "position_label": self.label(pick),
            "position_reason": self.reason,
        }


def pick_positions(state):
    year = state.league.season + 1
    policy = resolve_draft_order_policy(
        state.draft_order_policies, league_id=state.league.league_id, draft_season=year, as_of=state.as_of
    )
    # The provider only publishes verified Sleeper slots from a checked
    # linear board. An older class is never evidence for this class.
    carry = carries_across_rounds(state, policy)
    order = settled_origin_order(state, year)
    unconfirmed = state.unconfirmed_pick_ids()
    linked = state.linked_draft_finish
    recovered = {(team, rnd): slot for team, rnd, slot in linked.slots} if linked else {}
    result = {}
    # Cross-check every claim, including inherited slots. For a confirmed
    # linear draft, a partial official disagreement affects every round.
    def scope(p):
        return (p.season, 0 if p.season == year and carry else p.round)

    claims = {}
    boards = {}
    origins = {}
    for p in state.draft_picks:
        if p.verified_slot:
            boards.setdefault((p.season, p.original_team_id), set()).add(p.verified_slot)
        rule = order.get(p.original_team_id) if p.season == year else None
        if linked and p.season == linked.season == state.league.season:
            prior = recovered.get((p.original_team_id, p.round))
            if prior:
                rule = OriginOrder(prior, "Settled in the preceding season", model="linked_finish")
        if rule and p.season == year and p.round > 1 and not carry and rule.slot:
            rule = OriginOrder(None, "Same slot across rounds has not been confirmed.")
        origins[p.pick_id] = rule
        for slot in (p.verified_slot, rule.slot if rule else None):
            if slot:
                claims.setdefault((scope(p), slot), set()).add(p.original_team_id)
    for pick in state.draft_picks:
        origin = origins[pick.pick_id]
        official = pick.verified_slot
        board = boards.get((pick.season, pick.original_team_id), set())
        rule = origin.slot if origin else None
        slot = None
        model = None
        if pick.pick_id in unconfirmed:
            status, reason = "unavailable", "Awaiting draft update"
        elif (len(board) > 1 or (carry and pick.season == year and rule and board and rule not in board)
              or any(len(claims.get((scope(pick), claim), ())) > 1 for claim in (rule, official))):
            status, reason = "conflict", "Conflicting draft positions · exact valuation withheld"
        elif official and (official > state.league.rules.team_count or (rule and rule != official)):
            status = "conflict"
            reason = f"Sleeper board slot {official} conflicts with league rules"
            if rule:
                reason += f" (slot {rule})"
            reason += " · exact valuation withheld"
        elif official:
            slot = official
            status, reason, model = "official", f"Sleeper board slot {official}", "official_board"
            if origin and rule is None and origin.reason:
                reason += " · " + origin.reason
        elif origin and rule and not origin.provisional:
            slot = rule
            status, reason, model = "settled", origin.reason, origin.model
        elif origin and origin.provisional:
            status, reason = (
                "provisional",
                f"Provisional {pick.round}.{rule:02d} · awaiting scoring confirmation",
            )
        elif origin and origin.allow_projection:
            status, reason = "projected", ""
        elif origin:
            status, reason = "unavailable", origin.reason
        else:
            status, reason = "projected", ""
        result[pick.pick_id] = PickPosition(status, slot, rule, official, reason, model)
    return result


def carry_linked_finish(current, previous, settings, load_parent, *, history=None):
    """Only import known slots from the connected league's direct predecessor."""
    from .account_rules import apply_account_rules
    from .models import LinkedDraftFinish

    year = current.league.season
    receipt = None
    if (
        settings
        and settings.draft_order
        and settings.saved_at <= current.as_of
        and settings.league_id == current.previous_league_id
        and settings.season == year - 1
    ):
        for candidate in (current, previous):
            if (
                not candidate
                or candidate.league.league_id != current.league.league_id
                or candidate.previous_league_id != current.previous_league_id
                or candidate.as_of > current.as_of
            ):
                continue
            saved = candidate.linked_draft_finish
            if (
                saved
                and saved.account_scope == settings.account_scope
                and saved.rule_revision == settings.revision
                and saved.season == year
            ):
                receipt = saved
                break
        if not receipt:
            parent = load_parent()
            if (
                parent
                and parent.league.league_id == current.previous_league_id
                and parent.league.season == year - 1
                and parent.as_of <= current.as_of
                and parent.league.rules.team_count == current.league.rules.team_count
            ):

                def origins(state):
                    return {
                        ref.external_id: t.team_id
                        for t in state.teams
                        for ref in t.provider_refs
                        if ref.provider == "sleeper"
                    }

                old, new = origins(parent), origins(current)
                if len(old) == len(parent.teams) and old.keys() == new.keys():
                    mapping = {old[k]: new[k] for k in old}
                    effective = apply_account_rules(parent, settings)
                    positions = pick_positions(corroborate_saved_close(effective, history))
                    slots = tuple(
                        sorted(
                            (mapping[p.original_team_id], p.round, row.slot)
                            for p in parent.draft_picks
                            if p.season == year and (row := positions[p.pick_id]).status == "settled"
                        )
                    )
                    if slots:
                        receipt = LinkedDraftFinish(
                            season=year,
                            slots=slots,
                            account_scope=settings.account_scope,
                            rule_revision=settings.revision,
                        )
    return current.model_copy(update={"linked_draft_finish": receipt})
