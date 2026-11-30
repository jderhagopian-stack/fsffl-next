"""League-local waiver buying power for retrospective trade commentary."""
from dataclasses import dataclass
from datetime import timedelta


def faab_rule_note(league):
    if any(ref.provider == "sleeper" and ref.external_id == "1312071960615731200"
           for ref in league.provider_refs):
        return "$100 annual allotment. Up to $50 can roll over. Maximum balance is $200."
    return None


def waiver_receipts(record, league, season, cutoff):
    receipts = {}
    for profile in record.result.profiles:
        activity = profile.current_season_activity
        if (profile.league_family_id != record.result.league_family_id or not activity
                or activity.league_external_id != league or activity.season != season
                or activity.cutoff != cutoff):
            continue
        for move in activity.waiver_examples:
            receipts[move.event.event_id] = move
    return tuple(receipts.values())


def comparable_waivers(amount, completed, receipts, prices):
    """Observed one-claim outcomes near this bid and date, in edition-date prices."""
    eligible = {}
    for move in sorted(receipts, key=lambda move: move.completed_at):
        if (not move.waiver_bid or not amount / 2 <= move.waiver_bid <= amount
                or not completed - timedelta(days=28) <= move.completed_at < completed):
            continue
        assets = move.event.acquired
        if len(assets) == 1 and assets[0].kind == "player":
            eligible[assets[0].asset_ref] = move.event.roster_id
    priced = {key: roster for key, roster in eligible.items() if key in prices}
    if len(priced) < 3 or len(set(priced.values())) < 2 or 2 * len(priced) < len(eligible):
        return None
    values = [prices[key] for key in priced]
    return min(values), max(values), len(values)


@dataclass(frozen=True)
class CashSaleContext:
    note: str
    headline: str | None = None


def cash_sale_context(trades, league_state, snapshot_store, names, label):
    """Check roster pressure for up to four player-for-cash receipts per edition."""
    from fsffl.state.models import RosterSlot

    if snapshot_store is None:
        return {}
    context = {}
    attempts = 0
    for moves in reversed(trades):
        if len(moves) != 2:
            continue
        seller = next((m for m in moves if m.event.acquired
                       and all(a.kind == "faab" for a in m.event.acquired)
                       and len(m.event.disposed) == 1 and m.event.disposed[0].kind == "player"), None)
        if seller is None:
            continue
        attempts += 1
        try:
            snapshot = snapshot_store.latest_at_or_before(
                league_state.league.league_id, seller.event.occurred_at
            )
        except Exception:
            # Optional history cannot take the rest of the annual offline.
            break
        if (snapshot is not None and snapshot.league.league_id == league_state.league.league_id
                and snapshot.league.season == seller.event.season
                and timedelta(0) <= seller.event.occurred_at - snapshot.as_of <= timedelta(hours=6)):
            roster = next((team for team in snapshot.teams if any(
                r.provider == "sleeper" and r.external_id == str(seller.event.roster_id)
                for r in team.provider_refs)), None)
            state = next((t for t in snapshot.team_states if roster and t.team_id == roster.team_id), None)
            if state is not None:
                active = {r.player_id for r in state.roster if r.slot not in {RosterSlot.IR, RosterSlot.TAXI}}
                limit = snapshot.league.rules.roster_size
                player = seller.event.disposed[0]
                player_ids = {p.player_id for p in snapshot.players if p.player_id == player.asset_ref or any(
                    r.provider == "sleeper" and "sleeper:player:" + r.external_id == player.asset_ref
                    for r in p.provider_refs)}
                if active & player_ids:
                    name = names[seller.event.roster_id]
                    headline = None
                    if len(active) > limit:
                        headline = f"{name} had {len(active)} players and {limit} chairs."
                        note = (f"{name} had {len(active)} active players for {limit} spots in the last saved "
                                f"roster before the offer. Moving {label(player)} would clear one spot and "
                                "bring in waiver money. The snapshot leaves open which player they would have cut.")
                    elif len(active) == limit:
                        note = (f"{name} was at the {limit}-player active limit in the last saved roster. "
                                f"Moving {label(player)} opened a spot and brought in waiver money.")
                    else:
                        note = (f"{name} had {limit - len(active)} open active spots in the last saved "
                                "roster before the offer.")
                    context[seller.source_sha256] = CashSaleContext(note, headline)
        if attempts == 4:
            break
    return context
