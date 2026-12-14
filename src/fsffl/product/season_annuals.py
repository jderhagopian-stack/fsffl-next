"""Season publications assembled from frozen preseason evidence or completed games."""
from collections import Counter
from datetime import UTC, datetime, time, timedelta
from dataclasses import replace

from fastapi import Depends, HTTPException
from pydantic import BaseModel

from fsffl.analytics.team import TeamAnalyticsView
from fsffl.forecast.late_start_snapshot import _schedule_coordinate
from fsffl.team_utility.utility import CalculatedCompetitiveState

from fsffl.persistence.contracts import ArtifactKey, ReusableArtifactRecord, canonical_fingerprint
from fsffl.providers.sleeper_live import SleeperLiveSource
from fsffl.state.matchups import completed_matchups

from .almanac_depth import depth_board, edit_franchise
from .franchise_identity import franchise_identities
from .almanac_leads import opening_stories
from .almanac_features import franchise_file, opening_chapters, opening_scouting_board
from .championship_edition import _asset_price, _owners, _path, _pick_key, _record, _regular_season, _transaction_time, playoff_rules
from .championship_routes import _admission, _final_cutoff, _linked_league, _read_season
from .league_atlas_preseason import read_preseason_baseline
from .periodical_stories import scorecard_story
from .report_storylines import almanac_question, narrative_bank, render_story, roster_decision, trailing_wins, winning_run
from .trade_report_names import franchise_labels
from .year_in_review import EDITORIAL_VERSION, compose_review, review_player_names


def preseason_issue(baseline, labels, views):
    rows = []
    bank = narrative_bank()
    question_usage = Counter()
    for team in sorted(baseline.teams, key=lambda t: (-t.expected_wins, t.team_id)):
        name = labels.get(team.team_id, team.team_id)
        row = dict(id=team.team_id, name=name, wins=team.expected_wins,
                   playoff=None if team.playoff_unavailability_reason else team.playoff_probability,
                   title=None if team.championship_unavailability_reason else team.championship_probability,
                   players=[], picks=None, story=None)
        facts = dict(team=name, wins=f"{team.expected_wins:.1f}")
        if row["title"] is not None:
            facts["title"] = f"{row['title']:.1%}"
        view = views.get(team.team_id)
        if (view and view.context.league_state_id == baseline.state_id
                and view.context.league_id == baseline.league_id and view.team_id == team.team_id):
            row["players"] = [dict(id=p.player_id, name=p.full_name, slot=p.projected_lineup_slot.value,
                                   points=p.season_fantasy_points_projection)
                              for p in view.players if p.projected_starter]
            rounds = Counter((p.pick.season, p.pick.round) for p in view.draft_picks)
            row["picks"] = [dict(year=y, round=r, count=n) for (y,r),n in sorted(rounds.items())]
            firsts = sum(count for (_, round_number), count in rounds.items() if round_number == 1)
            if firsts >= 2:
                facts["firsts"] = firsts
            for slot, key in (("FLEX", "flex"), ("SUPERFLEX", "sf")):
                starters = sorted(p["name"] for p in row["players"] if p["slot"] == slot and p["name"])
                if starters:
                    facts[key] = starters[0]
            positions = sorted(view.position_strengths, key=lambda p: (p.league_rank,p.position.value))
            if len(positions)>1 and positions[0].league_rank < positions[-1].league_rank:
                strong,weak = positions[0],positions[-1]
                facts.update(strong=strong.position.value, weak=weak.position.value,
                             strongRank=strong.league_rank, weakRank=weak.league_rank)
                row["story"] = render_story(bank,"positionContrast",(baseline.state_id,team.team_id),
                    team=name,strong=strong.position.value,weak=weak.position.value,
                    strongRank=strong.league_rank,weakRank=weak.league_rank)
        outlook = getattr(team, "calculated_competitive_state", None)
        if outlook and outlook.value != "unknown" and row["playoff"] is not None:
            row["competitiveState"] = outlook.value
            facts["playoffs"] = f"{row['playoff']:.1%}"
            row["outlookStory"] = almanac_question(bank, outlook.value,
                (baseline.league_id, baseline.season, team.team_id), facts, question_usage)
        rows.append(row)
    return dict(kind="preseason", season=baseline.season, asOf=baseline.state_as_of.date().isoformat(),
                stateId=baseline.state_id, teams=rows)


class OpeningTeam(BaseModel):
    team_id: str
    expected_wins: float
    playoff_probability: float | None
    playoff_unavailability_reason: str | None = None
    calculated_competitive_state: CalculatedCompetitiveState
    championship_probability: float | None = None
    championship_unavailability_reason: str = "Title odds unverified in this historical publication"


class OpeningBoard(BaseModel):
    league_id: str
    state_id: str
    season: int
    state_as_of: datetime
    teams: list[OpeningTeam]


def archived_preseason_issue(record, league_id, year, cutoff, labels):
    """Reuse the original outlook and assignments. Legacy championship semantics are unverified."""
    if not record or record["trials"] != 50_000:
        return None
    try:
        context = record["league_view"]["context"]
        as_of = datetime.fromisoformat(context["as_of"])
        if (context["league_id"] != league_id or context["league_state_id"] != record["scope_id"]
                or as_of.year != year or not as_of <= record["computed_at"] < cutoff):
            return None
        rows = record["league_view"]["teams"]
        ids = {r["team_id"] for r in rows}
        if not ids or ids != set(labels) or len(rows) != len(ids):
            return None
        views = {}
        inventory = []
        players_seen, picks_seen = set(), set()
        for raw in record["team_views"]:
            tid = raw["team_id"]
            if tid in views or tid not in ids or raw["context"] != context:
                return None
            # Read only fields used in this magazine from the historical schema.
            view = TeamAnalyticsView.model_validate(dict(team_id=tid, display_name=labels[tid],
                context=context, position_strengths=raw["position_strengths"],
                players=[{k:v for k,v in p.items() if k not in ("forecasts","value_profile")} for p in raw["players"]],
                draft_picks=[dict(pick=p["pick"]) for p in raw["draft_picks"]]))
            views[tid] = view
            row = next(r for r in rows if r["team_id"] == tid)
            if (raw["utility"]["team_id"] != tid or raw["utility"]["calculated_competitive_state"] != row["calculated_competitive_state"]
                    or len(view.players) != row["player_count"] or len(view.draft_picks) != row["draft_pick_count"]):
                return None
            roster = []
            for player in view.players:
                if player.player_id in players_seen:
                    return None
                players_seen.add(player.player_id)
                roster.append(dict(id=player.player_id,name=player.full_name,
                                   position=player.position.value,slot=player.roster_slot.value))
            picks = []
            for asset in view.draft_picks:
                pick = asset.pick
                if pick.league_id != league_id or pick.pick_id in picks_seen:
                    return None
                picks_seen.add(pick.pick_id)
                picks.append(dict(year=pick.season,round=pick.round,origin=labels[pick.original_team_id]))
            inventory.append(dict(id=tid,name=labels[tid],players=roster,picksKnown=True,
                                  picks=sorted(picks,key=lambda p:(p["year"],p["round"],p["origin"]))))
        if set(views) != ids:
            return None
        board = OpeningBoard(league_id=league_id, season=year,state_id=record["scope_id"],state_as_of=as_of,
            teams=[OpeningTeam.model_validate({k:v for k,v in r.items() if not k.startswith("championship_")}) for r in rows])
        issue = preseason_issue(board,labels,views)
        add_franchise_chapters(issue,views,{r["team_id"]:r.get("display_name",r["team_id"]) for r in rows},context.get("warnings",[]))
        issue["sourceTime"] = as_of.isoformat()
        issue["inventory"] = dict(asOf=issue["asOf"],teams=sorted(inventory,key=lambda t:t["name"].casefold()))
        issue["archivedOpening"] = True
        return issue
    except (ValueError,KeyError,TypeError):
        return None


def add_franchise_chapters(issue, views, aliases, warnings):
    chapters = opening_chapters(views,aliases,warnings)
    chapters["scouts"] = opening_scouting_board(views)
    issue["chapters"] = chapters
    ages = chapters["ages"]
    peak_share = max((a.get("wr30Share", 0) for a in ages.values()), default=0)
    chapters["depth"] = {tid: depth_board(view) for tid, view in views.items()}
    for team in issue["teams"]:
        age = ages.get(team["id"], {})
        view = views[team["id"]]
        waves = chapters["byes"].get(team["id"], [])
        profile = age if age.get("wr30Share") == peak_share else None
        feature = franchise_file(team, view, waves, receiver_profile=profile)
        if feature:
            team["feature"] = edit_franchise(feature, team, view, chapters["depth"][team["id"]], waves, profile)


def add_schedule(issue, opening_state, league_id, year, stamp, labels):
    if (opening_state and opening_state.league.league_id==league_id
            and opening_state.league.season==year and opening_state.as_of<=stamp
            and not opening_state.completed_through_week and not completed_matchups(opening_state)
            and {t.team_id for t in opening_state.teams}==set(labels)):
        rules = opening_state.league.rules
        if not rules.fantasy_regular_season_end_week:
            return
        games = [dict(week=g.week,left=g.team_a_id,right=g.team_b_id)
                 for g in opening_state.matchups if g.week<=rules.fantasy_regular_season_end_week
                 and g.team_a_id in labels and g.team_b_id in labels]
        issue["chapters"]["format"] = dict(playoffs=rules.playoff_team_count,
            weeks=rules.fantasy_regular_season_end_week,asOf=opening_state.as_of.date().isoformat(),
            slots={r.slot.value:r.count for r in rules.lineup},games=games)


def review_issue(season, *, magazine=False, names=None, kickoffs=None):
    rules = playoff_rules(season["league"])
    end = rules.round_weeks[0]-1
    labels = franchise_labels(season["users"], _owners(season), [r["roster_id"] for r in season["rosters"]])
    rows = []
    closest = None
    used_headlines = set()
    team_games = {}
    for rid, name in labels.items():
        games, totals = _regular_season(season, rid, end)
        for game in games:
            game["opponent"] = labels[game["opponent"]]
            margin = round(game["points"] - game["opposingPoints"],2)
            if margin > 0 and (closest is None or margin < closest["margin"]):
                closest = dict(team=name, margin=margin, **game)
        if magazine:
            team_games[str(rid)] = games
        wins = sum(g["won"] for g in games)
        ties = sum(g["tied"] for g in games)
        best = max(games, key=lambda g:g["points"])
        losses = [g for g in games if not g["won"] and not g["tied"]]
        toughest = max(losses,key=lambda g:g["points"],default=None)
        story = winning_run(narrative_bank(), (season["league"]["league_id"], rid), name, trailing_wins(games))
        if not story:
            story = scorecard_story(narrative_bank(),(season["league"]["league_id"],rid),name,games,used_headlines=used_headlines)
        rows.append(dict(id=str(rid),name=name,weekly=[g["points"] for g in games],record=_record(games),wins=wins,ties=ties,points=round(totals[rid],2),
                         allPlay=round(sum(g["allPlay"] for g in games),2),best=best,loss=toughest,story=story))
    rows.sort(key=lambda row:(-row["points"],row["id"]))
    path = _path(season,rules)
    final = None
    if path:
        g = path[-1]
        declared = (season["league"].get("metadata") or {}).get("latest_league_winner_roster_id")
        if declared is None or str(declared)==g.winner:
            final = dict(winner=labels[int(g.winner)],loser=labels[int(g.loser)],week=g.week,
                         points=max(g.left_points,g.right_points),against=min(g.left_points,g.right_points))
    hard_losses = [(row["loss"]["points"],row["id"],row) for row in rows if row["loss"]]
    hard_luck = None
    if hard_losses:
        _,_,team = max(hard_losses,key=lambda entry:entry[:2])
        g = team["loss"]
        hard_luck = render_story(narrative_bank(),"seasonHighLosingScore",season["league"]["league_id"],
            team=team["name"],opponent=g["opponent"],points=f"{g['points']:.2f}",
            against=f"{g['opposingPoints']:.2f}",week=g["week"])
    issue = dict(kind="review",closest=closest,hardLuck=hard_luck,season=int(season["league"]["season"]),weeks=end,teams=rows,final=final)
    if magazine and final:
        issue["editorial"] = compose_review(issue, season, team_games, names or {}, kickoffs or {}, path=path)
    return issue


def _review_kickoffs(source, year):
    """Conservative week boundaries from the existing dated NFL schedule."""
    weeks = {}
    try:
        rows = source.fetch_nfl_regular_season_schedule(season=year)
        for row in rows:
            week = int(row["week"])
            if not 1 <= week <= 18:
                return {}
            kickoff, day = _schedule_coordinate(row)
            # Sleeper provides dates, not times, for some historical seasons.
            # Do not credit acquisitions that closed on the first game date.
            # Use a conservative late bound when proving week separation.
            earliest = kickoff or datetime.combine(day, time.min, UTC)
            latest = (kickoff or datetime.combine(day, time.min, UTC)) + timedelta(days=1)
            weeks.setdefault(week, []).append((earliest, latest))
    except (AttributeError, OSError, ValueError, TypeError, KeyError):
        return {}
    first = {w:min(q[0] for q in rows) for w,rows in weeks.items()}
    last = {w:max(q[1] for q in rows) for w,rows in weeks.items()}
    # If dates overlap or the previous week is missing, the start is not
    # a reliable cutoff for a prior week's stint. Omit rather than guess.
    return {w:stamp for w,stamp in first.items() if w==1 or w-1 in last and last[w-1] <= stamp}


def offseason_deals(source, league, cutoff, names, *, ledger=False):
    """Selected two-team receipts from the opening ledger, closed before the cutoff."""
    try:
        lid = str(league["league_id"])
        dates = _final_cutoff(source, int(league["season"]), 1)
        if dates is None:
            return []
        cutoff = min(cutoff, dates)
        rosters = source.fetch_championship_evidence(lid,"rosters")
        owners = _owners({"rosters":rosters})
        labels = franchise_labels(source.fetch_championship_evidence(lid,"users"),owners,
                                  [r["roster_id"] for r in rosters])
        receipts = source.fetch_championship_evidence(lid,"transactions/1")
        rows = []
        seen = {}
        for row in receipts:
            receipt = row.get("transaction_id")
            if receipt in seen and seen[receipt] != row:
                return []
            seen[receipt] = row
        for receipt, row in seen.items():
            sides = row.get("roster_ids") or []
            close = _transaction_time(row)
            if not receipt or row.get("type")!="trade" or row.get("status")!="complete" or not close or close>=cutoff:
                continue
            if len(sides)<2 or len(set(sides))!=len(sides) or any(r not in labels for r in sides):
                continue
            move = (close,lid,receipt,sides[0],owners,row)
            if any(not _pick_key(move,pick) for pick in row.get("draft_picks") or []):
                continue
            if ledger:
                parties = [dict(name=labels[r], **_asset_price((close,lid,receipt,r,owners,row),names,labels)) for r in sides]
                received = sorted(a for party in parties for a in party["incoming"])
                sent = sorted(a for party in parties for a in party["outgoing"])
                if sent and sent==received and all(p["incoming"] or p["outgoing"] for p in parties):
                    rows.append(dict(id=receipt,date=close.date().isoformat(),closed=close.isoformat(),parties=parties))
                continue
            if len(sides)!=2:
                continue
            terms = _asset_price(move,names,labels)
            other = _asset_price((close,lid,receipt,sides[1],owners,row),names,labels)
            if not terms["incoming"] or not terms["outgoing"] or sorted(terms["incoming"])!=sorted(other["outgoing"]) or sorted(terms["outgoing"])!=sorted(other["incoming"]):
                continue
            story = None
            for index, incoming, outgoing in ((0,terms["incoming"],terms["outgoing"]),(1,terms["outgoing"],terms["incoming"])):
                if len(incoming)==1 and len(outgoing)>1:
                    story = render_story(narrative_bank(),"offseasonOneForMany",receipt,
                        buyer=labels[sides[index]], seller=labels[sides[1-index]],asset=incoming[0],count=len(outgoing))
            rows.append(dict(id=receipt,date=close.date().isoformat(),left=labels[sides[0]],right=labels[sides[1]],story=story,**terms))
        if ledger:
            return sorted(rows,key=lambda r:(r["closed"],r["id"]))
        return sorted(rows,key=lambda r:(len(r["incoming"])+len(r["outgoing"]),r["date"],r["id"]),reverse=True)[:2]
    except (OSError,KeyError,TypeError,ValueError):
        return []


def opening_inventory(state, league_id, season, cutoff, labels):
    """Describe holdings as recorded, independently of projection coverage."""
    if (state is None or state.league.league_id != league_id or state.league.season != season
            or state.as_of > cutoff or state.completed_through_week or completed_matchups(state)):
        return None
    names = {team.team_id: labels.get(team.team_id,team.display_name) for team in state.teams}
    players = {p.player_id: p for p in state.players}
    picks = {p.pick_id: p for p in state.draft_picks}
    holdings = {tid: [] for tid in names}
    for owner in state.pick_ownership:
        p = picks[owner.pick_id]
        holdings[owner.owner_team_id].append(dict(year=p.season, round=p.round, origin=names[p.original_team_id]))
    picks_known = bool(picks) and set(picks) == {o.pick_id for o in state.pick_ownership}
    if state.rookie_pick_window and state.rookie_pick_window.status == "unresolved":
        picks_known = False
    teams = []
    for team in state.team_states:
        roster = [dict(id=e.player_id, name=players[e.player_id].full_name,
                       position=players[e.player_id].position.value, slot=e.slot.value)
                  for e in team.roster]
        teams.append(dict(id=team.team_id,name=names[team.team_id], players=roster, picksKnown=picks_known,
                          picks=sorted(holdings[team.team_id], key=lambda p:(p["year"],p["round"],p["origin"]))))
    return dict(asOf=state.as_of.date().isoformat(), teams=sorted(teams, key=lambda t:t["name"].casefold()))


def install_season_annuals(app,store,persistence,require_user,source_factory=SleeperLiveSource, *, snapshot_store=None):
    @app.post("/api/reports/annual/{kind}/{year}")
    def generate(kind: str,year: int,user_id: str=Depends(require_user),edition: str="archive"):
        if edition not in ("archive", "magazine") or (kind != "review" and edition != "archive"):
            raise HTTPException(404,"Choose an available annual edition.")
        issue = load_issue(kind, year, user_id, magazine=edition=="magazine")
        if kind == "preseason" and issue.get("chapters"):
            return dict(issue, openingStories=opening_stories(issue), franchiseIdentities=franchise_identities(issue))
        return issue

    def load_issue(kind, year, user_id, *, magazine=False):
        version = EDITORIAL_VERSION if magazine else "v1"
        runtime = store.get(user_id)
        state = runtime.league_state
        if not state or kind not in ("preseason","review"):
            raise HTTPException(404,"Choose an annual for the connected league.")
        refs = [r.external_id for r in state.league.provider_refs if r.provider=="sleeper" and r.external_id.isdecimal()]
        if len(refs)!=1 or not state.league.season-11 <= year <= state.league.season:
            raise HTTPException(404,"Choose a season in the connected league.")
        if not _admission.acquire(blocking=False):
            raise HTTPException(429,"Another annual is opening. Try again shortly.")
        active = refs[0]
        historical = None
        known = None
        baseline = None

        def with_holdings(issue, league_id):
            cutoff_text = issue.get("inventoryCutoff")
            inventory = issue.get("inventory")
            if not inventory and cutoff_text and snapshot_store:
                cutoff = min(datetime.fromisoformat(cutoff_text), state.as_of)
                snapshot = snapshot_store.latest_at_or_before(league_id, cutoff)
                inventory = opening_inventory(snapshot, league_id, year, cutoff,issue.get("franchiseNames",{}))
            if not inventory:
                return issue
            teams = [dict(t, decision=roster_decision(t)) for t in inventory["teams"]]
            return dict(issue, inventory=dict(inventory, teams=teams))

        def opening_edition(league_id, labels, cutoff, deals, tape=None):
            reader = getattr(persistence, "get_opening_simulation", None)
            if not reader or not cutoff or not labels:
                return None
            record = reader(league_id, year, min(state.as_of, cutoff))
            issue = archived_preseason_issue(record,league_id,year,min(state.as_of,cutoff),labels)
            if issue:
                if snapshot_store:
                    stamp = datetime.fromisoformat(issue["sourceTime"])
                    add_schedule(issue,snapshot_store.latest_at_or_before(league_id,stamp),league_id,year,stamp,labels)
                issue["tradeTape"] = [r for r in tape or [] if datetime.fromisoformat(r["closed"]) < datetime.fromisoformat(issue["sourceTime"])]
                issue["deals"] = [d for d in deals if d["date"] < issue["asOf"]]
                issue = with_holdings(issue,league_id)
                key = ArtifactKey("season_annual_preseason_opening","account_league_season",
                                  canonical_fingerprint(user_id,league_id,year),"completed","v8")
                return dict(persistence.put_immutable_artifact(ReusableArtifactRecord(key,issue,state.as_of)).payload)
            return None

        try:
            link_key = ArtifactKey("season_annual_link", "account_league_season",
                                   canonical_fingerprint(user_id, active, year), "verified", "v1")
            link = persistence.get_reusable_artifact(link_key) if persistence else None
            known = active if year == state.league.season else (link.payload.get("leagueId") if link else None)
            if known and kind == "review" and persistence:
                retained = persistence.get_reusable_artifact(ArtifactKey("season_annual_review", "account_league_season",
                    canonical_fingerprint(user_id,known,year), "completed", version))
                if retained:
                    return dict(retained.payload)
            # A later frozen preseason publication supersedes a historical preview.
            # Historical editions can reopen from the account archive while offline.
            historical_key = ArtifactKey("season_annual_preseason_history","account_league_season",
                                         canonical_fingerprint(user_id,known,year),"completed","v2")
            if known and kind=="preseason" and persistence:
                canonical = state.league.league_id if known==active else f"sleeper:{known}"
                baseline = read_preseason_baseline(persistence,canonical,year)
                if baseline:
                    frozen_key = ArtifactKey("season_annual_preseason","account_league_season",
                        canonical_fingerprint(user_id,known,year),canonical_fingerprint(baseline.model_dump(mode="json")),"v8")
                    frozen = persistence.get_reusable_artifact(frozen_key)
                    if frozen:
                        return with_holdings(dict(frozen.payload),canonical)
                else:
                    opening = persistence.get_reusable_artifact(ArtifactKey("season_annual_preseason_opening",
                        "account_league_season",canonical_fingerprint(user_id,canonical,year),"completed","v8"))
                    if opening:
                        return dict(opening.payload)
                    historical = persistence.get_reusable_artifact(historical_key)
                    if historical:
                        old = dict(historical.payload)
                        if not getattr(persistence,"get_opening_simulation",None):
                            return with_holdings(old,canonical)
            source = source_factory(timeout_seconds=4)
            league = _linked_league(source,active,year) if year!=state.league.season or kind=="review" else None
            lid = str(league["league_id"]) if league else active
            if persistence and active != lid and not link:
                persistence.put_immutable_artifact(ReusableArtifactRecord(link_key, {"leagueId":lid}, datetime.now(UTC)))
            scope = canonical_fingerprint(user_id,lid,year)
            key = ArtifactKey("season_annual_"+kind,"account_league_season",scope,"completed",version)
            if kind=="review":
                saved = persistence.get_reusable_artifact(key) if persistence else None
                if saved:
                    return dict(saved.payload)
                complete = league.get("status") == "complete"
                raw = _read_season(source,league,scoreboard="full",transactions=magazine and complete)
                names = {ref.external_id:player.full_name for player in getattr(state,"players",())
                         for ref in player.provider_refs if ref.provider=="sleeper"} if magazine else {}
                if magazine and complete:
                    names = review_player_names(source,raw,playoff_rules(league).round_weeks[0]-1,names)
                kickoffs = _review_kickoffs(source,year) if magazine and raw["transactions"] is not None else {}
                issue = review_issue(raw, magazine=magazine and complete, names=names, kickoffs=kickoffs)
                editor = issue.get("editorial",{})
                archive_ready = not magazine or (
                    editor.get("starterCoverage") == editor.get("identityCoverage") == "verified" and
                    (editor.get("transactionCoverage") == "empty" or
                     editor.get("transactionCoverage") == editor.get("kickoffCoverage") == "verified")
                )
                if issue["final"] and persistence and archive_ready:
                    return dict(persistence.put_immutable_artifact(ReusableArtifactRecord(key,issue,datetime.now(UTC))).payload)
                return issue
            canonical = state.league.league_id if lid==active else f"sleeper:{lid}"
            baseline = read_preseason_baseline(persistence,canonical,year)
            names = {r.external_id:p.full_name for p in state.players for r in p.provider_refs if r.provider=="sleeper"}
            if not baseline:
                league = league or _linked_league(source, active, year)
                opener = _final_cutoff(source,year,1)
                labels = {}
                deals = None
                if getattr(persistence,"get_opening_simulation",None):
                    try:
                        roster = source.fetch_championship_evidence(lid,"rosters")
                        mapped = franchise_labels(source.fetch_championship_evidence(lid,"users"),
                                                  _owners({"rosters":roster}),[r["roster_id"] for r in roster])
                        labels = {f"{canonical}:team:{r}":name for r,name in mapped.items()}
                    except (KeyError, TypeError, ValueError, OSError):
                        labels = {}
                    deals = offseason_deals(source,league,state.as_of,names)
                    opening = opening_edition(canonical,labels,opener,deals,offseason_deals(source,league,state.as_of,names,ledger=True))
                    if opening:
                        return opening
                previous = league.get("previous_league_id")
                if not previous:
                    raise ValueError("This league has no saved preseason outlook or linked prior season.")
                prior = _linked_league(source,str(previous),year-1)
                prior_key = ArtifactKey("season_annual_review","account_league_season",
                    canonical_fingerprint(user_id,str(prior["league_id"]),year-1),"completed","v1")
                saved = persistence.get_reusable_artifact(prior_key) if persistence else None
                history = dict(saved.payload) if saved else review_issue(
                    _read_season(source,prior,scoreboard="full",transactions=False))
                issue = dict(kind="preseason-history", season=year, previousSeason=year-1,
                            weeks=history["weeks"], teams=history["teams"], final=history["final"],
                            deals=deals if deals is not None else offseason_deals(source,league,state.as_of,names))
                if labels:
                    issue["franchiseNames"] = labels
                elif snapshot_store:
                    try:
                        archived_rosters = source.fetch_championship_evidence(lid,"rosters")
                        labels = franchise_labels(source.fetch_championship_evidence(lid,"users"),
                            _owners({"rosters":archived_rosters}),[r["roster_id"] for r in archived_rosters])
                        issue["franchiseNames"] = {f"{canonical}:team:{r}":name for r,name in labels.items()}
                    except (KeyError, TypeError, ValueError, OSError):
                        pass
                if opener:
                    issue["inventoryCutoff"] = opener.isoformat()
                issue = with_holdings(issue,canonical)
                if persistence and issue["deals"] and (year<state.league.season or (state.completed_through_week or 0)>0):
                    archive_key = ArtifactKey("season_annual_preseason_history","account_league_season",scope,"completed","v2")
                    persistence.put_immutable_artifact(ReusableArtifactRecord(archive_key,issue,state.as_of))
                return issue
            key = ArtifactKey("season_annual_preseason","account_league_season",scope,
                              canonical_fingerprint(baseline.model_dump(mode="json")),"v8")
            saved = persistence.get_reusable_artifact(key)
            if saved:
                return with_holdings(dict(saved.payload),canonical)
            users=source.fetch_championship_evidence(lid,"users")
            rosters=source.fetch_championship_evidence(lid,"rosters")
            labels=franchise_labels(users,_owners({"rosters":rosters}),[r["roster_id"] for r in rosters])
            labels={f"{canonical}:team:{r}":name for r,name in labels.items()}
            sim=runtime.simulation_analytics
            views={v.team_id:v for v in sim.team_views} if sim and state.state_id==baseline.state_id else {}
            issue=preseason_issue(baseline,labels,views)
            issue["franchiseNames"] = labels
            issue["inventoryCutoff"] = baseline.state_as_of.isoformat()
            issue["deals"] = offseason_deals(source,{"league_id":lid,"season":year},baseline.state_as_of,names)
            team_ids = {t.team_id for t in baseline.teams}
            if set(views)==team_ids and team_ids and all(
                    v.context.league_id==canonical and v.context.league_state_id==baseline.state_id for v in views.values()):
                inventory = opening_inventory(state,canonical,year,baseline.state_as_of,labels)
                if inventory:
                    issue["inventory"] = inventory
                    add_franchise_chapters(issue,views,{tid:v.display_name for tid,v in views.items()},
                                           [w.model_dump(mode="json") for w in sim.league_view.context.warnings])
                    add_schedule(issue,state,canonical,year,baseline.state_as_of,labels)
                    issue["tradeTape"] = offseason_deals(source,{"league_id":lid,"season":year},baseline.state_as_of,names,ledger=True)
            issue = with_holdings(issue,canonical)
            if issue["teams"] and all(t["picks"] is not None for t in issue["teams"]):
                persistence.put_immutable_artifact(ReusableArtifactRecord(key,issue,baseline.state_as_of))
            return issue
        except (ValueError,KeyError,OSError,TypeError) as exc:
            if kind == "preseason" and persistence and known:
                if baseline:
                    previous = ArtifactKey("season_annual_preseason","account_league_season",
                        canonical_fingerprint(user_id,known,year),canonical_fingerprint(baseline.model_dump(mode="json")),"v2")
                else:
                    previous = ArtifactKey("season_annual_preseason_opening","account_league_season",
                        canonical_fingerprint(user_id,state.league.league_id if known==active else f"sleeper:{known}",year),"completed","v3")
                for version in ("v7", "v6", "v5", "v4", previous.model_version):
                    retained = persistence.get_reusable_artifact(replace(previous, model_version=version))
                    if retained:
                        return dict(retained.payload)
                if historical:
                    return dict(historical.payload)
                old_key = ArtifactKey("season_annual_preseason_history","account_league_season",
                    canonical_fingerprint(user_id,known,year),"completed","v1")
                if baseline:
                    old_key = ArtifactKey("season_annual_preseason","account_league_season",
                        canonical_fingerprint(user_id,known,year),canonical_fingerprint(baseline.model_dump(mode="json")),"v1")
                old = persistence.get_reusable_artifact(old_key)
                if old:
                    return dict(old.payload)
            raise HTTPException(409,str(exc) if type(exc) is ValueError else "The season archive could not be verified.") from exc
        finally:
            _admission.release()
