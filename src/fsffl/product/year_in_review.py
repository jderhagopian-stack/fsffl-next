"""Evidence-to-story selection for the completed-season magazine.

Pure report composition: governed scorecards enter from season_annuals. Player
points are credited only to archived starts, and roster moves only between
verified timestamps. No forecasts, external writer, or publication side effects.
"""
from collections import defaultdict
from datetime import UTC, datetime
from math import isfinite
from statistics import median


EDITORIAL_VERSION = "magazine-v5"
_ALLOWED = {"trade", "waiver", "free_agent"}


def card(kind, title, body, **proof):
    return {"kind": kind, "title": title, "body": body, **proof}


def _points(value):
    return f"{value:,.2f}"


def _number(value):
    return type(value) in (int, float) and isfinite(value)


def _closed(row):
    value = row.get("status_updated")
    if not _number(value) or value <= 0:
        return None
    try:
        return datetime.fromtimestamp(value / 1000, UTC)
    except (ValueError, OSError, OverflowError):
        return None


def _archives(season, ids, final_cutoff):
    archive = season.get("transactions")
    if not isinstance(archive, list) or not final_cutoff:
        return None
    seen = {}
    for row in archive:
        if not isinstance(row, dict):
            return None
        if row.get("status") != "complete":
            continue
        when, key = _closed(row), row.get("transaction_id")
        if not when or not isinstance(key, (str, int)) or not key:
            return None
        if when >= final_cutoff:
            continue
        if row.get("type") not in _ALLOWED | {"commissioner"}:
            continue
        for attr in ("adds", "drops"):
            field = row.get(attr) or {}
            if not isinstance(field, dict) or any(
                not isinstance(player, str) or type(rid) is not int or rid not in ids
                for player, rid in field.items()
            ):
                return None
        if key in seen and seen[key][1] != row:
            return None
        seen[key] = (when, row)
    return sorted(seen.values(), key=lambda z: (z[0], str(z[1]["transaction_id"])))


def _starter_tape(season, rid, end):
    rows = []
    for w in range(1, end+1):
        week = [r for r in season["weeks"].get(str(w), []) if r.get("roster_id") == rid]
        if len(week) != 1:
            return None
        box = week[0]
        ids, points = box.get("starters"), box.get("starters_points")
        if not isinstance(ids, list) or not isinstance(points, list) or not ids or len(ids) != len(points):
            return None
        if any(not isinstance(p, str) or not p for p in ids) or any(not _number(n) for n in points):
            return None
        if len(set(p for p in ids if p != "0")) != sum(p != "0" for p in ids):
            return None
        rows.extend((w, p, n) for p, n in zip(ids, points) if p != "0")
    return rows


def _game_card(game):
    diff = round(game["points"] - game["opposingPoints"], 2)
    verb = "beat" if diff > 0 else "fell to" if diff < 0 else "tied"
    return card("game", f"Week {game['week']} against {game['opponent']}",
                f"The team {verb} {game['opponent']} {_points(game['points'])} to "
                f"{_points(game['opposingPoints'])}.", week=game["week"], margin=diff)


def review_starter_ids(season, end):
    """Exact Sleeper IDs from complete starter boxes, including the postseason."""
    players = set()
    for rid in (row["roster_id"] for row in season["rosters"]):
        tape = _starter_tape(season, rid, end)
        if tape:
            players.update(p for _, p, _ in tape)
        # Only factual playoff starts are used later, but this union avoids
        # dropping a newly relevant archived player from the name resolver.
        for w, boxes in season.get("weeks", {}).items():
            if int(w) <= end:
                continue
            for box in boxes:
                if box.get("roster_id") == rid:
                    starters = box.get("starters")
                    if isinstance(starters, list):
                        players.update(p for p in starters if isinstance(p, str) and p not in ("0",""))
    return players


def review_player_names(source, season, end, known):
    """One cold exact-ID publisher lookup only if an archived starter is unresolved."""
    wanted = review_starter_ids(season, end)
    for row in season.get("transactions") or ():
        if isinstance(row, dict) and row.get("type") == "trade" and row.get("status") == "complete":
            for field in (row.get("adds"), row.get("drops")):
                if isinstance(field, dict):
                    wanted.update(pid for pid in field if isinstance(pid, str))
    names = {pid: name for pid, name in known.items() if isinstance(name,str) and name.strip()}
    missing = wanted - names.keys()
    if not missing:
        return names
    try:
        directory = source.fetch_nfl_player_universe()
    except (AttributeError, OSError, TypeError, ValueError, KeyError):
        return names
    if not isinstance(directory, dict):
        return names
    for pid in missing:
        row = directory.get(pid)
        if not isinstance(row, dict) or str(row.get("player_id", pid)) != pid:
            continue
        name = row.get("full_name")
        if not isinstance(name,str) or not name.strip():
            name = " ".join(part.strip() for key in ("first_name","last_name")
                            if isinstance((part := row.get(key)),str) and part.strip())
        if name.strip():
            names[pid] = name.strip()
    return names


def _pick_label(pick, labels):
    if not isinstance(pick, dict):
        return None
    origin, seller, buyer = (pick.get(key) for key in ("roster_id", "previous_owner_id", "owner_id"))
    year, round_ = pick.get("season"), pick.get("round")
    if (any(type(rid) is not int or rid not in labels for rid in (origin, seller, buyer))
            or seller == buyer or not str(year).isascii() or not str(year).isdigit()
            or len(str(year)) != 4 or type(round_) is not int or not 1 <= round_ <= 99):
        return None
    return (seller, buyer, f"{year} Round {round_} pick ({labels[origin]})")


def _replacement(season, rid, pid, weeks, end, eligible, names):
    """An observed vacancy, not a counterfactual: match by slot and retained starters.

    Where multiple identical slots exist, the other starters from the last
    pre-move lineup must still be present in that group. Never assume another
    player is a replacement just because his index changed.
    """
    if not season or not weeks:
        return None
    slots = (season.get("league") or {}).get("roster_positions")
    if not isinstance(slots, list) or any(not isinstance(x, str) for x in slots):
        return None
    slots = [slot for slot in slots if slot not in {"BN", "BENCH", "IR", "TAXI", "RESERVE"}]

    def box(week):
        rows = [x for x in season["weeks"].get(str(week), []) if x.get("roster_id") == rid]
        if len(rows) != 1:
            return None
        ids, pts = rows[0].get("starters"), rows[0].get("starters_points")
        if not isinstance(ids, list) or not isinstance(pts, list) or len(ids) != len(slots) or len(pts) != len(slots):
            return None
        return ids, pts

    first = min(eligible, default=end+1)
    # Compare against the last observed start before the move, not another
    # unverified lineup, and don't infer a role from distant evidence.
    for w in range(first-1, max(0, first-4), -1):
        prior = box(w)
        if prior and pid in prior[0]:
            break
    else:
        return None
    role = slots[prior[0].index(pid)]
    group = [i for i, tag in enumerate(slots) if tag == role]
    peers = {prior[0][i] for i in group} - {pid}
    if "0" in peers or len(peers) != len(group)-1:
        return None
    fill = defaultdict(list)
    for w, other_pts in weeks:
        current = box(w)
        if not current or pid in current[0]:
            continue
        ids, points = current
        group_ids = {ids[i] for i in group}
        newcomers = group_ids - peers
        if not peers <= group_ids or len(newcomers) != 1:
            continue
        new = newcomers.pop()
        if new not in names:
            continue
        value = points[ids.index(new)]
        if _number(value):
            fill[new].append((w, value, other_pts))
    matched = sorted(w for rows in fill.values() for w, _, _ in rows)
    if not matched:
        return None
    return dict(slot=role, weeks=matched,
                players=[dict(name=names[p], points=round(sum(r[1] for r in rows),2),
                              weeks=[r[0] for r in rows])
                         for p,rows in sorted(fill.items(),key=lambda entry:entry[1][0][0])],
                points=round(sum(r[1] for rows in fill.values() for r in rows),2),
                outgoingPoints=round(sum(r[2] for rows in fill.values() for r in rows),2))


def _decision_candidates(archive, starts, kickoffs, names, labels, season=None, end=0):
    hits, outgoing, all_ends = defaultdict(list), defaultdict(list), defaultdict(list)
    for closed, row in archive or ():
        for pid, owner in (row.get("drops") or {}).items():
            all_ends[owner, pid].append(closed)

    for closed, row in archive or ():
        method = row["type"]
        if method not in _ALLOWED:
            continue
        adds, drops = row.get("adds") or {}, row.get("drops") or {}
        stint = {}
        for pid, rid in adds.items():
            if rid not in starts or starts[rid] is None or pid not in names:
                continue
            depart = next((at for at in all_ends[rid,pid] if at > closed), None)
            got = [(w, p) for w, player, p in starts[rid] if player == pid
                   and w in kickoffs and w+1 in kickoffs and closed < kickoffs[w]
                   and (depart is None or depart > kickoffs[w+1])]
            if not got:
                continue
            stint[pid] = got
            if method != "trade":
                name, pts = names[pid], round(sum(p for _, p in got), 2)
                title = (f"The waiver claim that found {name}" if method == "waiver"
                         else f"{name} turned a pickup into starts")
                body = (f"{name} scored {_points(pts)} points in {len(got)} "
                        f"regular-season starts after joining on {closed.date().isoformat()}.")
                hits[rid].append(card(method, title, body, points=pts, starts=len(got), player=name,
                                      receipt=str(row["transaction_id"]), date=closed.date().isoformat()))
        if method != "trade":
            continue
        raw_picks, budget = row.get("draft_picks") or [], row.get("waiver_budget") or []
        if not isinstance(raw_picks, list) or not isinstance(budget, list):
            continue
        picks = [_pick_label(p, labels) for p in raw_picks]
        if any(p is None for p in picks):
            continue
        picks = list(dict.fromkeys(picks))
        transfers = []
        for move in budget:
            if not isinstance(move, dict):
                break
            seller, buyer, amount = (move.get(key) for key in ("sender", "receiver", "amount"))
            if (type(seller) is not int or type(buyer) is not int or seller not in labels
                    or buyer not in labels or seller == buyer or type(amount) is not int or amount <= 0):
                break
            transfers.append((seller, buyer, f"${amount} waiver budget"))
        else:
            picks.extend(transfers)
        if len(transfers) != len(budget):
            continue
        incoming, sent = defaultdict(list), defaultdict(list)
        for pid in sorted(set(adds) | set(drops), key=lambda p:(names.get(p, ""), p)):
            if pid in adds and adds.get(pid) == drops.get(pid):
                continue
            if pid in adds:
                incoming[adds[pid]].append(names.get(pid, "Unidentified player"))
            if pid in drops:
                sent[drops[pid]].append(names.get(pid, "Unidentified player"))
        for seller,buyer,label in picks:
            incoming[buyer].append(label)
            sent[seller].append(label)
        for rid in sorted(incoming.keys() | sent.keys()):
            if rid not in labels:
                continue
            own = [pid for pid in stint if adds[pid] == rid]
            left = [pid for pid in stint if drops.get(pid) == rid and adds[pid] != rid
                    and sum(pts for _,pts in stint[pid]) > 0]
            scored = round(sum(pts for pid in own for _,pts in stint[pid]), 2)
            lost = round(sum(pts for pid in left for _,pts in stint[pid]),2)
            if not own and not left:
                continue
            received, traded = incoming[rid], sent[rid]
            body = ""
            if received:
                body += "Received " + "; ".join(received) + ". "
            if traded:
                body += "Sent " + "; ".join(traded) + ". "
            impact = ""
            if own:
                impact += (f"{_points(scored)} points in the starting lineup from "
                           f"{'the new arrivals' if len(own)>1 else names[own[0]]}. ")
            if left:
                by_team = defaultdict(list)
                for pid in left:
                    by_team[labels[adds[pid]]].append(pid)
                sentences = []
                for destination, pids in by_team.items():
                    people = ", ".join(names[p] for p in pids)
                    total = sum(pts for p in pids for _, pts in stint[p])
                    sentences.append(f"{people} {'combined for' if len(pids)>1 else 'scored'} {_points(total)} for {destination}")
                impact += "After the trade, " + "; ".join(sentences) + ". "
            replacements = []
            if starts.get(rid) is not None:
                current = [w for w in range(1,end+1) if w in kickoffs and w+1 in kickoffs and closed < kickoffs[w]]
                for pid in left:
                    match = _replacement(season, rid, pid, stint[pid], end, current, names)
                    if not match:
                        continue
                    # Do not attribute one slot to multiple departing players in a deal.
                    if any(old["slot"] == match["slot"] and set(old["weeks"]) & set(match["weeks"]) for old in replacements):
                        continue
                    replacements.append(dict(match, departed=names[pid]))
            for match in replacements:
                players = match["players"]
                selected = ", ".join(str(w) for w in match["weeks"])
                coord = f"{'Week' if len(match['weeks'])==1 else 'Weeks'} {selected}"
                slot = "Superflex" if match["slot"] in {"SUPER_FLEX","SUPERFLEX"} else match["slot"]
                departed = match["departed"]
                if len(players) == 1:
                    fill = f"{players[0]['name']} scored {_points(match['points'])} at {slot}"
                else:
                    people = ", ".join(p["name"] for p in players)
                    fill = f"{people} combined for {_points(match['points'])} at {slot}"
                impact += f"In {coord}, {fill}; {departed} scored {_points(match['outgoingPoints'])}. "
            body += impact
            bought = ", ".join(names[p] for p in sorted(own,key=lambda p:-sum(n for _,n in stint[p])))
            sold = ", ".join(names[p] for p in sorted(left,key=lambda p:-sum(n for _,n in stint[p])))
            receipt=str(row["transaction_id"])
            proof=dict(receipt=receipt, date=closed.date().isoformat(), received=received, sent=traded,
                       outgoingPoints=lost, incomingPoints=scored, replacements=replacements, impact=impact.strip())
            if own:
                hits[rid].append(card("trade", bought + (" delivered" if len(own)>1 else " reached the lineup"),
                                      body.strip(), points=scored, leadPlayer=names[max(own,key=lambda p:(sum(n for _,n in stint[p]),p))], playersStarted=len(own), starts=sum(len(stint[p]) for p in own), **proof))
            if left:
                outgoing[rid].append(card("cost", f"Life after {sold}", body.strip(), points=lost, **proof))
    return hits, outgoing


def _playoff_cards(path, teams):
    """Use only the score-verified championship path; no consolation fixtures."""
    ranked = {t["id"]: t for t in teams}
    events = defaultdict(list)
    for index, g in enumerate(path):
        winner, loser = ranked.get(g.winner), ranked.get(g.loser)
        if not winner or not loser:
            continue
        last = index == len(path)-1
        w_record = winner["wins"] + .5*winner["ties"]
        l_record = loser["wins"] + .5*loser["ties"]
        upset = l_record-w_record
        score = f"{_points(max(g.left_points,g.right_points))} to {_points(min(g.left_points,g.right_points))}"
        win = card("playoff_consequence", f"{winner['name']} {'won the title' if last else 'advanced'}",
                   f"{winner['name']} beat {loser['name']} {score} in Week {g.week}."
                   + (f" {loser['name']} had the better regular-season record ({loser['record']} to {winner['record']})." if upset>0 else ""),
                   week=g.week, playoff=True, won=True, final=last, margin=round(abs(g.left_points-g.right_points), 2))
        loss = card("playoff_consequence", f"{loser['name']}’s playoff run ended",
                    f"{winner['name']} beat {loser['name']} {score} in Week {g.week}"
                    + (" to win the title." if last else " and advanced."),
                    week=g.week, playoff=True, won=False, final=last, margin=round(abs(g.left_points-g.right_points), 2))
        # Spotlight a notable upset before a higher-scoring rubber score;
        # everyone on the official bracket still gets a real consequence.
        events[g.winner].append(((3 if upset>=2 else 2 if last else 1, upset, g.week), win))
        events[g.loser].append(((2 if last else 1,0,g.week), loss))
    return {tid:max(items,key=lambda z:z[0])[1] for tid,items in events.items()}


def _move_cover(archive, raw, path, teams, names, kickoffs):
    """Find sustained, high-leverage playoff scoring from a dated move."""
    if not archive or not path:
        return None
    labels={int(team["id"]):team["name"] for team in teams}
    starts={}
    windows=defaultdict(list)
    for at,row in archive:
        for pid,rid in (row.get("drops") or {}).items():
            windows[rid,pid].append(at)
    for game in path:
        if game.week not in kickoffs:
            continue
        for r in (int(game.left),int(game.right)):
            box=next((x for x in raw["weeks"].get(str(game.week),[]) if x.get("roster_id")==r),None)
            if not box:
                continue
            ids,pts=box.get("starters"),box.get("starters_points")
            if not isinstance(ids,list) or not isinstance(pts,list) or len(ids)!=len(pts):
                continue
            score=game.left_points if int(game.left)==r else game.right_points
            for pid,value in zip(ids,pts):
                if isinstance(pid,str) and ids.count(pid)==1 and _number(value) and value>0:
                    starts.setdefault((r,pid),[]).append((game.week,value,score,r==int(game.winner)))
    # Require the archive to precede at least two meaningful winning rounds.
    # Points are contribution, not an estimate of what the team would score
    # without the trade. Do not count the same player twice across stints.
    candidates=[]
    for at,row in archive:
        if row.get("type") not in _ALLOWED or not kickoffs.get(1) or at < kickoffs[1]:
            continue
        for pid,r in (row.get("adds") or {}).items():
            if pid not in names or r not in labels:
                continue
            depart=next((x for x in windows[r,pid] if x>at),None)
            games=[q for q in starts.get((r,pid),[]) if q[3] and at<kickoffs[q[0]]
                   and (depart is None or (q[0]+1 in kickoffs and depart>kickoffs[q[0]+1]))]
            if len(games)<2:
                continue
            cat="trade" if row["type"]=="trade" else "pickup"
            total=round(sum(q[1] for q in games),2)
            combined=sum(q[2] for q in games)
            biggest=max(games,key=lambda q:q[1])
            if combined<=0 or total<40 or total/combined<.15 or biggest[2]<=0 or biggest[1]/biggest[2]<.22:
                continue
            candidates.append((total,biggest[1]/biggest[2],str(row["transaction_id"]),r,pid,cat,at,games,biggest))
    if not candidates:
        return None
    total,_,receipt,r,pid,cat,at,games,biggest=max(candidates,key=lambda z:z[:4])
    name,team=names[pid],labels[r]
    return card("move_led", f"The {cat} that showed up in the playoffs",
                f"{team} brought in {name} on {at.date().isoformat()}. {name} scored {_points(total)} "
                f"across {len(games)} playoff wins, including {_points(biggest[1])} in Week {biggest[0]}.",
                receipt=receipt,week=biggest[0],team=team,points=total)


def _franchise_hardware(tape, names, end, mvp):
    """Use repeatable regular-season performance, never missing starts as points."""
    if not tape:
        return []
    early, late, all_starts = (defaultdict(list) for _ in range(3))
    midpoint = end // 2
    min_half = max(2, (midpoint + 2) // 3)
    for week, player, pts in tape:
        if player not in names:
            continue
        all_starts[player].append((week, pts))
        (early if week <= midpoint else late)[player].append(pts)
    changes = {}
    for player in early.keys() & late.keys():
        if min(len(early[player]), len(late[player])) < min_half:
            continue
        before = round(sum(early[player]) / len(early[player]), 2)
        after = round(sum(late[player]) / len(late[player]), 2)
        changes[player] = (round(after-before, 2), before, after)
    awards = []
    for key, label, direction in (("breakout","Biggest Breakout",1), ("bust","Biggest Drop-Off",-1)):
        eligible = (p for p, (delta, before, _) in changes.items()
                    if delta * direction >= max(3, abs(before)*.22))
        player = max(eligible, key=lambda p:(direction*changes[p][0],
                                             direction*changes[p][2],p), default=None)
        if player is None:
            continue
        delta, before, after = changes[player]
        awards.append(dict(kind=key,label=label,player=names[player],delta=delta,
                           before=before,after=after, starts=len(all_starts[player]),
                           firstStarts=len(early[player]), secondStarts=len(late[player]),
                           detail=f"{_points(before)} → {_points(after)} pts/start, first to second half"))
    used = {a["player"] for a in awards} | ({mvp["name"]} if mvp else set())
    peak = max(((pts,w,p) for p, rows in all_starts.items() if names[p] not in used for w,pts in rows),
               default=None)
    if peak and peak[0] > 0:
        pts,w,p = peak
        awards.append(dict(kind="peak",label="Biggest Sunday",player=names[p],week=w,points=pts,
                           detail=f"{_points(pts)} points in Week {w}, highest other single start"))
        used.add(names[p])
    if len(awards)<3:
        reliable = []
        for p,rows in all_starts.items():
            if names[p] in used or len(rows)<max(3,(end+1)//2):
                continue
            typical = median([pts for _,pts in rows])
            # Floor measured relative to a player's own scoring, not to position.
            floor = sorted(pts for _,pts in rows)[(len(rows)-1)//4]
            if typical >= 5 and floor > 0:
                reliable.append((floor/typical,floor,len(rows),p))
        if reliable:
            _,floor,n,p=max(reliable)
            awards.append(dict(kind="steady",label="Steady Hand",player=names[p],points=floor,
                               detail=f"At least {_points(floor)} points in most of {n} starts"))
    return awards


def _offseason_desk(team, games, first_half, second_half, own_gap, playoff, bestmove, costly, awards, near, rank):
    """Score several different decisions and bring a real receipt into the question."""
    options = []
    def add(score, kind, question, why):
        options.append((score,kind,question,why))
    record = team["record"]
    if near:
        diff = round(near["opposingPoints"] - near["points"], 2)
        tight = sum(0 < round(g["opposingPoints"]-g["points"],2) <= 6 for g in games)
        if tight >= 2:
            add(42+7*tight, "close",
                (f"Can {team['name']} stop leaving close games on the table?" if tight>=3 else
                 f"Where does {team['name']} find {_points(diff)} more points on a tight Sunday?"),
                f"{team['name']} lost {tight} games by six points or fewer. The closest was "
                f"{_points(diff)} against {near['opponent']} in Week {near['week']}.")
    actual=team["wins"]+.5*team["ties"]
    if abs(own_gap) >= 1 and not (playoff and playoff["won"]):
        if own_gap > 0:
            question = ("Where does the runner-up need another reliable starter?"
                        if playoff and playoff["final"] else
                        f"Can a {record} lineup keep winning without scoring more?" if team["wins"]>len(games)/2 else
                        f"What needs to change for a {record} team whose scoring lagged behind?")
            add(39+10*own_gap, "schedule", question,
                f"{team['name']} {'reached the final after going' if playoff and playoff['final'] else 'finished'} {record}, but its weekly scores were worth only "
                f"{_points(team['allPlay'])} wins against the full field.")
        else:
            add(39+10*abs(own_gap), "schedule",
                (f"How much of a {record} team is worth keeping?" if team["wins"]<=2 else
                 f"Which parts of the {record} roster are better than the record?"),
                f"{team['name']} finished {record}. On the same weekly scores against every opponent, "
                f"it earned the equivalent of {_points(team['allPlay'])} wins rather than {_points(actual)}.")
    swing=second_half-first_half
    if abs(swing)>=10:
        late_weeks=[g for g in games if g["week"]>len(games)//2]
        late_record=sum(g["won"] for g in late_weeks)
        add(36+abs(swing), "split",
            ((f"How does a {late_record}-win finish become the norm?" if late_record>len(late_weeks)/2 else
              f"Why didn’t the {_points(second_half)}-point pace buy more wins?") if swing>0 else
             f"Where does the lineup make up the {_points(abs(swing))} points a week it lost?"),
            f"{team['name']} went from {_points(first_half)} to {_points(second_half)} points per week "
            f"and won {late_record} of its final {len(late_weeks)} regular-season games.")
    for award in awards:
        p=award["player"]
        if award["kind"] not in {"breakout","bust"}:
            continue
        established = award["starts"] >= (len(games)+1)//2
        why = (f"{p} averaged {_points(award['before'])} in {award['firstStarts']} first-half starts "
               f"and {_points(award['after'])} in {award['secondStarts']} second-half starts.")
        if award["kind"]=="breakout":
            if not established:
                question = f"Is {p} ready for a regular lineup spot?"
            elif rank > max(4, (len(games)+1)//2) and not playoff:
                question = f"Who’s worth keeping alongside {p}?"
                why += f" The climb didn't stop {team['name']} from finishing {record}."
            else:
                question = f"Who can take the pressure off {p}?"
        else:
            question = (f"Can {team['name']} afford to count on {p} every week?" if established else
                        f"Should {p} open next year in the lineup or on the bench?")
        add(30+2.1*abs(award["delta"]), award["kind"], question, why)
    for move in (costly, bestmove):
        if not move:
            continue
        for match in move.get("replacements", []):
            delta = round(match["points"]-match["outgoingPoints"],2)
            count=len(match["weeks"])
            if count<2 or delta>=0:
                continue
            p=match["departed"]
            slot="Superflex" if match["slot"] in {"SUPERFLEX","SUPER_FLEX"} else match["slot"]
            add(46+min(15,2*count)+min(16,abs(delta)*.65), "vacancy",
                f"Who fills the {slot} spot after trading {p}?",
                f"Over {count} matched weeks, the spot produced {_points(match['points'])} points; "
                f"{p} scored {_points(match['outgoingPoints'])} for his new team. "
                + (f"The return included {move['received'][0]}." if move.get("received") else ""))
    if bestmove and bestmove.get("kind")=="trade" and bestmove.get("leadPlayer"):
        p=bestmove["leadPlayer"]
        points,starts=bestmove["points"],bestmove["starts"]
        why=(f"The arrivals combined for {_points(points)} points across {starts} lineup starts."
             if bestmove["playersStarted"]>1 else f"{p} scored {_points(points)} points in {starts} starts after the trade.")
        firsts=sum(" Round 1 pick" in a for a in bestmove.get("sent",()))
        if firsts:
            why += f" The cost included {firsts} first-round {'pick' if firsts==1 else 'picks'}."
            question=f"Where does the next upgrade come from after paying for {p}?"
        elif bestmove["playersStarted"]>1:
            question=f"Which part of the deal for {p} can carry over into next season?"
        elif rank <= 3:
            question=f"What’s the succession plan behind the production {p} brought in?"
        else:
            question=f"Is {p} a piece to keep or a move to build on?"
        if playoff and playoff["won"] and playoff["final"]:
            question=f"Can {p} carry that much of the lineup again?"
            add(61, "title_window", question, why)
        elif playoff and playoff["won"]:
            add(53+min(15,points/30), "trade", question, why)
        else:
            add(41+min(14,points/25), "trade", question, why)
    if playoff and not playoff["won"] and not playoff["final"] and playoff["margin"] <= 6:
        add(49, "playoffs", f"How much do you change after a {_points(playoff['margin'])}-point playoff loss?", playoff["body"])
    peak=team["best"]
    add(12,"peak",f"What would make Week {peak['week']} less of an outlier for {team['name']}?",
        f"The lineup scored {_points(peak['points'])} against {peak['opponent']} that week. "
        f"Over the full regular season it ranked No. {rank} in scoring.")
    return options


def _pick_offseason_question(candidates, used_families):
    """Select the strongest team evidence; use league-wide variety only on ties."""
    return max(candidates, key=lambda q: (q[0], -used_families.get(q[1], 0), q[1]))


def compose_review(issue, season, games_by_team, names, kickoffs, *, path=()):
    """Build a versioned view model; absent evidence removes only its story."""
    end = issue["weeks"]
    teams = issue["teams"]
    ids = {int(t["id"]) for t in teams}
    if len(ids) < 2:
        raise ValueError("At least two verified franchises are needed.")
    starts = {r: _starter_tape(season,r,end) for r in ids}
    archive = _archives(season, ids, kickoffs.get(issue["final"]["week"]) if issue["final"] else None)
    playoff = _playoff_cards(path, teams)
    move_cover = _move_cover(archive, season, path, teams, names, kickoffs)
    moves, outgoing = _decision_candidates(archive, starts, kickoffs, names, {int(t["id"]):t["name"] for t in teams}, season, end)
    tied_front = [t for t in teams if abs(t["points"]-teams[0]["points"]) <= 0.01]
    swing = max(teams, key=lambda t: (abs(t["wins"] + .5*t["ties"] - t["allPlay"]), t["points"]))
    gap = round(swing["wins"]+.5*swing["ties"]-swing["allPlay"], 2)
    close = issue.get("closest")
    high = max(teams, key=lambda t:t["best"]["points"])
    # Cover and feature have different jobs. Rank evidence, then let each
    # family bring its own headline and explanation rather than switching
    # the team name in a fixed champion-first slot.
    tight = sorted((g["week"], t["name"], g["opponent"]) for t in teams
                   for g in games_by_team[t["id"]]
                   if close and g["won"] and round(g["points"]-g["opposingPoints"],2)==close["margin"])
    paired_finish = len(tight)>=2 and len({name for _,winner,loser in tight[:2] for name in (winner,loser)})>=3
    if move_cover and not (close and close["margin"]<=.05 and paired_finish):
        cover = move_cover
    elif close and close["margin"] <= .05 and (paired_finish or abs(gap) < max(1.5, end*.23)):
        if len(tight) >= 2:
            w1,t1,o1=tight[0]
            w2,t2,o2=tight[1]
            cover = card("thin_margin", "Two Sundays, down to the hundredths",
                         f"{t1} edged {o1} in Week {w1}. {t2} edged {o2} in Week {w2}. "
                         f"Both games were decided by {_points(close['margin'])} points.", weeks=[w1,w2])
        else:
            cover = card("thin_margin", "The hundredths that decided a Sunday",
                         f"{close['team']} and {close['opponent']} were separated by just "
                         f"{_points(close['margin'])} in Week {close['week']}. The standings only record the win.",
                         week=close["week"])
    elif abs(gap) >= max(1.5, end*.16):
        cover = card("schedule_gap", "One season, two standings",
                     f"{swing['name']} finished {swing['record']}. Its scores were worth "
                     f"{_points(swing['allPlay'])} wins against the entire field, a gap of "
                     f"{_points(abs(gap))}. What did the standings leave out?")
    elif len(tied_front) > 1:
        cover = card("tied_scoring", "Nobody had the scoring crown to themselves",
                     f"{len(tied_front)} teams finished within a hundredth of the top total. "
                     f"The lead was {_points(teams[0]['points'])} points.")
    elif teams[0]["points"] - teams[1]["points"] >= max(1, abs(teams[1]["points"])*.12):
        lead = round(teams[0]["points"] - teams[1]["points"],2)
        cover = card("scoring_breakaway", "The team that pulled away",
                     f"{teams[0]['name']} scored {_points(lead)} more than its closest scoring rival, "
                     f"{teams[1]['name']}. The weekly race shows how that lead took shape.")
    else:
        cover = card("scoring_race", "A season with little room to breathe",
                     f"Just {_points(teams[0]['points'] - teams[1]['points'])} points separated "
                     f"{teams[0]['name']} and {teams[1]['name']} at the top of the scoring board.")

    moments = [card("league_high", f"{high['name']} set the weekly high",
                    f"{_points(high['best']['points'])} points against {high['best']['opponent']}.",
                    week=high["best"]["week"])]
    if close:
        moments.append(card("closest_game", "The thinnest margin",
                            f"{close['team']} edged {close['opponent']} "
                            f"{_points(close['points'])} to {_points(close['opposingPoints'])}.",
                            week=close["week"]))
    used_weeks={m["week"] for m in moments}
    big_losses=[(g["points"], g["week"], t["name"],g) for t in teams
                for g in games_by_team[t["id"]]
                if not g["won"] and not g["tied"] and g["week"] not in used_weeks]
    if big_losses:
        _,_,title,result=max(big_losses,key=lambda v:(v[0],-v[1],v[2]))
        moments.append(card("big_loss", f"A big score wasn't enough for {title}",
                            f"{_points(result['points'])} points still lost to {result['opponent']}, "
                            f"who scored {_points(result['opposingPoints'])}.", week=result["week"]))
        used_weeks.add(result["week"])
    rebounds=[(round(t["weekly"][i]-t["weekly"][i-1],2), i+1,t["name"],t["weekly"][i-1],t["weekly"][i])
              for t in teams for i in range(1,end) if i+1 not in used_weeks]
    if rebounds:
        rise,week,team,before,after=max(rebounds,key=lambda v:(v[0],-v[1],v[2]))
        if rise >= max(15,after*.15):
            moments.append(card("bounceback", f"{team} answered a quiet week",
                                f"The lineup went from {_points(before)} to {_points(after)}, "
                                f"the largest week-to-week scoring lift outside the other featured Sundays.",
                                week=week))
    moments.sort(key=lambda m: m["week"])
    maxmove = max([(m["points"],m["starts"],r,m) for r,v in moves.items() for m in v
                    if m["receipt"] != cover.get("receipt")],
                  default=None,key=lambda z:(z[0],z[1],z[2],z[3]["receipt"]))
    if cover["kind"] == "move_led":
        feature=card("field_reaction", "What else was happening around the league",
                     f"{high['name']} posted the regular-season high of {_points(high['best']['points'])} in Week {high['best']['week']}. "
                     f"{swing['name']} had the largest gap between real and schedule-neutral wins ({_points(abs(gap))}).")
    elif move_cover:
        feature=dict(move_cover, kind="roster_desk")
    elif maxmove and maxmove[0] > 0:
        _,_,rid,story=maxmove
        owner=next(t["name"] for t in teams if int(t["id"]) == rid)
        feature=card("roster_desk", f"A move that reached {owner}’s lineup",
                     story["body"], receipt=story["receipt"])
    elif cover["kind"] == "schedule_gap":
        other=max((t for t in teams if t is not swing),key=lambda t:t["allPlay"]-t["wins"]-.5*t["ties"])
        feature=card("other_side", "The other side of the standings",
                     f"{other['name']} finished {other['record']} with {_points(other['points'])} points. "
                     f"Its weekly scores were worth {_points(other['allPlay'])} neutral wins. "
                     "That comparison changes the picture without replaying the schedule.")
    else:
        feature=card("records", "Which results did the schedule magnify?",
                     f"{swing['name']} had the widest gap between its record and schedule-neutral wins: "
                     f"{_points(abs(gap))}. Neutral wins count each week against every other team.")
    profiles = {}
    rank = {t["id"]:i+1 for i,t in enumerate(teams)}
    used_questions=defaultdict(int)
    for team in teams:
        tid=team["id"]
        rid=int(tid)
        games=games_by_team[tid]
        losses=[g for g in games if not g["won"] and not g["tied"]]
        near=min(losses, key=lambda g:round(g["opposingPoints"]-g["points"],2),default=None)
        mid=len(games)//2
        early=sum(team["weekly"][:mid])/max(mid,1)
        late=sum(team["weekly"][mid:])/max(len(games)-mid,1)
        own_gap=team["wins"] + .5*team["ties"] - team["allPlay"]
        late_games=games[mid:]
        late_wins=sum(g["won"] for g in late_games)
        total_gap = round(late-early,2)
        # Pair each headline with a consequence that belongs to this franchise.
        if rank[tid] == 1 and total_gap < -12:
            headline,right=("The fastest team out of the gate",
                f"{team['name']} averaged {_points(early)} early and {_points(late)} late. Even after that drop, nobody finished with more regular-season points.")
        elif total_gap >= 12 and len(games)>=4:
            headline,right=(f"{_points(total_gap)} more points a week",
                f"The second half brought {_points(late)} points per week and {late_wins} wins in {len(late_games)} games.")
        elif total_gap <= -12 and len(games)>=4:
            headline,right=(f"From {_points(early)} a week to {_points(late)}",
                f"The scoring drop came in a closing stretch with {late_wins} wins in {len(late_games)} games. The team finished {team['record']}.")
        elif own_gap <= -1:
            headline,right=(f"Better than {team['record']} on Sundays",
                f"Against the full field, those weekly scores would have been worth {_points(team['allPlay'])} wins.")
        elif rank[tid] <= 2:
            headline,right=(f"No. {rank[tid]} in scoring, {team['record']} on the board",
                f"The best Sunday came against {team['best']['opponent']}: {_points(team['best']['points'])} points in Week {team['best']['week']}.")
        elif own_gap >= 1:
            headline,right=(f"{team['wins']} wins on the board",
                f"The same Sundays were worth {_points(team['allPlay'])} wins against the whole field. The standings were kinder.")
        elif near and round(near["opposingPoints"]-near["points"],2)<=6:
            headline,right=(f"{_points(round(near['opposingPoints']-near['points'],2))} points the other way",
                f"The closest loss was Week {near['week']}, {_points(near['opposingPoints'])} to {_points(near['points'])}. The club finished {team['record']}.")
        else:
            best=team["best"]
            headline,right=(f"Week {best['week']} showed the ceiling",
                f"{_points(best['points'])} points against {best['opponent']} was the high for a team that finished No. {rank[tid]} in scoring.")
        bestmove=max((m for m in moves[rid] if m["points"]>0),key=lambda m:(m["points"],m["starts"],m["date"],m["receipt"]),default=None)
        desk=[dict(bestmove, label="Best lineup payoff")] if bestmove else []
        costly=max((m for m in outgoing[rid] if not bestmove or m["receipt"] != bestmove["receipt"]),
                   key=lambda m:(m["points"],m["receipt"]),default=None)
        if costly and costly["points"] >= 30:
            desk.append(dict(costly, label="The trade-off"))
        elif len(games) >= 4 and early-late >= 12 and rank[tid] > 2:
            desk.append(dict(card("fade","The second half lost ground",
                                  f"The average fell {_points(early-late)} points after the opening stretch."),
                             label="What went wrong"))
        if near:
            missing=round(near["opposingPoints"]-near["points"],2)
            if missing <= max(5, team["best"]["points"]*.07):
                label,hed="The one that got away",f"{_points(missing)} points from a win over {near['opponent']}"
            elif len(losses)==1:
                label,hed="The one loss",f"Only {near['opponent']} got them"
            else:
                label,hed="The margin to close",f"Even the closest loss took {_points(missing)} points"
            desk.append(dict(card("near_miss",hed,
                                  f"{near['opponent']} won {_points(near['opposingPoints'])} to "
                                  f"{_points(near['points'])} in Week {near['week']}.",
                                  week=near["week"]),
                             label=label))
        if not desk:
            desk.append(dict(_game_card(team["best"]),label="The week to keep"))
        mvps=defaultdict(lambda:[0,0])
        for _,player,n in starts[rid] or ():
            mvps[player][0]+=n
            mvps[player][1]+=1
        mvp=None
        if mvps:
            pid=max(mvps,key=lambda p:(round(mvps[p][0],2),mvps[p][1],p))
            if pid in names:
                mvp=dict(name=names[pid],points=round(mvps[pid][0],2),starts=mvps[pid][1])
        awards = _franchise_hardware(starts[rid], names, end, mvp)
        candidates = _offseason_desk(team, games, early, late, own_gap, playoff.get(tid),
                                     bestmove, costly, awards, near, rank[tid])
        _, family, question, why = _pick_offseason_question(candidates, used_questions)
        used_questions[family] += 1
        featured_weeks={entry.get("week") for entry in desk}
        alternatives=[g for g in games if g["week"] not in featured_weeks]
        chosen=max(alternatives,key=lambda g:g["points"],default=team["best"])
        profiles[tid]=dict(headline=headline,standfirst=right,
                           halfSplits=[round(early,2),round(late,2)] if mid else None,definingGame=playoff.get(tid) or _game_card(chosen),desk=desk,mvp=mvp,awards=awards,question=question,questionWhy=why,questionKind=family)
    spotlight = [
        dict(label="Scoring leader", team=teams[0]["name"], value=_points(teams[0]["points"]), detail="regular-season points"),
        dict(label="Biggest Sunday", team=high["name"], value=_points(high["best"]["points"]), detail=f"Week {high['best']['week']}"),
    ]
    if close and cover["kind"] != "thin_margin":
        spotlight.append(dict(label="Closest game", team=f"{close['team']} vs. {close['opponent']}",
                              value=_points(close["margin"]), detail=f"points · Week {close['week']}"))
    if close and cover["kind"] == "thin_margin":
        spotlight.append(dict(label="Biggest record gap", team=swing["name"],
                              value=_points(abs(gap)), detail="actual vs. neutral wins"))
    weekly_top = defaultdict(int)
    for week in range(end):
        high_week=max(t["weekly"][week] for t in teams)
        leaders=[t for t in teams if t["weekly"][week]==high_week]
        if len(leaders)==1:
            weekly_top[leaders[0]["name"]]+=1
    top_count=max(weekly_top.values(),default=0)
    scoring_regulars=sorted(name for name,count in weekly_top.items() if count==top_count)
    league_peak=max(range(end),key=lambda w:sum(t["weekly"][w] for t in teams))
    league_total=sum(t["weekly"][league_peak] for t in teams)
    ledger=[dict(label="The league’s loudest week", title=f"Week {league_peak+1}",
                 detail=f"{_points(league_total)} combined points, the highest regular-season total.")]
    a,b=min(zip(teams,teams[1:]),key=lambda ab:abs(ab[0]["points"]-ab[1]["points"]))
    ledger.append(dict(label="The closest scoring neighbors",title=f"{a['name']} & {b['name']}",
                       detail=f"{_points(abs(a['points']-b['points']))} points separated their season totals."))
    if top_count and len(scoring_regulars)<len(teams) and len(scoring_regulars)<=3:
        ledger.insert(1,dict(label="Most weekly scoring crowns", title=" / ".join(scoring_regulars),
                             detail=f"{top_count} outright {'high score' if top_count==1 else 'high scores'} apiece."))
    return dict(version=EDITORIAL_VERSION,cover=cover,feature=feature,moments=moments,profiles=profiles,spotlight=spotlight,ledger=ledger,
                median=[round(median(t["weekly"][i] for t in teams), 2) for i in range(end)],
                transactionCoverage=("unavailable" if archive is None else "empty"
                                     if not any(row["type"] in _ALLOWED for _,row in archive) else "verified"),
                starterCoverage="verified" if all(starts.values()) else "partial",
                identityCoverage="verified" if review_starter_ids(season,end) <= names.keys() else "partial",
                kickoffCoverage="verified" if all(w in kickoffs for w in range(1,issue["final"]["week"]+1))
                                else "partial")
