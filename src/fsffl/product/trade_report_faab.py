"""League-local waiver buying power for retrospective trade commentary."""
from datetime import timedelta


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
