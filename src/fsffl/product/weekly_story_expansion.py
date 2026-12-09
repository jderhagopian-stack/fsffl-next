"""Evidence for Weekly stories that don't come from a box score alone."""
from datetime import timedelta
from functools import lru_cache
from itertools import combinations
from math import isfinite


@lru_cache(maxsize=2)
def _weekly_kickoff_days(season):
    from fsffl.forecast.late_start_snapshot import _schedule_coordinate
    from fsffl.providers.sleeper_live import SleeperLiveSource

    rows = SleeperLiveSource(timeout_seconds=2).fetch_nfl_regular_season_schedule(season=season)
    dates = {}
    for row in rows:
        week = int(row["week"])
        day = _schedule_coordinate(row)[1]
        dates[week] = min(day, dates.get(week, day))
    if not dates:
        raise ValueError("The schedule does not establish when the week started")
    return dates


def weekly_kickoff_day(season, week):
    return _weekly_kickoff_days(season).get(week)


def receipt_evidence(state, record, rosters, week):
    """Read already-published activity. No new transaction scan or refresh."""
    from .trade_edition import collect_trades

    result = record.result
    if record.error or not result or week < 2:
        return {}
    ids = [ref.external_id for ref in state.league.provider_refs if ref.provider == "sleeper"]
    if len(ids) != 1 or record.sleeper_league_external_id != ids[0]:
        return {}
    profiles = []
    owners = dict(result.current_owner_by_roster)
    for profile in result.profiles:
        activity = profile.current_season_activity
        if (profile.league_family_id == result.league_family_id and activity and
                activity.season == state.league.season and activity.league_external_id == ids[0] and
                activity.cutoff <= state.as_of and profile.as_of <= state.as_of):
            profiles.append((profile, activity))
    try:
        _, _, _, trades = collect_trades(state, record)
    except ValueError:
        trades = []
    if not profiles and not trades:
        return {}
    try:
        kickoff = weekly_kickoff_day(state.league.season, week)
    except (OSError, TypeError, ValueError, KeyError):
        return {}
    if kickoff is None:
        return {}
    # A known local calendar date is enough to prove a receipt on a prior date.
    # Same-day moves are deliberately omitted; their order relative to kickoff can be ambiguous.
    qualified = {}
    continuity = {}
    for profile, activity in profiles:
        if activity.cutoff.date() < kickoff or activity.missing_completion_count:
            continue
        recent = activity.recent_moves
        for rid, owner in owners.items():
            if owner != profile.owner_id or rid not in rosters:
                continue
            earliest = min((m.completed_at for m in recent), default=None)
            continuity[rosters[rid]] = (earliest if len(recent) >= 12 else None, recent)

    def add(team, player, when, cue, former=None):
        qualified.setdefault((team, player), []).append((when, cue, former))

    for trade in trades:
        if not kickoff - timedelta(days=35) <= trade[0].completed_at.date() < kickoff:
            continue
        senders = {a.asset_ref: move.event.roster_id for move in trade
                   for a in move.event.disposed if a.kind == "player"}
        for move in trade:
            rid = move.event.roster_id
            for asset in move.event.acquired:
                sender = senders.get(asset.asset_ref)
                if asset.kind == "player" and rid in rosters and sender in rosters and sender != rid:
                    add(rosters[rid], asset.asset_ref, move.completed_at, "trade-reunion", rosters[sender])

    for team, (_, recent) in continuity.items():
        for move in recent:
            event = move.event
            if (rosters.get(event.roster_id) != team or owners.get(event.roster_id) != event.owner_id or
                    move.completed_at.date() > kickoff):
                continue
            day = move.completed_at.date()
            for asset in event.disposed:
                if asset.kind == "player":
                    add(team, asset.asset_ref, move.completed_at, None)
            for asset in event.acquired:
                if asset.kind != "player":
                    continue
                if event.kind == "trade" and any(
                        row[1] == "trade-reunion" and row[0] == move.completed_at
                        for row in qualified.get((team, asset.asset_ref), ())) and day < kickoff:
                    continue  # The balanced receipt already describes this same acquisition.
                waiver = event.kind == "waiver" and kickoff-timedelta(days=14) <= day < kickoff
                add(team, asset.asset_ref, move.completed_at, "waiver-rescue" if waiver else None)

    receipts = {}
    for key, rows in qualified.items():
        team, _ = key
        if team not in continuity:
            continue
        earliest, _ = continuity[team]
        latest = max(row[0] for row in rows)
        if earliest is not None and latest < earliest:
            continue  # The bounded ledger does not prove continuity back to the acquisition.
        matches = {row[1:] for row in rows if row[0] == latest}
        if len(matches) == 1:
            move = matches.pop()
            if move[0]:
                receipts[key] = move
    return receipts


def player_recap_pitches(games, boxes, receipts, player_names):
    pitches = {}
    for game in games:
        a, b, x, y = game["a"], game["b"], game["a_points"], game["b_points"]
        if x == y:
            continue
        winner, loser, score = (a, b, x) if x > y else (b, a, y)
        box = boxes.get(winner)
        if not box or any(not isfinite(p) for p in box.values()) or abs(sum(box.values())-score) > .011:
            continue
        margin = round(abs(x-y), 2)
        options = []
        for player_id, points in box.items():
            receipt = receipts.get((winner, player_id))
            name = player_names.get(player_id)
            if not name or not receipt or points < 15 or round(points, 2) <= margin:
                continue
            cue, former = receipt
            if cue == "trade-reunion" and former != loser:
                continue
            if cue not in ("trade-reunion", "waiver-rescue"):
                continue
            options.append(dict(cue=cue, player=name, points=points, margin=margin, winner=winner, loser=loser))
        if options:
            pitches[(a, b)] = sorted(options, key=lambda row: (-row["points"], row["player"]))
    return pitches


def late_race_story(teams, schedule, left, spots, rules):
    """State what an outcome changes on record, without treating Points For as known."""
    if (left not in (2, 3) or not rules or rules.qualification_unavailability_reason() or
            not 0 < (spots or 0) < len(teams) or len(schedule) != left):
        return None
    ids = {team["id"] for team in teams}
    if any(not team["record"] for team in teams):
        return None
    for slate in schedule:
        seen = [i for pair in slate for i in pair]
        if len(seen) != len(ids) or set(seen) != ids:
            return None
    records = {t["id"]: t["record"] for t in teams}
    credit = {i: 2*r[0]+r[2] for i, r in records.items()}
    cut = sorted(credit.values(), reverse=True)[spots-1]
    near_cut = lambda i: abs(credit[i]-cut) <= 2
    games = schedule[0]
    if left == 2:
        # Count every team that could match the subject, even on a points tie.
        # Individual ceilings may be mutually exclusive; that makes this sufficient, not exhaustive.
        for i in sorted(ids, key=lambda t: (-credit[t], t)):
            if (not near_cut(i) or sum(credit[j]+4 >= credit[i] for j in ids-{i}) < spots):
                continue  # already safe, or not the cutoff story
            own = next(pair for pair in games if i in pair)
            for other in [None, *(pair for pair in games if pair != own)]:
                for help_winner in other or (None,):
                    drops = set(own)-{i}
                    if other:
                        drops |= set(other)-{help_winner}
                    still_in_range = sum(credit[j]+(2 if j in drops else 4) >= credit[i]+2 for j in ids-{i})
                    if still_in_range < spots:
                        wins, losses, ties = records[i]
                        return dict(cue="clinch", team=i, game=list(own), help_winner=help_winner,
                                    help_loser=next((j for j in other or () if j!=help_winner), None),
                                    proof=dict(floor=[wins+1, losses+1, ties], spots=spots, rivals=still_in_range))
    choices = []
    for game, other in combinations(games, 2):
        for pair, third_game in ((game, other), (other, game)):
            for rival, needed in (pair, pair[::-1]):
                for subject in third_game:
                    if not (near_cut(subject) and near_cut(rival)) or credit[subject] >= credit[rival]:
                        continue
                    if credit[subject]+2 < credit[rival]:
                        continue
                    choices.append((abs(credit[rival]-cut)+abs(credit[subject]-cut), subject, rival, needed,
                                    next(j for j in third_game if j!=subject)))
    if choices:
        _, subject, rival, needed, opponent = min(choices)
        return dict(cue="rooting-interest", team=subject, rival=rival, help_winner=needed,
                    opponent=opponent, moves_ahead=credit[subject]+2>credit[rival])
    return None


def playoff_race_field(teams, schedule, first_week, spots, rules):
    """A conservative record-only path for every club, not picks from modeled odds.

    Equal final records count against any guarantee. A club is ruled out only
    when enough rivals are already strictly above its best possible record.
    Bounded search tests a next-game win or winning out, plus up to two outside
    results. For immediate clinches, the help must be this week. Other games can tie.
    """
    left = len(schedule)
    if (left not in (1, 2, 3) or not rules or rules.qualification_unavailability_reason()
            or not 0 < (spots or 0) < len(teams) <= 16):
        return None
    ids = {t["id"] for t in teams}
    records = {t["id"]: t["record"] for t in teams}
    if len(ids) != len(teams) or any(
            not r or len(r) != 3 or any(type(n) is not int or n < 0 for n in r)
            or sum(r) != first_week-1 for r in records.values()):
        return None
    games = {}
    for w, slate in enumerate(schedule, first_week):
        seen = [i for game in slate for i in game]
        if len(seen) != len(ids) or set(seen) != ids or any(len(pair) != 2 for pair in slate):
            return None
        games.update({(w, n): tuple(pair) for n, pair in enumerate(slate)})

    base = {i: 2*r[0]+r[2] for i,r in records.items()}
    clauses = []
    out = []
    safe = []
    for team in sorted(ids, key=lambda i:(-base[i], i)):
        others = ids-{team}
        own = [key for key,pair in games.items() if team in pair]
        opening = own[0]
        opponent = next(t for t in games[opening] if t!=team)
        best = base[team]+2*left

        def rivals(conditions):
            floor = base[team] + 2*sum(winner==team for winner in conditions.values())
            caps = {i: base[i] for i in others}
            for key,pair in games.items():
                possible = (conditions[key],) if key in conditions else pair
                for j in possible:
                    if j!=team:
                        caps[j] += 2
            return sum(value>=floor for value in caps.values())

        if rivals({}) < spots:
            safe.append(team)
            continue
        if sum(base[j]>best for j in others) >= spots:
            out.append(team)
            continue
        def help_options(keys):
            yield ()
            for k in keys:
                for a in games[k]:
                    yield ((k,a),)
            for k,l in combinations(keys,2):
                for a in games[k]:
                    for b in games[l]:
                        yield ((k,a),(l,b))

        done = False
        for status, locks in (("clinch_this_week",{opening:team}),
                              ("win_out",{key:team for key in own})):
            help_games = [k for k in games if k not in locks
                          and (status=="win_out" or k[0]==first_week)]
            for help_ in help_options(help_games):
                limit = rivals({**locks, **dict(help_)})
                if limit < spots:
                    clauses.append(dict(team=team, status=status, opponent=opponent, rivals=limit,
                                        help=[dict(week=k[0], winner=winner, loser=next(i for i in games[k] if i!=winner))
                                              for k,winner in help_]))
                    done = True
                    break
            if done:
                break
        if not done:
            w,l,t = records[team]
            clauses.append(dict(team=team, status="in_play", opponent=opponent,
                                best_record=[w+left,l,t]))
    return dict(spots=spots,left=left,week=first_week,clinched=safe,eliminated=out,paths=clauses)
