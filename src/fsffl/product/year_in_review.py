"""Evidence-to-story selection for the completed-season magazine.

Pure report composition: governed scorecards enter from season_annuals. Player
points are credited only to archived starts, and roster moves only between
verified timestamps. No forecasts, external writer, or publication side effects.
"""
from collections import defaultdict
from datetime import UTC, datetime
from math import isfinite
from statistics import median


EDITORIAL_VERSION = "magazine-v1"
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


def _decision_candidates(archive, starts, kickoffs, names, labels):
    hits, outgoing, all_ends = defaultdict(list), defaultdict(list), defaultdict(list)
    for closed, row in archive or ():
        for pid, owner in (row.get("drops") or {}).items():
            all_ends[owner, pid].append(closed)

    for closed, row in archive or ():
        method = row["type"]
        if method not in _ALLOWED:
            continue
        for pid, rid in (row.get("adds") or {}).items():
            if rid not in starts or starts[rid] is None or pid not in names:
                continue
            depart = next((at for at in all_ends[rid,pid] if at > closed), None)
            # A conservative attribution interval: before the first NFL kickoff
            # that week and still owned at the start of the following week.
            # If the interval cannot be proven, don't report move impact.
            got = [(w, p) for w, player, p in starts[rid] if player == pid
                   and w in kickoffs and w+1 in kickoffs and closed < kickoffs[w]
                   and (depart is None or depart > kickoffs[w+1])]
            if not got:
                continue
            name = names[pid]
            pts = round(sum(p for _, p in got), 2)
            title = {"trade": f"{name} made the trade matter on Sundays",
                     "waiver": f"The waiver claim that found {name}",
                     "free_agent": f"{name} turned a pickup into starts"}[method]
            body = (f"After the {method.replace('_', ' ')} closed on {closed.date().isoformat()}, "
                    f"{name} delivered {_points(pts)} points across {len(got)} verified regular-season "
                    f"{'start' if len(got)==1 else 'starts'} during that stint. ")
            if method == "trade":
                seller = (row.get("drops") or {}).get(pid)
                if seller in labels and seller != rid and pts > 0:
                    outgoing[seller].append(card("cost",f"The lineup points {name} took with them",
                        f"{name} scored {_points(pts)} across {len(got)} verified starts with "
                        f"{labels[rid]} after the trade. That is production the franchise moved, "
                        "not a grade of the players or future picks it received in return.",
                        points=pts,receipt=str(row["transaction_id"])))
                body += "That measures lineup production, not who won the full package."
            else:
                body += "Only points in this franchise’s actual lineup count."
            hits[rid].append(card(method, title, body, points=pts, starts=len(got), player=name,
                                  receipt=str(row["transaction_id"]), date=closed.date().isoformat()))
    return hits, outgoing


def compose_review(issue, season, games_by_team, names, kickoffs):
    """Build a versioned view model; absent evidence removes only its story."""
    end = issue["weeks"]
    teams = issue["teams"]
    ids = {int(t["id"]) for t in teams}
    if len(ids) < 2:
        raise ValueError("At least two verified franchises are needed.")
    starts = {r: _starter_tape(season,r,end) for r in ids}
    archive = _archives(season, ids, kickoffs.get(issue["final"]["week"]) if issue["final"] else None)
    moves, outgoing = _decision_candidates(archive, starts, kickoffs, names, {int(t["id"]):t["name"] for t in teams})
    tied_front = [t for t in teams if abs(t["points"]-teams[0]["points"]) <= 0.01]
    swing = max(teams, key=lambda t: (abs(t["wins"] + .5*t["ties"] - t["allPlay"]), t["points"]))
    gap = round(swing["wins"]+.5*swing["ties"]-swing["allPlay"], 2)
    close = issue.get("closest")
    high = max(teams, key=lambda t:t["best"]["points"])
    # Cover and feature have different jobs. Rank evidence, then let each
    # family bring its own headline and explanation rather than switching
    # the team name in a fixed champion-first slot.
    if close and close["margin"] <= .05 and abs(gap) < max(1.5, end*.23):
        tight = sorted((g["week"], t["name"], g["opponent"]) for t in teams
                       for g in games_by_team[t["id"]]
                       if g["won"] and round(g["points"]-g["opposingPoints"],2)==close["margin"])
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
    maxmove = max([(m["points"],m["starts"],r,m) for r,v in moves.items() for m in v],
                  default=None,key=lambda z:(z[0],z[1],z[2],z[3]["receipt"]))
    if maxmove and maxmove[0] > 0:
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
        if late-early >= 12 and len(games)>=4:
            headline, right, next_q = ("The second-half climb",
                f"The last stretch averaged {_points(late)} points, up from {_points(early)} in the opening stretch.",
                "Which late-season role can the team count on to carry into opening week?")
        elif early-late >= 12 and len(games)>=4:
            headline, right, next_q = ("The points came early",
                f"The opening stretch averaged {_points(early)} points before the latter stretch fell to {_points(late)}.",
                "Where can this team add a dependable starter without sacrificing its early-season ceiling?")
        elif own_gap <= -1:
            headline,right,next_q=("Better Sundays than the record shows",
                f"{team['record']} was the actual finish. Those same scores were worth {_points(team['allPlay'])} wins against the field.",
                "Does this team need a major move, or would steadier weeks do more?")
        elif rank[tid] <= 2:
            headline,right,next_q=("A spot at the top of the scoring board",
                f"{team['name']} finished No. {rank[tid]} in total points, with a high of {_points(team['best']['points'])}.",
                "Which starting spot is hardest to replace if one of the leading scorers misses time?")
        elif own_gap >= 1:
            headline,right,next_q=("The record outpaced the scoring",
                f"The club banked {team['wins']} wins. Against the full weekly field, its scores produced {_points(team['allPlay'])} neutral wins.",
                "What would raise the weekly floor if the close games stop breaking this way?")
        else:
            headline,right,next_q=("What the good weeks looked like",
                f"Week {team['best']['week']} brought {_points(team['best']['points'])} points, the team’s high for the season.",
                "What would make the best weeks easier to repeat?")
        bestmove=max((m for m in moves[rid] if m["points"]>0),key=lambda m:(m["points"],m["starts"],m["date"],m["receipt"]),default=None)
        desk=[dict(bestmove, label="Best documented lineup payoff")] if bestmove else []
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
                label,hed="The one that got away",f"Week {near['week']} slipped away"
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
        alternatives=[g for g in games if not near or g["week"] != near["week"]]
        chosen=max(alternatives,key=lambda g:g["points"],default=team["best"])
        profiles[tid]=dict(headline=headline,standfirst=right,definingGame=_game_card(chosen),desk=desk,mvp=mvp,question=next_q)
    return dict(version=EDITORIAL_VERSION,cover=cover,feature=feature,moments=moments,profiles=profiles,
                median=[round(median(t["weekly"][i] for t in teams), 2) for i in range(end)],
                transactionCoverage="verified" if archive is not None else "unavailable")
