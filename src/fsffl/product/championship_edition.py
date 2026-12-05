"""Build one season magazine from completed scores and transaction receipts."""
from collections import defaultdict
from datetime import UTC, datetime
from math import isfinite
from statistics import pstdev
from types import SimpleNamespace

from fsffl.persistence.contracts import canonical_fingerprint
from fsffl.providers.sleeper_bracket import championship_path
from fsffl.state.postseason import verified_path
from fsffl.team_utility.simulation import resolved_playoff_rules_from_league_state

from .periodical_stories import scorecard_story
from .report_storylines import render_story as _story, lineup_changes, trailing_wins, winning_run
from .trade_report_names import franchise_labels

VERSION = "championship-magazine-v1"


def playoff_rules(league):
    settings = league.get("settings") or {}
    start, count = settings.get("playoff_week_start"), settings.get("playoff_teams")
    if (league.get("status") != "complete" or type(start) is not int or not 2 <= start <= 18
            or count not in (2, 4, 6, 8) or settings.get("playoff_round_type") not in (None, 0)):
        raise ValueError("This edition needs a completed, single-week Sleeper playoff bracket.")
    state = SimpleNamespace(league=SimpleNamespace(rules=SimpleNamespace(
        playoff_start_week=start, playoff_team_count=count, playoff_rules=None,
    )))
    rules = resolved_playoff_rules_from_league_state(state)
    if rules is None or rules.round_weeks[-1] > 18:
        raise ValueError("The championship week could not be verified.")
    final_scored = settings.get("last_scored_leg")
    if final_scored is not None and (type(final_scored) is not int or final_scored < rules.round_weeks[-1]):
        raise ValueError("The final has not been scored yet.")
    return rules


def _owners(season):
    return {row["roster_id"]: str(row["owner_id"]) for row in season["rosters"]
            if row.get("owner_id") is not None}


def _score(row):
    pts = row.get("custom_points")
    if pts is None:
        pts = row.get("points")
    if type(pts) not in (int, float) or not isfinite(pts):
        raise ValueError("Missing finalized fantasy score.")
    return pts


def _regular_scorecards(season, end):
    expected = {row["roster_id"] for row in season["rosters"]}
    for week in range(1, end + 1):
        rows = season["weeks"].get(str(week), ())
        fixtures = defaultdict(list)
        if len(rows) != len(expected) or {row["roster_id"] for row in rows} != expected:
            raise ValueError(f"Week {week} does not have a complete scorecard.")
        for row in rows:
            if row.get("matchup_id") is None:
                raise ValueError(f"Week {week} does not have complete head-to-head results.")
            fixtures[row["matchup_id"]].append((row["roster_id"], _score(row)))
        if any(len(pair) != 2 for pair in fixtures.values()):
            raise ValueError(f"Week {week} does not have complete head-to-head results.")
        scores = dict(item for pair in fixtures.values() for item in pair)
        opponents = {}
        for left, right in fixtures.values():
            opponents[left[0]] = right[0]
            opponents[right[0]] = left[0]
        yield week, scores, opponents


def _regular_season(season, roster, end):
    results = []
    point_totals = defaultdict(float)
    for week, scores, opponents in _regular_scorecards(season, end):
        for rid, score in scores.items():
            point_totals[rid] += score
        points = scores[roster]
        opponent = opponents[roster]
        opposing_points = scores[opponent]
        all_play = sum((points > score) + .5 * (points == score) for rid, score in scores.items()
                       if rid != roster) / (len(scores) - 1)
        results.append(dict(week=week, opponent=opponent, points=points, opposingPoints=opposing_points,
                            allPlay=all_play, won=points > opposing_points, tied=points == opposing_points))
    return results, point_totals


def _record(results):
    wins, ties = sum(row["won"] for row in results), sum(row["tied"] for row in results)
    return f"{wins}–{len(results)-wins-ties}" + (f"–{ties}" if ties else "")


def _lineup(season, roster, week):
    box = next(row for row in season["weeks"][str(week)] if row["roster_id"] == roster)
    starters, points = box.get("starters"), box.get("starters_points")
    if not starters or not points or len(starters) != len(points):
        return {}
    ids = [str(player) for player in starters]
    if len(set(ids)) != len(ids) or any(player in ("0", "None", "") for player in ids):
        return {}
    if not all(type(value) in (float, int) and isfinite(value) for value in points):
        return {}
    return dict(zip(ids, points))


def _path(season, rules):
    rosters = [row["roster_id"] for row in season["rosters"]]
    boundary = rules.round_weeks[-1]
    state = SimpleNamespace(completed_through_week=boundary, teams=[
        SimpleNamespace(team_id=str(rid), provider_refs=[
            SimpleNamespace(provider="sleeper", external_id=str(rid)),
        ]) for rid in rosters
    ])
    state.winners_bracket = championship_path(
        state, season.get("bracket"), season["weeks"], rules.round_weeks[0],
    )
    return verified_path(state, rules)


def _transaction_time(row):
    try:
        updated = row.get("status_updated")
        if type(updated) not in (int, float) or updated <= 0:
            return None
        return datetime.fromtimestamp(updated / 1000, UTC)
    except (OverflowError, ValueError, OSError):
        return None


def _moves(seasons, owner, cutoff):
    moves = []
    for season in seasons:
        owners = _owners(season)
        roster = [rid for rid, oid in owners.items() if oid == owner]
        if len(roster) != 1 or season.get("transactions") is None:
            return None
        roster = roster[0]
        receipts = {}
        for row in season["transactions"]:
            if row.get("status") != "complete" or row.get("type") not in ("trade", "waiver", "free_agent"):
                continue
            if roster not in (row.get("roster_ids") or ()) and not any(
                roster in (row.get(field) or {}).values() for field in ("adds", "drops")
            ):
                continue
            closed = _transaction_time(row)
            receipt = row.get("transaction_id")
            if not receipt or not closed:
                return None
            if receipt in receipts and receipts[receipt] != row:
                return None
            receipts[receipt] = row
            if closed < cutoff:
                moves.append((closed, str(season["league"]["league_id"]), str(receipt), roster, owners, row))
    unique = {(move[1], move[2]): move for move in moves}
    return sorted(unique.values(), key=lambda move: move[:3])


def _pick_key(move, pick):
    origin = move[4].get(pick.get("roster_id"))
    season, round_number = str(pick.get("season")), pick.get("round")
    if origin and season.isdecimal() and type(round_number) is int and round_number > 0:
        return int(season), round_number, origin
    return None


def _asset_price(move, names, franchise_names):
    row = move[-1]
    roster = move[3]
    terms = dict(incoming=[], outgoing=[])
    for field, target in (("adds", "incoming"), ("drops", "outgoing")):
        terms[target].extend(names.get(str(player), f"Archived player {player}")
                             for player, side in sorted((row.get(field) or {}).items()) if side == roster)
    for field, target in (("owner_id", "incoming"), ("previous_owner_id", "outgoing")):
        for pick in row.get("draft_picks") or ():
            if pick.get(field) == roster and _pick_key(move, pick):
                origin = franchise_names.get(pick["roster_id"], f"Roster {pick['roster_id']}")
                terms[target].append(f"{origin} · {pick['season']} Round {pick['round']}")
    for cash in row.get("waiver_budget") or ():
        if cash.get("receiver") == roster:
            terms["incoming"].append(f"${cash['amount']} FAAB")
        if cash.get("sender") == roster:
            terms["outgoing"].append(f"${cash['amount']} FAAB")
    return terms


def _starter_routes(moves, final, names, labels_by_league):
    arrivals = {}
    for move in moves or ():
        date, league, receipt, roster, _, row = move
        for player, side in (row.get("drops") or {}).items():
            if side == roster:
                arrivals.pop(str(player), None)
        for player, side in (row.get("adds") or {}).items():
            if side == roster:
                arrivals[str(player)] = (date, row["type"], league, receipt, move)
    rows = []
    receipts = {}
    for pid, points in sorted(final.items(), key=lambda item: (-item[1], item[0])):
        origin = arrivals.get(pid)
        row = dict(id=f"sleeper:player:{pid}", name=names.get(pid, f"Archived player {pid}"), points=points)
        if origin:
            date, kind, league, receipt, move = origin
            row.update(route=kind, joined=date.date().isoformat())
            if kind == "trade":
                key = f"{league}-{receipt}"
                row["receipt"] = key
                receipts[key] = dict(id=key, date=date.date().isoformat(),
                                     **_asset_price(move, names, labels_by_league[league]))
        rows.append(row)
    return rows, sorted(receipts.values(), key=lambda row: (row["date"], row["id"]))


def _lineage(moves, focus_move, names, acquired_player, labels):
    if not focus_move:
        return None
    held = {}
    for move in moves:
        roster = move[3]
        for pick in move[-1].get("draft_picks") or ():
            key = _pick_key(move, pick)
            if key is None:
                continue
            if pick.get("previous_owner_id") == roster:
                earlier = held.pop(key, None)
                if move is focus_move and earlier and earlier[1]["roster_id"] == pick["roster_id"]:
                    source_move, _ = earlier
                    acquired = [names[str(pid)] for pid, rid in (source_move[-1].get("adds") or {}).items()
                                if rid == source_move[3] and str(pid) in names]
                    if acquired:
                        return dict(year=key[0], round=key[1], date=source_move[0].date().isoformat(),
                                    players=acquired, laterDate=move[0].date().isoformat(), laterPlayer=acquired_player,
                                    origin=labels[move[1]][pick["roster_id"]],
                                    originAtAcquisition=labels[source_move[1]][pick["roster_id"]],
                                    originalTerms=_asset_price(source_move, names, labels[source_move[1]]),
                                    receipt=f"{source_move[1]}-{source_move[2]}")
            if pick.get("owner_id") == roster:
                held[key] = (move, pick)
    return None


def _linked_trade_payoff(starters, first_receipt, second_receipt, final_score):
    receipts = {first_receipt, second_receipt}
    if None in receipts or len(receipts) != 2:
        return None
    contributors = [row for row in starters if row.get("receipt") in receipts]
    if ({row["receipt"] for row in contributors} != receipts or
            any(row["name"].startswith("Archived player ") for row in contributors)):
        return None
    points = round(sum(row["points"] for row in contributors), 2)
    share = points/final_score if final_score > 0 and abs(sum(row["points"] for row in starters)-final_score) < .02 else None
    return dict(players=[row["name"] for row in contributors], points=points, share=share)


def _season_finish(season, roster, winner):
    league = season["league"]
    try:
        rules = playoff_rules(league)
        path = _path(season, rules)
    except ValueError:
        path = ()
    if not path:
        declared = not season.get("bracket") and str(winner) == str(roster)
        return "Champion" if declared else "Finish unverified"
    actual_winner = path[-1].winner
    if winner is not None and str(winner) != actual_winner:
        return "Finish unverified"
    team = str(roster)
    if team == actual_winner:
        return "Champion"
    loss = next((game for game in path if game.loser == team), None)
    if loss is None:
        return "Missed playoffs"
    return _round_exit(loss.week, rules)


def _standings_finish(season, roster, declared_winner):
    """Reconstruct a standard opening field from finalized standings and scorecards."""
    league = season["league"]
    settings = league.get("settings") or {}
    rosters = season["rosters"]
    divisions = settings.get("divisions")
    no_divisions = divisions == 0 or (divisions is None
        and not any(key.startswith("division_") for key in (league.get("metadata") or {}))
        and not any((row.get("settings") or {}).get("division") for row in rosters))
    if (season.get("bracket") or not no_divisions or settings.get("playoff_seed_type") != 0
            or settings.get("playoff_type") != 0 or settings.get("league_average_match") != 0
            or settings.get("start_week") != 1):
        return None
    try:
        rules = playoff_rules(league)
    except ValueError:
        return None
    opening = rules.round_weeks[0]
    if settings.get("last_report") != opening-1 or len(rosters) != settings.get("num_teams"):
        return None

    def standing(row):
        stats = row.get("settings") or {}
        wins, losses, ties = (stats.get(field) for field in ("wins", "losses", "ties"))
        if (not all(type(value) is int and value >= 0 for value in (wins, losses, ties))
                or wins+losses+ties != opening-1):
            return None
        decimals = [(stats.get(key), stats.get(key+"_decimal")) for key in ("fpts", "fpts_against")]
        if not all(type(whole) is int and type(part) is int and 0 <= part < 100 for whole, part in decimals):
            return None
        return (2*wins+ties, *(100*whole+part for whole, part in decimals))

    scores = {row["roster_id"]:standing(row) for row in rosters}
    if len(scores) != len(rosters) or roster not in scores or any(value is None for value in scores.values()):
        return None
    ranked = sorted(scores, key=scores.get, reverse=True)
    count = rules.playoff_team_count
    field = ranked[:count]
    # An unresolved tiebreak in the playoff field could change the expected matchups.
    if (len(field) != count or len({scores[team] for team in field}) != count
            or (len(ranked)>count and scores[ranked[count]] == scores[field[-1]])
            or str(declared_winner) not in {str(team) for team in field}):
        return None
    rank = 1+sum(value>scores[roster] for value in scores.values())

    first_week = season["weeks"].get(str(opening), ())
    boxes = {row["roster_id"]:row for row in first_week}
    if len(boxes) != len(first_week) or boxes.keys() != scores.keys():
        return None
    if any(boxes[field[seed-1]].get("matchup_id") is not None for seed in rules.bye_seeds):
        return None
    pairs = {}
    for box in first_week:
        if box.get("matchup_id") is not None:
            pairs.setdefault(box["matchup_id"], set()).add(box["roster_id"])
    opening_losses = set()
    for game in rules.effective_matchups():
        if game.round_number != 1:
            continue
        a = field[game.participant_a.seed_number-1]
        b = field[game.participant_b.seed_number-1]
        if pairs.get(boxes[a].get("matchup_id")) != {a,b}:
            return None
        try:
            left, right = _score(boxes[a]), _score(boxes[b])
        except ValueError:
            return None
        if left != right:
            opening_losses.add(a if left < right else b)
    if str(declared_winner) in {str(team) for team in opening_losses}:
        return None

    if roster not in field:
        finish = "Missed playoffs"
    elif roster in opening_losses:
        finish = _round_exit(opening, rules)
    else:
        finish = "Made playoffs"
    return dict(finish=finish, qualificationRank=rank, qualificationCutoff=count, finishBasis="standings_and_opening_scores")


def _round_exit(week, rules):
    if week == rules.round_weeks[-1]:
        return "Runner-up"
    if week == rules.round_weeks[-2]:
        return "Lost in semifinal"
    return f"Lost in Round {rules.round_weeks.index(week)+1}"


def _historical_franchise(seasons, owner, final, names):
    """Use archived standings and the provider's explicit winner field."""
    timeline = []
    comparison = None
    for season in reversed(seasons):
        league = season["league"]
        rosters = [row for row in season["rosters"] if str(row.get("owner_id")) == owner]
        if len(rosters) != 1 or league.get("status") != "complete":
            continue
        row = rosters[0]
        settings = row.get("settings") or {}
        counts = [settings.get(key) for key in ("wins", "losses", "ties")]
        whole, decimals = settings.get("fpts"), settings.get("fpts_decimal")
        year = int(league["season"])
        if (not all(type(count) is int and count >= 0 for count in counts) or not sum(counts)
                or type(whole) is not int or type(decimals) is not int or not 0 <= decimals < 100):
            continue
        wins, losses, ties = counts
        record = f"{wins}–{losses}" + (f"–{ties}" if ties else "")
        winner = (league.get("metadata") or {}).get("latest_league_winner_roster_id")
        finish = _season_finish(season, row["roster_id"], winner)
        won_title = finish == "Champion"
        outcome = _standings_finish(season, row["roster_id"], winner) if finish == "Finish unverified" else None
        timeline.append(dict(year=year, record=record, wins=wins, games=sum(counts),
                             points=round(whole+decimals/100, 2), title=won_title,
                             **(outcome or {"finish":finish})))
        if not won_title:
            continue
        try:
            week = playoff_rules(league).round_weeks[-1]
            older_box = _roster_box(season, row["roster_id"], week)
            earlier_roster, later_roster = _full_roster(older_box), _full_roster(final)
            earlier_starters = _lineup(season, row["roster_id"], week)
        except (KeyError, StopIteration, ValueError):
            continue
        if not earlier_roster or not later_roster or not earlier_starters:
            continue
        retained = earlier_roster & later_roster
        starting_both = set(earlier_starters) & {str(pid) for pid in final["starters"]}
        comparison = dict(year=year, previousSize=len(earlier_roster), currentSize=len(later_roster),
            retained=[names.get(pid, f"Archived player {pid}") for pid in sorted(retained, key=lambda pid: names.get(pid, pid))],
            returningStarters=[dict(id=f"sleeper:player:{pid}", name=names.get(pid, f"Archived player {pid}"),
                                    before=earlier_starters[pid], after=score)
                                for pid, score in zip(map(str, final["starters"]), final["starters_points"])
                                if pid in starting_both and type(score) in (int, float)])
    return timeline, comparison


def _roster_box(season, roster, week):
    return next(row for row in season["weeks"][str(week)] if row["roster_id"] == roster)


def _full_roster(box):
    players = box.get("players") or ()
    ids = {str(pid) for pid in players}
    if not players or len(ids) != len(players) or not set(map(str, box.get("starters") or ())) <= ids:
        return set()
    return ids


def _pick_spend(moves, league_id, year):
    if moves is None:
        return None
    trade_moves = [move for move in moves if move[1] == league_id and move[-1]["type"] == "trade"]
    rounds = {}
    for move in trade_moves:
        roster = move[3]
        for pick in move[-1].get("draft_picks") or ():
            key = _pick_key(move, pick)
            if not key:
                return None
            draft_year, round_number, _ = key
            if not year < draft_year <= year+3:
                continue
            counts = rounds.setdefault(round_number, dict(round=round_number, received=0, sent=0))
            counts["sent"] += pick.get("previous_owner_id") == roster
            counts["received"] += pick.get("owner_id") == roster
    rows = [rounds[key] for key in sorted(rounds)]
    return dict(trades=len(trade_moves), roundFlows=rows, firstYear=year+1, lastYear=year+3)


def _acquisition_chronology(starters):
    groups = defaultdict(list)
    for row in starters:
        if row.get("joined") and row.get("route"):
            groups[row["joined"], row.get("receipt"), row["route"]].append(row)
    return [dict(date=day, receipt=receipt, route=route, players=players)
            for (day, receipt, route), players in sorted(groups.items(),
                key=lambda item: (item[0][0], item[0][1] or "", item[0][2]))]


def _played_pair(season, roster, week, labels):
    boxes = season["weeks"].get(str(week), ())
    own = [box for box in boxes if box.get("roster_id")==roster and box.get("matchup_id") is not None]
    if len(own)!=1:
        return None
    others = [box for box in boxes if box.get("matchup_id")==own[0]["matchup_id"]
              and box.get("roster_id")!=roster]
    if len(others)!=1 or others[0].get("roster_id") not in labels:
        return None
    try:
        return dict(week=week, points=_score(own[0]), opponentPoints=_score(others[0]),
                    opponent=labels[others[0]["roster_id"]])
    except ValueError:
        return None


def _previous_champions(seasons, labels, current_owner):
    champions = []
    earlier = None
    for season in reversed(seasons):
        league = season["league"]
        winner = str((league.get("metadata") or {}).get("latest_league_winner_roster_id") or "")
        if not winner.isdecimal() or league.get("status") != "complete":
            continue
        rid = int(winner)
        league_names = labels[str(league["league_id"])]
        if rid not in league_names:
            continue
        try:
            rules = playoff_rules(league)
            games, totals = _regular_season(season, rid, rules.round_weeks[0]-1)
        except (KeyError, ValueError):
            continue
        points = totals[rid]
        leaders = sorted(totals, key=lambda team: (-totals[team], team))
        rival = next(team for team in leaders if team != rid)
        row = dict(year=int(league["season"]), name=league_names[rid], record=_record(games),
                   points=round(points,2), regularGames=len(games), allPlay=sum(g["allPlay"] for g in games)/len(games),
                   edge=round(points-totals[rival], 2), nextTeam=league_names[rival])
        prior_path = _path(season,rules)
        if prior_path:
            last = prior_path[-1]
            if last.winner != winner:
                continue
            row["margin"] = round(abs(last.left_points-last.right_points), 2)
            row["finalScore"] = last.left_points if last.winner == last.left else last.right_points
        else:
            played = _played_pair(season, rid, rules.round_weeks[-1], league_names)
            if played and played["points"]>played["opponentPoints"]:
                row["margin"] = round(played["points"]-played["opponentPoints"],2)
                row["finalScore"] = played["points"]
        champions.append(row)
        if current_owner and _owners(season).get(rid) == current_owner:
            postseason = [_played_pair(season, rid, week, league_names) for week in rules.round_weeks]
            earlier = dict(**row, games=[game for game in postseason if game])
    return champions, earlier


def _starting_contributions(season, champion, regular_end, playoff_weeks, names):
    totals = defaultdict(lambda: [0.0, 0.0])
    weeks = [*range(1, regular_end+1), *playoff_weeks]
    for week in weeks:
        lineup = _lineup(season, champion, week)
        if not lineup:
            return []
        for player, value in lineup.items():
            totals[player][week>regular_end] += value
    ordered = sorted(totals, key=lambda player: (-sum(totals[player]), player))
    return [dict(id=f"sleeper:player:{player}", name=names.get(player, f"Archived player {player}"),
                 regular=round(totals[player][0],2), playoffs=round(totals[player][1],2))
            for player in ordered]


def _gross_investments(moves, starters, labels, names):
    if not moves:
        return []
    receipt_moves = {f"{move[1]}-{move[2]}": move for move in moves}
    investments = {}
    for starter in starters:
        receipt = starter.get("receipt")
        if not receipt or receipt in investments:
            continue
        move = receipt_moves[receipt]
        sent = [pick for pick in move[-1].get("draft_picks") or ()
                if pick.get("previous_owner_id")==move[3]]
        if not sent or any(_pick_key(move,pick) is None for pick in sent):
            continue
        firsts = sum(pick["round"]==1 for pick in sent)
        groups = defaultdict(int)
        for pick in sent:
            groups[pick["round"]] += 1
        terms = _asset_price(move, names, labels[move[1]])
        investments[receipt] = dict(name=starter["name"], year=move[0].year,
                                     firsts=firsts, rounds=dict(sorted(groups.items())),
                                     sent=terms["outgoing"], received=terms["incoming"],
                                     playersSent=sum(side==move[3] for side in (move[-1].get("drops") or {}).values()))
    return sorted(investments.values(), key=lambda row: (-row["firsts"],
        -sum(row["rounds"].values()), -row["playersSent"], row["year"], row["name"]))[:3]


def _runway(starters, box, names, bios, at, final_score):
    if not starters or not at:
        return None
    young, older, other_starting_backs = [], [], []
    known = 0
    for player in starters:
        pid = player["id"].rsplit(":", 1)[-1]
        bio = bios.get(pid)
        if not bio or player["name"].startswith("Archived player "):
            continue
        birth, position, _ = bio
        years = at.year-birth.year-((at.month, at.day)<(birth.month, birth.day))
        if not 18 <= years <= 60:
            continue
        known += 1
        row = dict(id=player["id"], name=player["name"], position=position, age=years, points=player["points"])
        if years <= 25 and position in {"QB", "RB", "WR", "TE"}:
            young.append(row)
        if position == "RB":
            (older if years >= 29 else other_starting_backs).append(row)
    if not young or not older:
        return None
    older_points = round(sum(player["points"] for player in older), 2)
    scoring_matches = abs(sum(row["points"] for row in starters)-final_score) < .02
    reserve_backs = []
    for pid in sorted(_full_roster(box) - {row["id"].rsplit(":", 1)[-1] for row in starters}):
        bio = bios.get(pid)
        if bio and bio[1] == "RB" and pid in names:
            points = (box.get("players_points") or {}).get(pid)
            reserve_backs.append(dict(id=f"sleeper:player:{pid}", name=names[pid],
                status={"ACT": "Active", "INA": "Inactive", "RES": "Reserve"}.get(bio[2]),
                points=points if type(points) in (int, float) and isfinite(points) else None))
    return dict(asOf=at.isoformat(), young=young, veteranBacks=older, coverage=known,
                starters=len(starters), veteranPoints=older_points, benchBacks=reserve_backs,
                otherStartingBacks=other_starting_backs,
                veteranShare=older_points/final_score if scoring_matches and final_score > 0 else None)


def regular_end_week(league):
    settings = league.get("settings") or {}
    start = settings.get("playoff_week_start")
    if league.get("status") != "complete" or type(start) is not int or not 2 <= start <= 18:
        raise ValueError("A completed regular-season boundary is required.")
    if settings.get("start_week", 1) != 1:
        raise ValueError("The first regular-season week could not be verified.")
    return start - 1


def regular_rank_panel(season, labels, current_totals=None):
    """Rank complete regular-season scorecards within their own league and year."""
    league = season["league"]
    if len(labels) < 2 or len(labels) != len(season["rosters"]) or set(labels) != {r["roster_id"] for r in season["rosters"]}:
        raise ValueError("The full franchise field could not be verified.")
    end = regular_end_week(league)
    stats = {slot: dict(points=0, against=0, wins=0, ties=0, allPlay=0, peak=None, floor=None)
             for slot in labels}
    for _, scores, opponents in _regular_scorecards(season, end):
        for slot, score in scores.items():
            row = stats[slot]
            opponent = scores[opponents[slot]]
            row["points"] += score
            row["against"] += opponent
            row["wins"] += score > opponent
            row["ties"] += score == opponent
            row["allPlay"] += sum((score > other) + 0.5 * (score == other)
                                  for rival, other in scores.items() if rival != slot)
            row["peak"] = score if row["peak"] is None else max(row["peak"], score)
            row["floor"] = score if row["floor"] is None else min(row["floor"], score)
    if current_totals is not None and any(round(current_totals[slot], 2) != round(row["points"], 2)
                                           for slot, row in stats.items()):
        raise ValueError("Archived points disagree with the finalized scorecards.")
    for row in stats.values():
        row["points"] = round(row["points"], 2)
        row["against"] = round(row["against"], 2)
        row["winPct"] = 100 * (row["wins"] + 0.5 * row.pop("ties")) / end
        row["allPlay"] *= 100 / (end * (len(labels) - 1))
        row["ppg"] = row["points"] / end
        row["margin"] = round(row["points"] - row["against"], 2) / end
    fields = next(iter(stats.values()))
    ranks = {}
    for field in fields:
        scores = sorted((row[field] for row in stats.values()), reverse=True)
        ranks[field] = {score: index for index, score in reversed(list(enumerate(scores, 1)))}
    owners = _owners(season)
    scoring, lineup = league.get("scoring_settings"), league.get("roster_positions")
    basis = canonical_fingerprint(scoring, lineup, end, len(labels)) if scoring and lineup else None
    return dict(year=int(league["season"]), league=str(league["league_id"]), previous=league.get("previous_league_id"),
                basis=basis, weeks=end, teams=[dict(slot=slot, owner=owners.get(slot), name=labels[slot],
                points=stats[slot]["points"], rank=ranks["points"][stats[slot]["points"]],
                values={k: round(v, 2) for k, v in stats[slot].items()},
                ranks={field: ranks[field][stats[slot][field]] for field in fields}) for slot in sorted(labels)])


def _with_archived_activity(panel, transactions):
    """Count whole completed receipts on the returned historical league feed only."""
    if transactions is None:
        return panel
    rows = {t["slot"]: dict(deals=0, firstsIn=0, firstsOut=0) for t in panel["teams"]}
    seen = {}
    for trade in transactions:
        if trade.get("status") != "complete" or trade.get("type") != "trade":
            continue
        tid, parties = trade.get("transaction_id"), trade.get("roster_ids")
        if not tid or not isinstance(parties, list) or len(set(parties)) != len(parties) or len(parties) < 2 or set(parties)-rows.keys():
            return panel
        if tid in seen:
            if seen[tid] != trade:
                return panel
            continue
        seen[tid] = trade
        for slot in parties:
            rows[slot]["deals"] += 1
        for pick in trade.get("draft_picks") or []:
            old, new = pick.get("previous_owner_id"), pick.get("owner_id")
            if old not in parties or new not in parties or old == new or type(pick.get("round")) is not int:
                return panel
            if pick["round"] == 1:
                rows[old]["firstsOut"] += 1
                rows[new]["firstsIn"] += 1
    for team in panel["teams"]:
        for key, value in rows[team["slot"]].items():
            team["values"][key] = value
            team["ranks"][key] = 1 + sum(r[key] > value for r in rows.values())
    return panel


def _scoring_ranks(seasons, labels_by_league, current_totals):
    panels = []
    for index, season in enumerate(seasons):
        try:
            panel = regular_rank_panel(season, labels_by_league[str(season["league"]["league_id"])],
                                       current_totals if index == 0 else None)
            panels.append(panel)
        except (KeyError, ValueError, TypeError):
            continue
    return sorted(panels, key=lambda panel: panel["year"])


def build_championship(seasons, names, bank, *, final_cutoff, bio_loader=None):
    season = seasons[0]
    league = season["league"]
    year = int(league["season"])
    league_id = str(league["league_id"])
    rules = playoff_rules(league)
    path = _path(season, rules)
    if not path:
        raise ValueError("The winners bracket and finalized scores do not confirm this championship.")
    title = path[-1]
    champion, runner_up = int(title.winner), int(title.loser)
    declared_winner = (league.get("metadata") or {}).get("latest_league_winner_roster_id")
    if declared_winner and str(declared_winner) != title.winner:
        raise ValueError("The archived winner conflicts with the completed bracket.")
    labels_by_league = {
        str(row["league"]["league_id"]): franchise_labels(row["users"], _owners(row),
                                                          [r["roster_id"] for r in row["rosters"]])
        for row in seasons
    }
    labels = labels_by_league[league_id]
    name = labels[champion]
    results, totals = _regular_season(season, champion, rules.round_weeks[0]-1)
    for row in results:
        row["opponent"] = labels[row["opponent"]]
    owner = _owners(season).get(champion)
    final_box = _roster_box(season, champion, title.week)
    prior_records, retained = _historical_franchise(seasons[1:], owner, final_box, names) if owner else ([], None)
    timeline = [*prior_records, dict(year=year, record=_record(results), title=True, finish="Champion", games=len(results),
                        points=round(totals[champion], 2), wins=sum(row["won"] for row in results))]
    playoff = []
    for game in path:
        left, right = int(game.left), int(game.right)
        playoff.append(dict(week=game.week, game=game.game, left=labels[left], right=labels[right],
                            leftFrom=game.left_from, rightFrom=game.right_from,
                            leftPoints=game.left_points, rightPoints=game.right_points,
                            winner=labels[int(game.winner)], championPlayed=champion in (left, right)))
    winning_points = title.left_points if title.winner == title.left else title.right_points
    losing_points = title.right_points if title.winner == title.left else title.left_points
    winning_path = [row for row in playoff if row["championPlayed"]]
    byes = [labels[int(team)] for game in path if game.week == rules.round_weeks[0]+1
            for team, parent in ((game.left, game.left_from), (game.right, game.right_from))
            if parent is None and rules.bye_count]
    streak = 0
    for won in reversed([row["won"] for row in results] + [True] * len(winning_path)):
        if not won:
            break
        streak += 1
    final = _lineup(season, champion, title.week)
    moves = _moves(seasons[:3], owner, final_cutoff) if owner and final_cutoff else None
    current_regular_end = rules.round_weeks[0]-1
    contributions = _starting_contributions(season, champion, current_regular_end, [r["week"] for r in winning_path], names)
    prior_champions, earlier_title = _previous_champions(seasons[1:], labels_by_league, owner)
    prior_champions.append(dict(year=year, name=name, record=_record(results), points=round(totals[champion],2),
        regularGames=len(results), finalScore=winning_points, allPlay=sum(r["allPlay"] for r in results)/len(results),
        margin=round(winning_points-losing_points,2)))
    starters, receipts = _starter_routes(moves, final, names, labels_by_league)
    opposing_lineup = _lineup(season, runner_up, title.week)
    bios = {}
    runway = None
    if bio_loader and final_cutoff and final:
        bios = bio_loader(year, title.week, _full_roster(final_box) | final.keys() | opposing_lineup.keys())
        runway = _runway(starters, final_box, names, bios, final_cutoff.date(), winning_points)
    investments = _gross_investments(moves, starters, labels_by_league, names)
    final_opposition = [dict(id=f"sleeper:player:{player}", name=names.get(player, f"Archived player {player}"),
                            points=score) for player, score in opposing_lineup.items()]
    first_lineup = {row["id"]: row for row in starters}
    final_order = [first_lineup.get(f"sleeper:player:{player}") for player in final]
    slots = [slot for slot in (league.get("roster_positions") or ()) if slot not in {"BN","IR","TAXI"}]
    final_comparison = [{
        "left": left, "right": right,
        "slot": slots[index] if len(slots)==len(final_order) else None,
    } for index,(left,right) in enumerate(zip(final_order, final_opposition))] if len(final_order)==len(final_opposition) else []
    focus = next((p for p in starters if p.get("receipt") and not p["name"].startswith("Archived player ")), None)
    featured = None
    if focus:
        receipt = next(row for row in receipts if row["id"] == focus["receipt"])
        focus_move = next(move for move in moves if f"{move[1]}-{move[2]}" == receipt["id"])
        points = [(row["week"], _lineup(season, champion, row["week"]).get(focus["id"].rsplit(":", 1)[-1]))
                  for row in winning_path]
        featured = dict(**receipt, player=focus, postseason=[{"week": week, "points": pts}
                        for week, pts in points if pts is not None],
                        lineage=_lineage(moves, focus_move, names, focus["name"], labels_by_league))
        if featured["lineage"]:
            payoff = _linked_trade_payoff(starters, featured["lineage"]["receipt"], featured["id"], winning_points)
            if payoff:
                featured["finalPayoff"] = payoff
    story_seed = (league_id, year)
    spend = _pick_spend(moves, league_id, year)
    chronology = _acquisition_chronology(starters)
    opponent_results, _ = _regular_season(season, runner_up, rules.round_weeks[0]-1)
    def finalist_profile(lineup, games, score):
        result = dict(scoringSpread=round(pstdev(g["points"] for g in games), 2),
                      scheduleGap=round(sum(g["won"] + .5*g["tied"] - g["allPlay"] for g in games), 2))
        if not lineup or score <= 0 or abs(sum(lineup.values())-score) >= .02 or min(lineup.values()) < 0:
            return result
        result["topShare"] = round(100 * max(lineup.values()) / score, 2)
        if final_cutoff and all(pid in bios for pid in lineup):
            at = final_cutoff.date()
            ages = {pid: at.year-bios[pid][0].year-((at.month,at.day)<(bios[pid][0].month,bios[pid][0].day)) for pid in lineup}
            if all(18 <= age <= 60 for age in ages.values()):
                result["pointsAge"] = round(sum(lineup[p]*ages[p] for p in lineup)/sum(lineup.values()), 2)
        return result

    comparison = [
        dict(name=labels[rid], record=_record(games), points=round(totals[rid], 2),
             allPlay=round(sum(r["allPlay"] for r in games), 2),
             allPlayRate=sum(r["allPlay"] for r in games)/len(games) if games else None,
             regularGames=len(games), finalScore=score,
             profile=finalist_profile(final if rid==champion else opposing_lineup, games, score))
        for rid, games, score in ((champion, results, winning_points), (runner_up, opponent_results, losing_points))
    ]
    scoring = sorted(totals, key=lambda rid: (-totals[rid], rid))
    stories = {}
    if scoring[0] == champion and totals[champion] > totals[scoring[1]]:
        stories["season"] = _story(bank, "championScoringCrown", story_seed, champion=name,
            points=f"{totals[champion]:,.2f}", edge=f"{totals[champion]-totals[scoring[1]]:.2f}",
            runnerUp=labels[scoring[1]])
    if prior_records and prior_records[-1]["year"] == year-1 and timeline[-1]["wins"] > prior_records[-1]["wins"]:
        previous = prior_records[-1]
        stories["turnaround"] = _story(bank, "championshipTurnaround", story_seed, team=name,
            priorYear=previous["year"], titleYear=year, priorRecord=previous["record"],
            titleRecord=_record(results), winGain=timeline[-1]["wins"]-previous["wins"])
    trades = [p for p in starters if p.get("route") == "trade"]
    if final and len(trades) >= 2:
        stories["build"] = _story(bank, "championTradeBuilt", story_seed, champion=name,
            count=len(trades), starters=len(final), points=f"{sum(p['points'] for p in trades):.2f}")
    if featured and len(featured["postseason"]) == 2 and len(winning_path) == 2:
        left, right = featured["postseason"]
        if left["week"] == title.week-1 and right["week"] == title.week:
            stories["featured"] = _story(bank, "lateAcquisitionPlayoffReturn", story_seed,
                champion=name, player=focus["name"], acquired=f"{focus_move[0]:%B} {focus_move[0].day}",
                semiPoints=f"{left['points']:.2f}", finalPoints=f"{right['points']:.2f}",
                total=f"{left['points']+right['points']:.2f}")
    rematches = [row for row in results if row["opponent"] == labels[runner_up]]
    if len(rematches) == 1:
        earlier = rematches[0]
        close = earlier["points"]-earlier["opposingPoints"]
        if 0 < close <= 3 and winning_points-losing_points >= 20:
            stories["rematch"] = _story(bank, "closeFirstMeetingDecisiveFinal", story_seed,
                champion=name, opponent=labels[runner_up], oldMargin=f"{close:.2f}", week=earlier["week"],
                finalMargin=f"{winning_points-losing_points:.2f}")
    leaders = starters[:3]
    leader_points = sum(row["points"] for row in leaders)
    if (len(starters) > 3 and all(not row["name"].startswith("Archived player ") for row in leaders)
            and winning_points > 0 and abs(sum(final.values())-winning_points) < .02):
        stories["finalScoring"] = _story(bank, "finalScoringShare", story_seed, champion=name,
            scorers=f"{leaders[0]['name']}, {leaders[1]['name']} and {leaders[2]['name']}",
            points=f"{leader_points:.2f}", total=f"{winning_points:.2f}", share=f"{leader_points/winning_points:.1%}")
    if retained:
        previous = next((row for row in prior_records if row["year"] == year-1), None)
        if previous:
            stories["lead"] = _story(bank, "championshipBuildArc", story_seed, champion=name,
                priorRecord=previous["record"], titleRecord=_record(results),
                retained=len(retained["retained"]), firstYear=retained["year"])
        stories["continuity"] = _story(bank, "championRosterTurnover", story_seed, champion=name,
            oldSize=retained["previousSize"], firstYear=retained["year"], titleYear=year,
            retained=len(retained["retained"]))
        returners = [row for row in retained["returningStarters"] if not row["name"].startswith("Archived player ")]
        if len(returners) == len(retained["returningStarters"]) and len(returners) >= 3:
            changes = sorted(returners, key=lambda row: row["after"]-row["before"], reverse=True)
            first, second = changes[:2]
            group_gain = sum(row["after"]-row["before"] for row in changes)
            two_gain = sum(row["after"]-row["before"] for row in (first, second))
            if second["after"] > second["before"] and group_gain > 0 and two_gain-group_gain >= 1:
                stories["continuity"] = _story(bank, "titleCoreBacksGain", story_seed, first=first["name"],
                    second=second["name"], twoGain=f"{two_gain:.2f}", groupGain=f"{group_gain:.2f}")
    if spend:
        first = next((row for row in spend["roundFlows"] if row["round"] == 1), None)
        later_net = sum(row["sent"]-row["received"] for row in spend["roundFlows"] if row["round"] in (2,3))
        if first and later_net > 0:
            angle = "titleCapitalBalancedFirsts" if first["received"] == first["sent"] else "pickCapitalFlow"
            stories["capital"] = _story(bank, angle, story_seed, champion=name, season=year,
                trades=spend["trades"], pickYears=f"{spend['firstYear']}–{str(spend['lastYear'])[-2:]}",
                firstsSent=first["sent"], firstsReceived=first["received"], laterNetOut=later_net)
    run = trailing_wins(results)
    stories["seasonRun"] = winning_run(bank, story_seed, name, run) or scorecard_story(bank, story_seed, name, results)
    # Look for a regular-season change whose entrant actually started the final.
    # Compare membership across complete adjacent boxes, never inferred depth order.
    changes = []
    boxes = {}
    for game in results:
        box = _lineup(season, champion, game["week"])
        boxes[game["week"]] = box if box and abs(sum(box.values()) - game["points"]) < .011 else {}
    deals = {f"{move[1]}-{move[2]}": move for move in moves or () if move[1] == league_id}
    for previous, current in zip(results, results[1:]):
        before, after = boxes[previous["week"]], boxes[current["week"]]
        for change in lineup_changes(before, after, names):
            pid = change["player_id"]
            if pid not in final:
                continue
            starter = first_lineup[f"sleeper:player:{pid}"]
            # Only attach a receipt to a start when this was the first observed
            # start and the deal preceded that game (Sleeper transaction leg).
            deal = deals.get(starter.get("receipt"))
            earlier_boxes = (box for week, box in boxes.items() if week < current["week"])
            leg = deal[-1].get("leg") if deal else None
            if type(leg) is int and 0 < leg < current["week"] and all(box and pid not in box for box in earlier_boxes):
                change["joined"] = deal[0].strftime("%B ") + str(deal[0].day)
            changes.append((bool(change.get("joined")), final[pid], current["week"], change))
    if changes:
        linked, final_points, week, change = max(changes, key=lambda row: row[:3])
        angle = "titleTradeToStart" if linked else "titleStarterChange" if change["changes"]==1 else "titleLineupShuffle"
        stories["lineupChange"] = _story(bank, angle, story_seed, team=name, week=week, prior=week-1,
                                         finalPoints=f"{final_points:.2f}", **change)
    if retained and featured and len(retained["returningStarters"]) >= 2:
        returners = retained["returningStarters"]
        featured_id = featured["player"]["id"]
        if all(row["id"] != featured_id for row in returners) and featured["player"]["points"] > 0:
            stories["closing"] = _story(bank, "championshipWhatCarries", story_seed,
                count=len(returners), corePoints=f"{sum(row['after'] for row in returners):.2f}",
                player=featured["player"]["name"], featuredPoints=f"{featured['player']['points']:.2f}")
    if runway and len(runway["young"]) >= 2 and len(runway["veteranBacks"]) >= 2 and runway["veteranShare"] is not None:
        first, second = runway["young"][:2]
        older_first, older_second = runway["veteranBacks"][:2]
        stories["runway"] = _story(bank, "championshipRepeatVeteranBackfield", story_seed,
            youngFirst=first["name"], youngSecond=second["name"],
            olderFirst=older_first["name"], olderSecond=older_second["name"],
            veteranPoints=f"{runway['veteranPoints']:.2f}", veteranShare=f"{runway['veteranShare']:.0%}")
    stories["final"] = _story(bank, "championshipFinal", story_seed, champion=name, opponent=labels[runner_up],
                              winnerScore=f"{winning_points:.2f}", loserScore=f"{losing_points:.2f}",
                              margin=f"{winning_points-losing_points:.2f}")
    return dict(season=year, leagueId=league_id, leagueName=league.get("name") or "League",
                version=VERSION, champion=name, runnerUp=labels[runner_up], record=_record(results),
                winningPoints=winning_points, losingPoints=losing_points, margin=round(winning_points-losing_points, 2),
                streak=streak, points=round(totals[champion], 2),
                allPlay=round(sum(r["allPlay"] for r in results), 2), timeline=timeline,
                weekly=results, playoffs=playoff, byes=byes, starters=starters, featured=featured, receipts=receipts,
                continuity=retained, capital=spend, chronology=chronology, finalists=comparison, runway=runway,
                scoringRanks=_scoring_ranks(seasons, labels_by_league, totals),
                leagueChampions=prior_champions, earlierTitle=earlier_title, investments=investments,
                contributions=contributions, finalComparison=final_comparison,
                stories={key:value for key,value in stories.items() if value}, hasAcquisitionHistory=moves is not None,
                evidenceThroughWeek=title.week,
                factsFingerprint=canonical_fingerprint(seasons, names, final_cutoff, runway))
