"""League trade annual. All marks are retrospective editorial opinions."""
from collections import Counter, defaultdict
from math import isfinite

from .owner_current_season import asset_labels
from .trade_report_faab import cash_sale_context, comparable_waivers, faab_rule_note
from .trade_annual_editorial import reviewed_trade
from .periodical_stories import receipt_story
from .report_storylines import narrative_bank, render_story
from .report_voice import choose_report_line
from .trade_report_story import (
    opening_terms, production_index, side_story, story_headline, story_watch, trade_one_liner,
)


def collect_trades(state, record):
    """Admit one complete, balanced ledger from a single league and receipt cutoff."""
    ids = [r.external_id for r in state.league.provider_refs if r.provider == "sleeper"]
    if len(ids) != 1 or not record.result or record.sleeper_league_external_id != ids[0]:
        raise ValueError("Saved trade history is unavailable for this league.")
    result = record.result
    owners = dict(result.current_owner_by_roster)
    profiles = {p.owner_id: p for p in result.profiles if p.league_family_id == result.league_family_id}
    names = {int(r.external_id): t.display_name for t in state.teams for r in t.provider_refs
             if r.provider == "sleeper" and r.external_id.isdecimal()}
    trades = defaultdict(list)
    cutoffs = set()
    if not names or len(names) != len(state.teams):
        raise ValueError("Some franchises are missing from the archive.")
    for roster in names:
        p = profiles.get(owners.get(roster))
        activity = p.current_season_activity if p else None
        if (not activity or activity.league_external_id != ids[0] or activity.season != state.league.season
                or activity.cutoff > state.as_of or p.as_of > state.as_of or activity.missing_completion_count
                or activity.trade_count != len(activity.trade_examples)):
            raise ValueError("The saved trade receipts are incomplete for this league.")
        cutoffs.add(activity.cutoff)
        for move in activity.trade_examples:
            event = move.event
            if (event.owner_id != p.owner_id or event.roster_id != roster or event.kind != "trade"
                    or event.league_family_id != result.league_family_id):
                raise ValueError("A trade receipt has conflicting franchise information.")
            trades[move.source_sha256].append(move)
    if len(cutoffs) != 1:
        raise ValueError("The franchises have different trade-history cutoffs.")
    for moves in trades.values():
        acquired = Counter((a.asset_ref, a.faab_amount) for m in moves for a in m.event.acquired)
        sent = Counter((a.asset_ref, a.faab_amount) for m in moves for a in m.event.disposed)
        participants = {m.event.roster_id for m in moves}
        if (len(participants) < 2 or len(participants) != len(moves) or acquired != sent
                or not acquired or len({m.completed_at for m in moves}) != 1
                or any(set(m.event.counterparty_owner_ids) != {x.event.owner_id for x in moves if x is not m}
                       for m in moves)):
            raise ValueError("The two sides of a saved trade do not agree.")
    return ids[0], names, cutoffs.pop(), sorted(trades.values(), key=lambda ms: (ms[0].completed_at, ms[0].source_sha256))


def verdict(edge, thresholds):
    for threshold, better, worse in zip(thresholds, ("NUCLEAR", "ON FIRE", "NICE"),
                                      ("DISASTER", "DUMPSTER", "OOF")):
        if abs(edge) >= threshold:
            return better if edge > 0 else worse
    return "FAIR"


def season_take(event, moves, weeks, later, season, completed, label):
    if not weeks:
        return "UNAVAILABLE", "The finished weekly lineups are unavailable."
    outgoing = {a.asset_ref for a in event.disposed}
    received = {a.asset_ref for a in event.acquired}
    relevant = (*event.acquired, *event.disposed)
    def untraced(assets):
        return any(a.kind == "faab" or (a.kind == "pick" and a.pick_season <= season) for a in assets)

    unresolved = untraced(relevant)
    tally = [0., 0.]
    starts = [0, 0]
    performances = [Counter(), Counter()]
    count = 0
    for first, last, lineups in weeks:
        if first <= completed.date():
            continue
        count += 1
        for move in moves:
            team = move.event.roster_id
            for a in move.event.acquired:
                if a.kind != "player" or a.asset_ref not in received | outgoing:
                    continue
                exit_at = later.get((team, a.asset_ref))
                if exit_at and exit_at.date() <= last:
                    continue
                pts = lineups[team].get(a.asset_ref)
                if pts is not None:
                    side = int(a.asset_ref in outgoing)
                    tally[side] += pts
                    starts[side] += 1
                    performances[side][label(a)] += pts
    if unresolved and not any(a.kind == "player" for a in event.acquired):
        return "TOO SOON", "Their season return depends on what the pick or waiver money bought."
    if not count or not sum(starts):
        return "TOO SOON", "Neither side has a scored start in the full weeks checked after this trade."
    diff = tally[0] - tally[1]
    stars = performances[0] if diff >= 0 else performances[1]
    leader = max(stars, key=stars.get) if stars else None
    detail = f" {leader} accounted for {stars[leader]:g} of those points." if leader else ""
    mark = verdict(diff, (90, 45, 12))
    if unresolved:
        if not any(a.kind == "player" for a in event.disposed):
            if not starts[0]:
                return "TOO SOON", "The incoming player has yet to post a start in the weeks checked."
            return ("NICE" if tally[0] >= 12 else "FAIR"), (
                f"The player return delivered {tally[0]:g} points in {starts[0]} starts. "
                "What the pick or cash bought is still open.")
        detail += " This grade covers the players. The pick or waiver-money return is still open."
    return mark, (
        f"Across {count} verified full weeks, the return put up {tally[0]:g} points in {starts[0]} starts. The players sent away put up "
        f"{tally[1]:g} in {starts[1]} starts for their new teams." + detail)


def dynasty_take(event, prices, label, season):
    assets = (*event.acquired, *event.disposed)
    got = sum(prices[a.asset_ref] for a in event.acquired if a.asset_ref in prices)
    paid = sum(prices[a.asset_ref] for a in event.disposed if a.asset_ref in prices)
    missing_in = [a for a in event.acquired if a.asset_ref not in prices]
    missing_out = [a for a in event.disposed if a.asset_ref not in prices]
    missing = missing_in + missing_out
    cash_only_gap = (missing and all(a.kind == "faab" for a in missing)
                     and all(any(a.asset_ref in prices for a in side) for side in (event.acquired, event.disposed)))
    if missing and not cash_only_gap:
        assets_without_prices = ", ".join(label(a) for a in missing)
        context = f"Missing a comparable price for {assets_without_prices}."
        incoming = f"{got:,.0f} priced points received" if got else "no priced return"
        outgoing = f"{paid:,.0f} priced points sent" if paid else "no priced assets sent"
        known = f"On the available prices, {incoming} and {outgoing}."
        # Only call an edge if the missing assets are all on the side already ahead.
        if min(got, paid) > 0 and abs(got - paid) / max(got, paid) >= .12:
            if not missing_out and got > paid:
                return "LEAN NICE", f"The return is already ahead on priced assets. {known} {context}"
            if not missing_in and paid > got:
                return "LEAN OOF", f"The assets they sent already come out ahead. {known} {context}"
        if not (got or paid):
            return "OPEN CALL", context
        return "OPEN CALL", f"{known} {context} That could change the verdict."
    if not max(got, paid):
        return "OPEN CALL", "This exchange has no comparable player or pick prices."
    edge = (got-paid)/max(got, paid)
    mark = verdict(edge, (.65, .35, .12))
    future = [a for a in assets if a.kind == "pick" and a.pick_season > season]
    if future:
        # An open pick can buy leverage today. Its player's career is still unwritten.
        mark = {"NUCLEAR": "ON FIRE", "DISASTER": "OOF", "DUMPSTER": "OOF"}.get(mark, mark)
    if abs(edge) < .12:
        reason = "You can argue the players. The market sees little daylight between the packages."
    elif future:
        owner_took_picks = any(a in future for a in event.acquired)
        reason = ("They bought draft capital whose eventual slots will decide the return." if owner_took_picks else
                  "They paid for a known return with picks whose slots can still change.")
    else:
        lead = max((a for a in assets if a.asset_ref in prices), key=lambda a: prices[a.asset_ref])
        reason = f"{label(lead)} carries the biggest price tag in this deal."
    if cash_only_gap:
        reason += " The grade covers players and picks. Waiver cash is priced separately by each owner."
    return mark, f"{reason} The return prices at {got:,.0f} against {paid:,.0f} sent."



def dynasty_with_waivers(event, prices, label, season, completed, waiver_moves):
    cash = {a.asset_ref: a.faab_amount for a in (*event.acquired, *event.disposed)
            if a.kind == "faab" and a.asset_ref not in prices}
    if not cash or not waiver_moves:
        return dynasty_take(event, prices, label, season)
    bands = {ref: comparable_waivers(amount, completed, waiver_moves, prices)
             for ref, amount in cash.items()}
    if any(band is None for band in bands.values()):
        return dynasty_take(event, prices, label, season)
    if any(a.asset_ref not in prices and a.asset_ref not in bands for a in (*event.acquired, *event.disposed)):
        return dynasty_take(event, prices, label, season)
    # Pair the lowest possible return with the highest possible cost, and vice versa.
    incoming = {a.asset_ref for a in event.acquired}
    low = {**prices, **{ref: band[0 if ref in incoming else 1] for ref, band in bands.items()}}
    high = {**prices, **{ref: band[1 if ref in incoming else 0] for ref, band in bands.items()}}
    down = dynasty_take(event, low, label, season)[0]
    up = dynasty_take(event, high, label, season)[0]
    notes = [
        f"${cash[ref]} FAAB: {count} comparable winning claims in the prior 28 days had "
        f"report-date prices of {lo:,.0f}–{hi:,.0f} points."
        for ref, (lo, hi, count) in bands.items()
    ]
    if down == up:
        return down, " ".join(notes) + " The grade holds across that range."
    return "OPEN CALL", " ".join(notes) + f" The grade ranges from {down} to {up}."


def build_edition(runtime, names, cutoff, trades, weeks, editorial=None, *, results=None, reserves=(), exercised=None, waiver_moves=(), snapshot_store=None):
    editorial = editorial or {}
    names = {r: editorial.get("teams", {}).get(str(r), name) for r, name in names.items()}
    state = runtime.league_state
    labels = asset_labels(state)
    positions = {f"sleeper:player:{r.external_id}":p.position.value for p in state.players
                 for r in p.provider_refs if r.provider=="sleeper"}
    production = production_index(state, results or {})
    values = runtime.value_evidence
    priced = tuple(r for r in values.fsffl_cardinal_values if isfinite(r.score)
                   and getattr(r, "as_of", cutoff) <= cutoff) if values and values.league_state_id == state.state_id else ()
    canonical = {r.asset_id: r.score for r in priced}
    pricing_dates = sorted({r.as_of.date().isoformat() for r in priced if getattr(r, "as_of", None)})
    prices = dict(canonical)
    outstanding = {}
    holders = {o.pick_id:o.owner_team_id for o in getattr(state,"pick_ownership",())}
    team_labels = {t.team_id:names[int(r.external_id)] for t in state.teams for r in t.provider_refs
                   if r.provider=="sleeper" and r.external_id.isdecimal() and int(r.external_id) in names}
    uncertain = state.unconfirmed_pick_ids() if state.draft_picks else set()
    for pick in state.draft_picks:
        origin = next((r.external_id for t in state.teams if t.team_id == pick.original_team_id
                       for r in t.provider_refs if r.provider == "sleeper"), None)
        ref = f"sleeper:pick:{pick.season}:{pick.round}:{origin}"
        if pick.pick_id not in uncertain and holders.get(pick.pick_id) in team_labels:
            outstanding[ref]=team_labels[holders[pick.pick_id]]
        if pick.pick_id in canonical:
            prices[ref] = canonical[pick.pick_id]

    def label(a):
        if a.kind == "pick":
            origin = a.asset_ref.rsplit(":", 1)[-1]
            return f"{a.pick_season} round {a.pick_round} ({names.get(int(origin), origin) if origin.isdecimal() else origin})"
        if a.kind == "faab":
            return f"${a.faab_amount} FAAB"
        return labels.get(a.asset_ref, f"Player {a.asset_ref.rsplit(':', 1)[-1]}")

    roster_context = cash_sale_context(trades, state, snapshot_store, names, label)
    ledger = []
    editorial_cues = []
    counts = Counter()
    activity = Counter()
    cash = 0
    next_exit = {}
    def receipt_terms(side):
        return [(a.kind.value, a.pick_season, a.pick_round, label(a)) for a in side]

    for moves in reversed(trades):
        completed = moves[0].completed_at
        sides = []
        story = [opening_terms(moves,names,positions,label)]
        reviewed = reviewed_trade(editorial, moves)
        selected = exercised[1] if exercised and completed < exercised[0] else {}
        used = {a.asset_ref: selected[a.asset_ref] for move in moves for a in move.event.acquired
                if a.kind == "pick" and a.asset_ref not in prices and a.asset_ref in selected}
        report_prices = {**prices, **{ref: prices[player] for ref, (player, _) in used.items()
                                      if player in prices}} if used else prices

        receipt_lead = None
        trade_day = completed.strftime("%B %d").replace(" 0"," ")
        if len(moves)>=3 and not reviewed:
            clubs = sorted(names[m.event.roster_id] for m in moves)
            receipt_lead = render_story(narrative_bank(),"opening_manyClubs",moves[0].source_sha256,
                                        date=trade_day,clubs=", ".join(clubs),count=len(clubs))

        for m in sorted(moves, key=lambda m: m.event.roster_id):
            e = m.event
            if not reviewed and not receipt_lead:
                receipt_lead = receipt_story(m.source_sha256,names[e.roster_id],
                                             receipt_terms(e.acquired),receipt_terms(e.disposed))
            counts.update(a.kind.value for a in e.acquired)
            activity[e.roster_id] += 1
            cash += sum(a.faab_amount for a in e.acquired if a.kind == "faab")
            onward = [f"{label(a)} changed hands again on {next_exit[e.roster_id, a.asset_ref].date()}."
                      for a in e.acquired if (e.roster_id, a.asset_ref) in next_exit]
            for asset in e.acquired:
                if asset.asset_ref in used:
                    player, slot = used[asset.asset_ref]
                    name = labels.get(player, f"Player {player.rsplit(':', 1)[-1]}")
                    onward.append(f"{label(asset)} became {name} at {slot}.")
            grade, reason = dynasty_with_waivers(e, report_prices, label, state.league.season, completed, waiver_moves)
            if any(a.asset_ref in used and a.asset_ref in report_prices for a in (*e.acquired, *e.disposed)):
                reason += " Exercised picks use the selected player’s report-date price."
            sides.append(dict(season_basis="lineup", onward=onward, team=names[e.roster_id], received=list(map(label, e.acquired)),
                              sent=list(map(label, e.disposed)), season=season_take(
                                  e, moves, weeks, next_exit, state.league.season, completed, label),
                              dynasty=(grade, reason)))
            argument, fallback = side_story(
                m, names, state.league.season, cutoff, state.completed_through_week or 0,
                production, next_exit, label, reserves)
            story.append(argument)
            pick_refs = [a.asset_ref for a in e.acquired if a.kind=="pick"]
            if pick_refs and all(outstanding.get(ref)==names[e.roster_id] for ref in pick_refs):
                count=len(pick_refs)
                story.append(f"As of {state.as_of.date()}, {names[e.roster_id]} still held "
                             + ("that pick." if count==1 else "both picks." if count==2 else f"all {count} picks."))
            if fallback and sides[-1]["season"][0] == "UNAVAILABLE":
                sides[-1]["season"] = fallback
                sides[-1]["season_basis"] = "nfl"
            if reviewed:
                marks = reviewed["grades"][str(e.roster_id)]
                sides[-1].update(season=(marks[0], ""), dynasty=(marks[1], ""), season_basis="editorial")
        context = roster_context.get(moves[0].source_sha256)
        if context:
            story.insert(1, context.note)
        headline, theme, story_priority = story_headline(moves, names, next_exit, label, reserves)
        if context and context.headline and not reviewed:
            headline, theme, story_priority = context.headline, "The roster squeeze", 1
        one_liner, cue = trade_one_liner(
            moves, names, label, cutoff, state.completed_through_week or 0, production, next_exit,
            roster_headline=context.headline if context else None,
        )
        if receipt_lead and not context and not reviewed:
            story[0] = receipt_lead["body"]
        ledger.append(dict(date=completed.date().isoformat(), sides=sides, headline=headline, theme=theme,
                           story_priority=story_priority, one_liner=one_liner,
                           watch=story_watch(theme, sides),
                           argument=reviewed["argument"] if reviewed else " ".join(filter(None,story)),
                           reviewed_on=editorial["published"] if reviewed else None))
        editorial_cues.append((None if reviewed else cue, moves[0].source_sha256))
        for m in moves:
            for a in m.event.disposed:
                next_exit[m.event.roster_id, a.asset_ref] = completed
    # Older trades get first choice so an added receipt does not reshuffle their lines.
    used_lines: set[str] = set()
    for deal, (cue, receipt) in zip(reversed(ledger), reversed(editorial_cues), strict=True):
        punchline = choose_report_line(cue, receipt, used_lines)
        if punchline:
            deal["punchline"] = punchline
    busiest = max(ledger, key=lambda deal: sum(len(s["received"]) for s in deal["sides"]), default=None)
    leaders = [names[r] for r in sorted(activity) if activity[r] == max(activity.values())]
    return dict(league=state.league.name, season=state.league.season, cutoff=cutoff.isoformat(),
                as_of=state.as_of.isoformat(), faab_dollars=cash, counts=counts, ledger=ledger,
                faab_rules=faab_rule_note(state.league),
                pricing_dates=pricing_dates, completed_week=state.completed_through_week,
                participating=len(activity), leaders=leaders, leader_count=max(activity.values(), default=0),
                biggest=busiest, scored_weeks=len(weeks))
