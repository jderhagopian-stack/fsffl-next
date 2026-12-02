"""Build one season magazine from completed scores and transaction receipts."""
from collections import defaultdict
from datetime import UTC, datetime
from math import isfinite
from types import SimpleNamespace

from fsffl.persistence.contracts import canonical_fingerprint
from fsffl.providers.sleeper_bracket import championship_path
from fsffl.state.postseason import verified_path
from fsffl.team_utility.simulation import resolved_playoff_rules_from_league_state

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


def _regular_season(season, roster, end):
    results = []
    point_totals = defaultdict(float)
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
        for rid, score in scores.items():
            point_totals[rid] += score
        points = scores[roster]
        opponent, opposing_points = next(
            (right if left[0] == roster else left) for left, right in fixtures.values()
            if roster in (left[0], right[0])
        )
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


def _lineage(moves, focus_move, names, acquired_player):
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
                                    players=acquired, laterDate=move[0].date().isoformat(), laterPlayer=acquired_player)
            if pick.get("owner_id") == roster:
                held[key] = (move, pick)
    return None


def _story(bank, angle, seed, **facts):
    pool = bank.get(angle, ())
    if not pool:
        return None
    index = int(canonical_fingerprint(seed, angle)[:8], 16) % len(pool)
    headline, body = pool[index].format(**facts).split("\n", 1)
    return dict(headline=headline, body=body)


def build_championship(seasons, names, bank, *, final_cutoff):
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
    prior_records = []
    owner = _owners(season).get(champion)
    if owner:
        for prior in reversed(seasons[1:]):
            roster_ids = [rid for rid, oid in _owners(prior).items() if oid == owner]
            if len(roster_ids) != 1 or not prior["weeks"]:
                continue
            try:
                prior_rules = playoff_rules(prior["league"])
                data, points = _regular_season(prior, roster_ids[0], prior_rules.round_weeks[0]-1)
            except ValueError:
                continue
            prior_records.append(dict(year=int(prior["league"]["season"]), record=_record(data),
                                      points=round(points[roster_ids[0]], 2),
                                      wins=sum(row["won"] for row in data)))
    timeline = [*prior_records, dict(year=year, record=_record(results),
                        points=round(totals[champion], 2), wins=sum(row["won"] for row in results))]
    playoff = []
    for game in path:
        left, right = int(game.left), int(game.right)
        playoff.append(dict(week=game.week, left=labels[left], right=labels[right],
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
    moves = _moves(seasons, owner, final_cutoff) if owner and final_cutoff else None
    starters, receipts = _starter_routes(moves, final, names, labels_by_league)
    focus = next((p for p in starters if p.get("receipt") and not p["name"].startswith("Archived player ")), None)
    featured = None
    if focus:
        receipt = next(row for row in receipts if row["id"] == focus["receipt"])
        focus_move = next(move for move in moves if f"{move[1]}-{move[2]}" == receipt["id"])
        points = [(row["week"], _lineup(season, champion, row["week"]).get(focus["id"].rsplit(":", 1)[-1]))
                  for row in winning_path]
        featured = dict(**receipt, player=focus, postseason=[{"week": week, "points": pts}
                        for week, pts in points if pts is not None],
                        lineage=_lineage(moves, focus_move, names, focus["name"]))
    story_seed = (league_id, year)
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
    stories["final"] = _story(bank, "championshipFinal", story_seed, champion=name, opponent=labels[runner_up],
                              winnerScore=f"{winning_points:.2f}", loserScore=f"{losing_points:.2f}",
                              margin=f"{winning_points-losing_points:.2f}")
    return dict(season=year, leagueId=league_id, leagueName=league.get("name") or "League",
                version=VERSION, champion=name, runnerUp=labels[runner_up], record=_record(results),
                winningPoints=winning_points, losingPoints=losing_points, margin=round(winning_points-losing_points, 2),
                streak=streak, points=round(totals[champion], 2),
                allPlay=round(sum(r["allPlay"] for r in results), 2), timeline=timeline,
                weekly=results, playoffs=playoff, byes=byes, starters=starters, featured=featured, receipts=receipts,
                stories={key:value for key,value in stories.items() if value}, hasAcquisitionHistory=moves is not None,
                evidenceThroughWeek=title.week,
                factsFingerprint=canonical_fingerprint(seasons, names, final_cutoff))
