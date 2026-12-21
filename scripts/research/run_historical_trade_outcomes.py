"""Run the private FSFFL archive study offline. Outputs include tenant-private facts."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import UTC, datetime
from hashlib import sha256
import json
from itertools import product
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

from fsffl.behavioral.sleeper_history import normalize_sleeper_behavior_transaction
from scripts.research.historical_trade_outcomes import season_panel, within_group_slope, trace_pick_returns
from tests.historical_archive_context_fixture import DECLARED_FRANCHISES, declared_archive_context_inputs
from fsffl.providers.sleeper_historical_pick_inventory import sleeper_linear_draft_allotment


def load(path):
    return json.loads(path.read_bytes())


def asset_key(asset):
    return asset.asset_ref + (f"={asset.faab_amount}" if asset.kind == "faab" else "")


def canonical_receipts(season):
    league = season["league"]
    owners = {r["roster_id"]: r["owner_id"] for r in season["rosters"]}
    events = {}
    for tx in season["transactions"]:
        if tx["type"] != "trade" or tx["status"] != "complete":
            continue
        ident = tx["transaction_id"]
        legs = normalize_sleeper_behavior_transaction(
            tx, family_id="pinned-retrospective-fixture", league_external_id=league["league_id"],
            season=int(league["season"]), owner_by_roster=owners, player_positions={})
        digest = sha256(json.dumps(tx, separators=(",", ":"), sort_keys=True).encode()).hexdigest()
        if ident in events or set(tx["roster_ids"]) != {leg.roster_id for leg in legs}:
            raise ValueError("duplicate or incomplete raw trade")
        events[ident] = [dict(id=ident, team=leg.roster_id, digest=digest,
                              created=datetime.fromtimestamp(tx["created"]/1000, UTC).isoformat(),
                              completed=datetime.fromtimestamp(tx["status_updated"]/1000, UTC).isoformat(),
                              gets=sorted(map(asset_key, leg.acquired)), sends=sorted(map(asset_key, leg.disposed)))
                         for leg in legs]
    return events


def join_retained(events, path):
    grouped = defaultdict(list)
    expected = {f"r{team}.json" for team,_ in DECLARED_FRANCHISES}
    files = sorted(path.glob("r[0-9]*.json"))
    if {f.name for f in files} != expected:
        raise ValueError("all signed franchise receipt files are required")
    for file in files:
        sides, independent = load(file)
        def identity(row):
            return row["id"], row["team"], tuple(sorted(row["gets"])), tuple(sorted(row["sends"]))
        if Counter(map(identity, sides)) != Counter(map(identity, independent)):
            raise ValueError("owner leg disagrees with behavioral receipt")
        for row in sides:
            grouped[row["id"]].append(row)
    for ident, sides in grouped.items():
        if ident in events:
            old = events[ident]
            if ({s["digest"] for s in old} != {s["digest"] for s in sides} or
                {datetime.fromisoformat(s["completed"]) for s in old} !=
                {datetime.fromisoformat(s["completed"]) for s in sides} or
                Counter(map(identity, old)) != Counter(map(identity, sides))):
                raise ValueError("retained and original receipt disagree")
        events[ident] = sides


def week_locks(path):
    starts = {}
    for game in csv.DictReader(path.open()):
        if game["game_type"] != "REG" or not game["gametime"]:
            continue
        key = int(game["season"]), int(game["week"])
        instant = datetime.fromisoformat(game["gameday"]+"T"+game["gametime"]).replace(tzinfo=ZoneInfo("America/New_York"))
        starts[key] = min(instant, starts.get(key, instant))
    return starts


def submitted_stints(trade, txs, year, end, matchups, locks):
    """Same-season observed scoring during first uninterrupted ownership stint.

    Omit the entire transaction week if already started. Stop before any week
    containing a subsequent disposition. Record missing receipts separately.
    """
    rows = []
    for leg in trade:
        team = leg["team"]
        start = datetime.fromisoformat(leg["completed"])
        for key in leg["gets"]:
            if not key.startswith("sleeper:player:"):
                continue
            player = key.split(":")[-1]
            exits = [datetime.fromtimestamp(t["status_updated"]/1000,UTC) for t in txs
                     if t["status"]=="complete" and (t["drops"] or {}).get(player)==team
                     and t["status_updated"] > start.timestamp()*1000 + 0.5]
            stop = min(exits, default=None)
            weeks = starts = missing = 0
            roster_points = submitted = 0.
            for week in range(1, end+1):
                lock = locks[year,week]
                if start >= lock:
                    continue
                if stop and stop < locks[year,week+1]:
                    break
                row, = [m for m in matchups[str(week)] if m["roster_id"]==team]
                if player not in (row["players"] or []) or player not in (row["players_points"] or {}):
                    missing += 1
                    continue
                weeks += 1
                roster_points += row["players_points"][player]
                if player in row["starters"]:
                    starts += 1
                    index = row["starters"].index(player)
                    if row["starters_points"][index] is None:
                        raise ValueError("missing submitted starter score")
                    submitted += row["starters_points"][index]
            rows.append(dict(transaction=leg["id"],team=team,player=player,observed_weeks=weeks,
                             starts=starts,unverified_weeks=missing,
                             player_points=round(roster_points,2) if weeks else None,
                             submitted_points=round(submitted,2) if weeks else None))
    return rows


def run(archive, receipts, saved):
    archive_file = archive/"league_history.json"
    if sha256(archive_file.read_bytes()).hexdigest() != "ada677ebe341bed692f0b58456606df54499e9fece2f2c6550494ddab44a7595":
        raise ValueError("fixture crosswalk requires the pinned archive")
    history = load(archive_file)
    declared, _, drafts = declared_archive_context_inputs(history,observed=datetime(2026,11,17,tzinfo=UTC),
        source_revision="git-blob:e18c01bf25f58c5dfe3d0802f53de484ea257ca1")
    selections = {}
    for draft in drafts:
        data = declared[draft.season]
        _, bindings = sleeper_linear_draft_allotment(data,draft_id=draft.draft_id,purpose="rookie",
            purpose_source_ref=draft.purpose_source_ref,roster_identity_source_ref=draft.roster_identity_source_ref)
        entry, = [entry for entry in data["drafts"] if entry["draft"]["draft_id"] == draft.draft_id]
        if entry["draft"]["status"] != "complete":
            continue
        for pick in entry["picks"]:
            key = "sleeper:pick:" + bindings[(draft.draft_id,pick["round"],pick["draft_slot"])]
            if key in selections:
                raise ValueError("duplicate board assignment")
            selections[key] = dict(player=pick["player_id"],pick_no=pick["pick_no"],holder=pick["roster_id"],
                                   draft=draft.draft_id)

    locks = week_locks(archive/"nfl-games.csv")
    state = load(saved)["payload"]
    panel, ledger, stints, timing = [], [], [], []
    franchises = {int(k):v for k,v in DECLARED_FRANCHISES}
    for season in sorted(history,key=lambda s:s["league"]["season"]):
        league = season["league"]
        y = int(league["season"])
        events = canonical_receipts(season)
        raw_ids = set(events)
        full = league["status"]=="complete"
        if full:
            end = league["settings"]["playoff_week_start"]-1
            matches = load(archive/f"matchups-{y}.json")
            games = []
            for w in range(1,end+1):
                groups = defaultdict(list)
                for team in matches[str(w)]:
                    groups[team["matchup_id"]].append(team)
                for a,b in groups.values():
                    games.append((w,a["roster_id"],b["roster_id"],a["points"],b["points"]))
        else:
            if state["league"]["league_id"] != "sleeper:"+league["league_id"]:
                raise ValueError("unrelated saved season")
            join_retained(events,receipts)
            end = state["completed_through_week"]
            games = [(g["week"],int(g["team_a_id"].split(":")[-1]),int(g["team_b_id"].split(":")[-1]),
                      g["team_a_points"],g["team_b_points"]) for g in state["matchups"]]
        participations = []
        for ident,sides in sorted(events.items()):
            acquired = Counter(k for s in sides for k in s["gets"])
            if acquired != Counter(k for s in sides for k in s["sends"]):
                raise ValueError("unbalanced normalized transfers")
            if len({s["completed"] for s in sides}) != 1 or len({s["digest"] for s in sides}) != 1:
                raise ValueError("conflicting completion evidence")
            if not full and datetime.fromisoformat(sides[0]["completed"]) > datetime.fromisoformat(state["as_of"]):
                raise ValueError("trade after partial-season cutoff")
            participations.append((ident,[s["team"] for s in sides]))
            ledger.append(dict(season=y,transaction=ident,legs=sides,original_bytes=ident in raw_ids))
            if full:
                stints.extend(submitted_stints(sides,season["transactions"],y,end,matches,locks))
        teams = season_panel(season=y,franchises=franchises,games=games,events=participations,through_week=end)
        if full and end >= 10:
            # Exposure closes before observed outcomes begin. Only initial
            # strength from weeks 1-4 enters the improvement comparison.
            early = season_panel(season=y,franchises=franchises,games=games,
                                 events=[],through_week=4)
            late_games = [(w-9,a,b,pa,pb) for w,a,b,pa,pb in games if w>=10]
            exposure = [(ident,teams) for ident,teams in participations
                        if locks[y,5] <= datetime.fromisoformat(events[ident][0]["completed"]) < locks[y,10]]
            late = season_panel(season=y,franchises=franchises,games=late_games,
                                events=exposure,through_week=end-9)
            for pre,post in zip(early,late,strict=True):
                timing.append({**post,"ppg_change":post["ppg"]-pre["ppg"],
                    "all_play_change":post["all_play"]-pre["all_play"],
                    "win_pct_change":post["win_pct"]-pre["win_pct"]})
        standings = {franchises[r["roster_id"]]:r["settings"] for r in season["rosters"]}
        for row in teams:
            row["complete_season"] = full
            if full:
                official = standings[row["franchise"]]
                if (abs(row["points"] - official["fpts"] - official["fpts_decimal"]/100) > 1e-7
                    or abs(row["win_pct"]*end - official["wins"] - official["ties"]/2) > 1e-7):
                    raise ValueError("weekly results disagree with final regular-season standings")
                row["max_pf"] = official["ppts"] + official["ppts_decimal"]/100 if all(
                    official.get(k) is not None for k in ("ppts","ppts_decimal")) else None
        panel.extend(teams)
    complete = [r for r in panel if r["complete_season"]]
    busy = Counter()
    for row in complete:
        busy[row["franchise"]] += row["trades"]
    high = {f for f,n in busy.items() if n==max(busy.values())}
    estimates = {}
    for metric in ("win_pct","ppg","all_play"):
        estimates[metric] = dict(within_season=within_group_slope(complete,metric,"season"),
            within_franchise=within_group_slope(complete,metric,"franchise"),
            exclude_most_active=within_group_slope([r for r in complete if r["franchise"] not in high],metric,"season"),
            omit_year={year:within_group_slope([r for r in complete if r["season"]!=year],metric,"season")
                       for year in sorted({r["season"] for r in complete})})
    # Four completed seasons permit exhaustive resampling of season blocks.
    # This describes sensitivity to the observed years; it is not a causal interval.
    years = sorted({r["season"] for r in complete})
    for metric, stats in estimates.items():
        slopes = sorted(within_group_slope([r for year in draw for r in complete if r["season"] == year],
                                           metric, "season") for draw in product(years,repeat=len(years)))
        stats["season_block_resampling_middle_95"] = [slopes[int(.025*len(slopes))], slopes[int(.975*len(slopes))]]
    paths = trace_pick_returns(ledger)
    terminals = {k: selections.get(k) for k in paths}
    return dict(midseason_franchises=timing,midseason_associations={k:within_group_slope(timing,k,"season") for k in ("ppg_change","all_play_change","win_pct_change")},pick_transfers=paths,observed_draft_selections=terminals,version="historical-realized-panel-v1",ledger=ledger,franchises=panel,
                submitted_stints=stints,associations=estimates)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("archive","receipts","state","output"):
        parser.add_argument("--"+arg,type=Path,required=True)
    args = parser.parse_args()
    result = run(args.archive,args.receipts,args.state)
    with NamedTemporaryFile(mode="w",dir=args.output.parent,delete=False) as temp:
        staging = Path(temp.name)
        try:
            json.dump(result,temp,sort_keys=True,separators=(",",":"))
            temp.write("\n")
            temp.flush()
            staging.replace(args.output)
        finally:
            staging.unlink(missing_ok=True)
