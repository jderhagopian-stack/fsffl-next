"""Observed regular-season returns for one connected Sleeper season."""
from bisect import bisect_right
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from math import isfinite
from threading import BoundedSemaphore

from fastapi import Depends, HTTPException

from fsffl.forecast.late_start_snapshot import _schedule_coordinate
from fsffl.persistence.contracts import ArtifactKey, ReusableArtifactRecord, canonical_fingerprint
from fsffl.providers.sleeper_live import SleeperLiveSource

from .championship_edition import _asset_price, _owners, _path, _record, _regular_season, _transaction_time, playoff_rules
from .championship_routes import _linked_league
from .trade_report_draft import exercised_picks
from .trade_receipt_branches import receipt_branches
from .owner_trade_findings import owner_trade_findings
from .trade_report_names import franchise_labels

_admission = BoundedSemaphore(1)


def _score(box, pid):
    """A missing player score is unknown. An explicit bench zero is evidence."""
    if not box or not isinstance(box.get("players"), list) or pid not in box["players"]:
        return None
    starters = box.get("starters")
    if not isinstance(starters, list) or not starters:
        return None
    if pid in starters:
        points = box.get("starters_points")
        if starters.count(pid) != 1 or not isinstance(points, list) or len(points) != len(starters):
            return None
        value = points[starters.index(pid)]
        if (box.get("players_points") or {}).get(pid, value) != value:
            return None
        role = "started"
    else:
        value = (box.get("players_points") or {}).get(pid)
        role = "bench"
    return (role, value) if type(value) in (int, float) and isfinite(value) else None


def _transactions(rows, cutoff):
    found = {}
    for row in rows:
        if row.get("status") != "complete":
            continue
        tid, when = row.get("transaction_id"), _transaction_time(row)
        if not tid or when is None or (tid in found and found[tid][1] != row):
            raise ValueError("A completed transaction has a missing or conflicting receipt.")
        if when <= cutoff:
            found[tid] = (when, row)
    return sorted(found.values(), key=lambda item: (item[0], item[1]["transaction_id"]))


def _prior_standings(source, league, rosters):
    """One completed predecessor. Never attach another manager's record."""
    previous = league.get("previous_league_id")
    if not previous:
        return {}, "This league has no linked previous season.", True
    reason = "The previous season’s final standings could not be verified."
    try:
        lid = str(previous)
        old = source.fetch_championship_evidence(lid)
        year = int(league["season"]) - 1
        if (not isinstance(old, dict) or str(old["league_id"]) != lid or int(old["season"]) != year
                or old.get("status") != "complete"):
            return {}, reason, False
        # The final NFL regular-season game is a conservative date fence even
        # when the fantasy league's historical schedule rules are incomplete.
        games = source.fetch_nfl_regular_season_schedule(season=year)
        final_week = 18 if year >= 2021 else 17
        final_day = max(_schedule_coordinate(g)[1] for g in games if int(g["week"]) == final_week)
        previous_rosters = source.fetch_championship_evidence(lid, "rosters")
        if not isinstance(previous_rosters, list) or not previous_rosters or not all(
                isinstance(row, dict) for row in previous_rosters):
            return {}, reason, False
        current = _owners({"rosters": rosters})
        previous_owners = Counter(str(row.get("owner_id")) for row in previous_rosters)
        current_owners = Counter(current.values())
        previous_slots = Counter(row.get("roster_id") for row in previous_rosters)
        prior = {}
        for row in previous_rosters:
            rid = row["roster_id"]
            owner = current.get(rid)
            if (not owner or str(row.get("owner_id")) != owner or previous_slots[rid] != 1
                    or previous_owners[owner] != 1 or current_owners[owner] != 1):
                continue
            counts = [(row.get("settings") or {}).get(key) for key in ("wins", "losses", "ties")]
            if all(type(n) is int and n >= 0 for n in counts) and sum(counts):
                wins, losses, ties = counts
                record = f"{wins}–{losses}" + (f"–{ties}" if ties else "")
                prior[rid] = (final_day, {"season": year, "record": record})
        return prior, "No previous-season record was verified for this franchise under this owner.", True
    except (OSError, ValueError, TypeError, KeyError):
        return {}, reason, False


def _draft_rows(draft, owners, names, cutoff):
    selections = []
    if draft[0] and draft[1] and draft[1] <= cutoff:
        for right, (player, selection) in draft[2].items():
            rnd, slot = (int(part) for part in selection.split("."))
            selections.append(dict(right=right, player=player, name=names.get(player.split(":")[-1], player),
                                   selection=selection, round=rnd, slot=slot, overall=(rnd-1)*len(owners)+slot))
    return selections


def compile_season(league, rosters, users, moves, boxes, dates, names, draft, cutoff,
                   *, prior_standings=None, prior_reason=None, playoffs=None, successor=None, regular_end=None, draft_holders=None):
    owners = _owners({"rosters": rosters})
    labels = franchise_labels(users, owners, [r["roster_id"] for r in rosters])
    year = int(league["season"])
    ordered = _transactions(moves, cutoff)
    departures = defaultdict(list)
    pick_events = defaultdict(list)
    for when, row in ordered:
        for pid, roster in (row.get("drops") or {}).items():
            departures[roster, pid].append(when)
        for pick in row.get("draft_picks") or []:
            key = (int(pick["season"]), pick["round"], pick["roster_id"])
            pick_events[key].append((when, pick["previous_owner_id"], pick["owner_id"]))
    season_boxes = {"rosters": rosters, "weeks": {str(w): list(rows.values()) for w, rows in boxes.items()}}
    # Verify a prefix of the season. A missing later scorecard cannot erase
    # the standings that were already known when an earlier trade happened.
    records = {rid: [] for rid in labels}
    for week in range(1, (regular_end if regular_end is not None else max(dates, default=0)) + 1):
        one_week = {"rosters": rosters, "weeks": {"1": season_boxes["weeks"].get(str(week), ())}}
        try:
            games = {rid: _regular_season(one_week, rid, 1)[0][0] for rid in labels}
        except ValueError:
            break
        for rid, game in games.items():
            records[rid].append(dict(game, week=week))
    trades = []
    successor_receipts = {}
    simultaneous = {key: {stamp for stamp, count in Counter(event[0] for event in events).items() if count > 1}
                    for key, events in (successor or {}).get("events", {}).items()}
    for when, row in ordered:
        if row.get("type") != "trade":
            continue
        rosters_in_receipt = row.get("roster_ids")
        if (not isinstance(rosters_in_receipt, list) or len(set(rosters_in_receipt)) < 2
                or len(set(rosters_in_receipt)) != len(rosters_in_receipt)
                or not set(rosters_in_receipt).issubset(labels)):
            raise ValueError("A trade’s participating franchises could not be verified.")
        sides = []
        for rid in row["roster_ids"]:
            # Original pick rights belong to a franchise slot, including vacant teams.
            move = (when, league["league_id"], row["transaction_id"], rid, labels, row)
            terms = _asset_price(move, names, labels)
            games = (playoffs or {}).get(str(rid), ())
            players = []
            for pid, recipient in (row.get("adds") or {}).items():
                if recipient != rid:
                    continue
                exits = departures[rid, pid]
                i = bisect_right(exits, when)
                exit_day = exits[i].date() if i < len(exits) else None
                prior_starts = prior_checked = 0
                starts = bench_points = points = missing = checked = 0
                for week, (first, last) in dates.items():
                    if regular_end is not None and week > regular_end:
                        continue
                    prior = last < when.date()
                    if not prior and (first <= when.date() or (exit_day and last >= exit_day)):
                        continue
                    if prior:
                        # What the other side actually did with this player.
                        sender = (row.get("drops") or {}).get(pid)
                        old = _score(boxes.get(week, {}).get(sender), pid)
                        if old:
                            prior_checked += 1
                            prior_starts += old[0] == "started"
                        continue
                    evidence = _score(boxes.get(week, {}).get(rid), pid)
                    if evidence is None:
                        missing += 1
                    else:
                        checked += 1
                        if evidence[0] == "started":
                            starts += 1
                            points += evidence[1]
                        else:
                            bench_points += evidence[1]
                playoff_starts = playoff_checked = 0
                for week in games:
                    first, last = dates.get(week, (None, None))
                    if first is None or first <= when.date() or (exit_day and last >= exit_day):
                        continue
                    evidence = _score(boxes.get(week, {}).get(rid), pid)
                    if evidence:
                        playoff_checked += 1
                        playoff_starts += evidence[0] == "started"
                sender = (row.get("drops") or {}).get(pid)
                players.append(dict(asset=f"sleeper:player:{pid}",
                                    sender=labels.get(sender) if sender in rosters_in_receipt and sender != rid else None,
                                    playoffStarts=playoff_starts, playoffChecked=playoff_checked, name=names.get(pid, f"Archived player {pid}"), starts=starts,
                                    points=round(points, 2), bench=round(bench_points, 2),
                                    checked=checked, missing=missing, exitDate=exit_day.isoformat() if exit_day else None,
                                    priorChecked=prior_checked, priorStarts=prior_starts if prior_checked else None))
            prior_games = [r for r in records.get(rid, ()) if dates[r["week"]][1] < when.date()]
            picks = []
            rights = []
            firsts = []
            for pick in row.get("draft_picks") or []:
                if pick["owner_id"] != rid:
                    continue
                key = (int(pick["season"]), pick["round"], pick["roster_id"])
                origin = labels.get(key[2], f"Roster {key[2]}")
                trail = [f"{origin}’s {key[0]} round {key[1]} pick."]
                holder = rid
                ambiguous = False
                verified_transfers = []
                reused = False
                package = None
                for timestamp, old, new in pick_events[key]:
                    if timestamp == when and (old, new) != (pick["previous_owner_id"], rid):
                        ambiguous = True
                        trail.append("Same-time transfers leave later ownership unresolved.")
                        break
                    if timestamp > when:
                        if old != holder:
                            ambiguous = True
                            trail.append("Later ownership is unresolved.")
                            break
                        reused |= old == rid
                        holder = new
                        trail.append(f"Moved to {labels.get(new, 'another franchise')} on {timestamp:%b %d}.")
                right = f"sleeper:pick:{key[0]}:{key[1]}:{key[2]}"
                selection = draft[2].get(right) if draft[0] and when < draft[0] and draft[1] <= cutoff else None
                if not ambiguous and not selection and successor and key[0] >= successor["year"]:
                    events = successor["events"].get(key, ())
                    next_owners = successor["owners"]
                    same_origin = owners.get(key[2]) and owners[key[2]] == next_owners.get(key[2])
                    same_holder = owners.get(holder) and owners[holder] == next_owners.get(holder)
                    if same_origin and same_holder:
                        for stamp, old, new, later in events:
                            participants = later.get("roster_ids") or []
                            if (stamp <= when or stamp in simultaneous[key] or later.get("type") != "trade"
                                    or old != holder or new not in next_owners
                                    or old not in participants or new not in participants
                                    or len(set(participants)) != len(participants)
                                    or not set(participants).issubset(successor["labels"])):
                                ambiguous = True
                                trail.append("Later ownership is unresolved.")
                                break
                            if old == rid and owners.get(rid) == next_owners.get(rid):
                                reused = True
                                if package is None:
                                    package = dict(id=later["transaction_id"], players=[
                                        names.get(pid, f"Archived player {pid}")
                                        for pid, receiver in (later.get("adds") or {}).items() if receiver == rid
                                    ])
                            receipt_id = str(later["transaction_id"])
                            if receipt_id not in successor_receipts:
                                later_labels = successor["labels"]
                                later_sides = []
                                for slot in participants:
                                    move = (stamp, successor["leagueId"], receipt_id, slot, later_labels, later)
                                    later_sides.append(dict(franchise=later_labels[slot], **_asset_price(move, names, later_labels)))
                                successor_receipts[receipt_id] = dict(id=receipt_id, season=successor["year"],
                                    completed=stamp.isoformat(), sides=later_sides)
                            verified_transfers.append(receipt_id)
                            holder = new
                            trail.append(f"Moved to {successor['labels'].get(new, 'another franchise')} on {stamp:%b %d, %Y}.")
                        if not ambiguous and key[0] == successor["year"]:
                            candidate = successor["draft"].get(right)
                            if candidate and successor["draftHolders"].get(candidate[0]) == holder:
                                selection = candidate
                if key[1] == 1:
                    firsts.append(dict(right=right, reused=reused, selected=bool(selection) and not ambiguous, package=package))
                if selection and not ambiguous:
                    pid, slot = selection
                    trail.append(f"Selected {names.get(pid.split(':')[-1], pid)} at {slot}.")
                elif key[0] > year:
                    if successor and key[0] == successor["year"]:
                        trail.append("Selection remains unverified.")
                    else:
                        trail.append(f"Still a future pick through the {successor['year'] if successor else year} archive reviewed.")
                else:
                    trail.append("Selection unresolved through this season’s archive.")
                rights.append(dict(right=right, label=trail[0].removesuffix("."), start=len(picks), length=len(trail),
                                   successorTransfers=verified_transfers))
                picks.extend(trail)
            earlier_weeks = sum(last < when.date() for w, (_, last) in dates.items()
                                if regular_end is None or w <= regular_end)
            standing = (prior_standings or {}).get(rid)
            previous = standing[1] if standing and standing[0] < when.date() else None
            sides.append(dict(roster=rid, owner=owners.get(rid), franchise=labels[rid], **terms,
                              players=players, pickTrail=picks, rights=rights, priorStanding=previous,
                              playoffGames=len(games) if playoffs is not None else None, firsts=firsts,
                              priorSeasonStillPlaying=bool(standing and not previous),
                              priorWeeks=earlier_weeks, recordWeeks=len(prior_games),
                              priorRecord=_record(prior_games) if prior_games else None))
        weeks = sorted(w for w, (first, _) in dates.items() if first > when.date() and (regular_end is None or w <= regular_end))
        trades.append(dict(id=str(row["transaction_id"]), completed=when.isoformat(), sides=sides, weeks=weeks))
    selections = _draft_rows(draft, owners, names, cutoff)
    for selection in selections:
        player = selection["player"]
        holder = (draft_holders or {}).get(player)
        if holder not in labels or not player.startswith("sleeper:player:"):
            continue
        pid = player.removeprefix("sleeper:player:")
        exits = departures.get((holder, pid), [])
        departure = next((stamp.date() for stamp in exits if stamp >= draft[0]), None)
        stint = [week for week, (first, last) in dates.items()
                 if regular_end is not None and week <= regular_end and first > draft[1].date()
                 and last < cutoff.date() and (departure is None or last < departure)]
        observed = [_score(boxes.get(w, {}).get(holder), pid) for w in stint]
        if not observed or any(score is None for score in observed):
            continue
        starts = [points for role, points in observed if role == "started"]
        selection.update(draftingFranchise=labels[holder], checkedWeeks=len(stint), originalStarts=len(starts),
                         originalStarterPoints=round(sum(starts), 2))
    return dict(season=year, successorReceipts=successor_receipts, selections=selections, family=receipt_branches(ordered, draft, draft_holders or {}, names, cutoff), trades=trades[::-1], weeks=sorted(dates), leagueId=str(league["league_id"]),
                participants=[dict(roster=rid, owner=owners.get(rid), franchise=labels[rid]) for rid in sorted(labels)],
                priorStandingReason=prior_reason, findings=owner_trade_findings(
                    trades, dates, regular_end, cutoff, successor and successor["year"],
                ))


def _successor_picks(source, active, league, state, year, moves):
    if year >= state.league.season or not any(
        int(p["season"]) > year for row in moves if row.get("type") == "trade"
        for p in row.get("draft_picks") or ()
    ):
        return None, True
    try:
        newer = _linked_league(source, active, year + 1)
        if str(newer.get("previous_league_id")) != str(league["league_id"]):
            return None, False
        lid = str(newer["league_id"])
        parts = ["rosters", "users", *(f"transactions/{w}" for w in range(1, 19))]
        with ThreadPoolExecutor(max_workers=3) as pool:
            rows = dict(zip(parts, pool.map(lambda part: source.fetch_championship_evidence(lid, part), parts)))
        if not all(isinstance(value, list) for value in rows.values()) or not rows["rosters"]:
            return None, False
        owners = _owners(rows)
        events = defaultdict(list)
        for when, row in _transactions((r for part in parts[2:] for r in rows[part]), state.as_of):
            for pick in row.get("draft_picks") or ():
                key = (int(pick["season"]), pick["round"], pick["roster_id"])
                events[key].append((when, pick["previous_owner_id"], pick["owner_id"], row))
        raw = source.fetch_rookie_draft_report(lid, year + 1)
        opened, completed, picks = exercised_picks(raw, owners) if raw else (None, None, {})
        # Stop following a draft right once the ordinary draft starts.
        for key, transfers in events.items():
            if opened and key[0] == year + 1:
                events[key] = [transfer for transfer in transfers if transfer[0] < opened]
        return dict(year=year+1, leagueId=lid, owners=owners, events=events,
                    labels=franchise_labels(rows["users"], owners, [r["roster_id"] for r in rows["rosters"]]),
                    draft=picks if completed and completed <= state.as_of else {},
                    draftHolders={f"sleeper:player:{p['player_id']}": p["roster_id"]
                                  for p in raw[2]} if picks else {}), True
    except (OSError, ValueError, TypeError, KeyError):
        return None, False


def load_results(source, active, state, year):
    league = _linked_league(source, active, year)
    lid = str(league["league_id"])
    start = (league.get("settings") or {}).get("playoff_week_start")
    assumptions = []
    if start is None:
        end = state.league.rules.fantasy_regular_season_end_week
        assumptions.append("Regular-season length uses the connected league’s current rules.")
    else:
        end = start - 1 if type(start) is int and start > 1 else None
    if type(end) is not int or not 1 <= end <= 18:
        raise ValueError("The regular-season boundary is unresolved.")
    if year == state.league.season:
        end = min(end, state.completed_through_week or 0)
    elif league.get("status") != "complete":
        raise ValueError("The historical season has no confirmed closeout.")
    try:
        rules = playoff_rules(league) if year < state.league.season else None
    except ValueError:
        rules = None
    calendar = defaultdict(list)
    for g in source.fetch_nfl_regular_season_schedule(season=year):
        week = int(g["week"])
        if 1 <= week <= (rules.round_weeks[-1] if rules else end):
            calendar[week].append(_schedule_coordinate(g)[1])
    if any(w not in calendar for w in range(1, end+1)):
        raise ValueError("The weekly dates could not be verified.")
    dates = {w: (min(ds), max(ds)) for w, ds in calendar.items() if max(ds) < state.as_of.date()}
    paths = ["rosters", "users", *(f"transactions/{w}" for w in range(1, 19)),
             *(f"matchups/{w}" for w in dates if w <= end)]
    with ThreadPoolExecutor(max_workers=3) as pool:
        result = dict(zip(paths, pool.map(lambda p: source.fetch_championship_evidence(lid, p), paths)))
    if any(not isinstance(v,list) for v in result.values()) or not result["rosters"]:
        raise ValueError("Incomplete historical roster or transaction evidence.")
    moves = [r for w in range(1,19) for r in result[f"transactions/{w}"]]
    boxes = {}
    for w in dates:
        if w > end:
            continue
        rows = result[f"matchups/{w}"]
        boxes[w] = {r["roster_id"]:r for r in rows}
        if len(boxes[w]) != len(rows):
            raise ValueError("A franchise has conflicting weekly scores.")
    playoffs = None
    playoff_ready = rules is None
    if rules and all(w in dates for w in rules.round_weeks):
        try:
            bracket = source.fetch_championship_evidence(lid, "winners_bracket")
            scores = {w: source.fetch_championship_evidence(lid, f"matchups/{w}") for w in rules.round_weeks}
            path = _path(dict(rosters=result["rosters"], bracket=bracket, weeks={
                str(w): rows for w, rows in scores.items()}), rules)
            if path and all(len({r["roster_id"] for r in rows}) == len(rows) for rows in scores.values()):
                playoffs = defaultdict(list)
                for game in path:
                    for rid in (game.left, game.right):
                        playoffs[rid].append(game.week)
                boxes.update({w: {r["roster_id"]:r for r in rows} for w, rows in scores.items()})
                playoff_ready = True
        except (OSError, ValueError, TypeError, KeyError):
            playoff_ready = False
    successor, successor_ready = _successor_picks(source, active, league, state, year, moves)
    names = {r.external_id:p.full_name for p in state.players for r in p.provider_refs if r.provider=="sleeper"}
    draft_holders = {}
    draft = (None, None, {})
    try:
        raw = source.fetch_rookie_draft_report(lid, year)
        if raw:
            draft = exercised_picks(raw, _owners(result))
            if draft[2]:
                draft_holders = {f"sleeper:player:{p['player_id']}": p["roster_id"] for p in raw[2]}
    except (OSError, ValueError, TypeError, KeyError):
        pass
    prior, reason, stable = _prior_standings(source, league, result["rosters"])
    data = compile_season(league,result["rosters"],result["users"],moves,boxes,dates,names,draft,state.as_of,
                          prior_standings=prior, prior_reason=reason, playoffs=playoffs,
                          successor=successor, regular_end=end, draft_holders=draft_holders)
    data["priorArchiveReady"] = stable and successor_ready and playoff_ready
    data["assumptions"] = assumptions
    return data


def _family_supplement(source, active, state, year, saved):
    league = _linked_league(source, active, year)
    lid = str(league["league_id"])
    if str(saved.get("leagueId")) != lid or saved.get("season") != year:
        raise ValueError("The retained season does not have a matching league identity.")
    rosters = source.fetch_championship_evidence(lid, "rosters")
    owners = _owners({"rosters": rosters})
    with ThreadPoolExecutor(max_workers=3) as pool:
        weeks = list(pool.map(lambda w: source.fetch_championship_evidence(lid, f"transactions/{w}"), range(1, 19)))
    if not all(isinstance(rows, list) for rows in weeks):
        raise ValueError("The archived transaction coverage is incomplete.")
    ordered = _transactions((r for rows in weeks for r in rows), state.as_of)
    names = {r.external_id:p.full_name for p in state.players for r in p.provider_refs if r.provider=="sleeper"}
    labels = {p["roster"]:p["franchise"] for p in saved.get("participants", []) if p.get("roster") is not None}
    receipts = {str(t["id"]):t for t in saved["trades"]}
    raw_trades = [(when,r) for when,r in ordered if r.get("type")=="trade"]
    if {str(r["transaction_id"]) for _,r in raw_trades} != set(receipts):
        raise ValueError("The transaction archive has changed since these receipts were published.")
    for when, raw in raw_trades:
        receipt = receipts[str(raw["transaction_id"])]
        sides = {s.get("roster"):s for s in receipt["sides"]}
        if set(raw.get("roster_ids") or []) != set(sides) or receipt["completed"] != when.isoformat():
            raise ValueError("The retained trade parties or dates could not be matched.")
        for slot, side in sides.items():
            terms = _asset_price((when,lid,raw["transaction_id"],slot,labels,raw),names,labels)
            if any(sorted(terms[k]) != sorted(side[k]) for k in ("incoming","outgoing")):
                raise ValueError("The transaction terms differ from the retained receipt.")
    raw = source.fetch_rookie_draft_report(lid,year)
    draft = exercised_picks(raw, owners) if raw else (None,None,{})
    holders = {f"sleeper:player:{p['player_id']}":p["roster_id"] for p in raw[2]} if draft[2] else {}
    return dict(family=receipt_branches(ordered,draft,holders,names,state.as_of),
                selections=_draft_rows(draft, owners, names, state.as_of))


def install_owner_trade_results(app, store, persistence, require_user, *, source_factory=SleeperLiveSource):
    @app.post("/api/behavioral/trade-results/{year}")
    def trade_results(year: int, state_id: str | None = None, user: str = Depends(require_user), include_family: bool = False):
        state = store.get(user).league_state
        if state_id is not None and (state is None or state.state_id != state_id):
            raise HTTPException(409, "League context changed. Reopen this season.")
        if state is None:
            raise HTTPException(409, "Connect a league to view its trades.")
        ids = [r.external_id for r in state.league.provider_refs if r.provider == "sleeper"]
        if len(ids) != 1 or not state.league.season-11 <= year <= state.league.season:
            raise HTTPException(404, "Choose a season in this league’s history.")
        key = ArtifactKey("observed_trade_results","account_league_season",
                          canonical_fingerprint(user, ids[0], year),state.state_id,"v3")
        saved = persistence.get_reusable_artifact(key) if persistence is not None else None
        if saved and (not include_family or "family" in saved.payload):
            return saved.payload
        if saved:
            supplement_key = ArtifactKey("observed_trade_family",key.scope_kind,key.scope_id,key.input_fingerprint,"v1")
            extra = persistence.get_reusable_artifact(supplement_key)
            if extra:
                return {**saved.payload, **extra.payload}
        if not _admission.acquire(blocking=False):
            raise HTTPException(429, "Another season is loading. Try again in a moment.")
        try:
            source = source_factory(timeout_seconds=5)
            if saved:
                try:
                    extra = _family_supplement(source, ids[0], state, year, saved.payload)
                except (KeyError, OSError, TypeError, ValueError):
                    return {**saved.payload, "familyUnavailable": "The full exchange family could not be verified. Showing the retained receipts."}
                extra = persistence.put_immutable_artifact(ReusableArtifactRecord(supplement_key,extra,datetime.now(UTC)))
                return {**saved.payload, **extra.payload}
            data = load_results(source, ids[0], state, year)
            if persistence is not None and data["priorArchiveReady"]:
                saved = persistence.put_immutable_artifact(ReusableArtifactRecord(key, data, datetime.now(UTC)))
                return saved.payload
            return data
        except (OSError, KeyError, TypeError, ValueError) as exc:
            message = str(exc) if type(exc) is ValueError else "The season archive could not be read."
            raise HTTPException(409, message) from exc
        finally:
            _admission.release()
