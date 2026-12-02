"""Season publications assembled from frozen preseason evidence or completed games."""
from collections import Counter
from datetime import UTC, datetime

from fastapi import Depends, HTTPException

from fsffl.persistence.contracts import ArtifactKey, ReusableArtifactRecord, canonical_fingerprint
from fsffl.providers.sleeper_live import SleeperLiveSource

from .championship_edition import _asset_price, _owners, _path, _pick_key, _record, _regular_season, _transaction_time, playoff_rules
from .championship_routes import _admission, _final_cutoff, _linked_league, _read_season
from .league_atlas_preseason import read_preseason_baseline
from .report_storylines import narrative_bank, render_story, trailing_wins, winning_run
from .trade_report_names import franchise_labels


def preseason_issue(baseline, labels, views):
    rows = []
    bank = narrative_bank()
    for team in sorted(baseline.teams, key=lambda t: (-t.expected_wins, t.team_id)):
        name = labels.get(team.team_id, team.team_id)
        row = dict(id=team.team_id, name=name, wins=team.expected_wins,
                   playoff=None if team.playoff_unavailability_reason else team.playoff_probability,
                   title=None if team.championship_unavailability_reason else team.championship_probability,
                   players=[], picks=None, story=None)
        view = views.get(team.team_id)
        if (view and view.context.league_state_id == baseline.state_id
                and view.context.league_id == baseline.league_id and view.team_id == team.team_id):
            row["players"] = [dict(id=p.player_id, name=p.full_name, slot=p.projected_lineup_slot.value,
                                   points=p.season_fantasy_points_projection)
                              for p in view.players if p.projected_starter]
            rounds = Counter((p.pick.season, p.pick.round) for p in view.draft_picks)
            row["picks"] = [dict(year=y, round=r, count=n) for (y,r),n in sorted(rounds.items())]
            positions = sorted(view.position_strengths, key=lambda p: (p.league_rank,p.position.value))
            if len(positions)>1 and positions[0].league_rank < positions[-1].league_rank:
                strong,weak = positions[0],positions[-1]
                row["story"] = render_story(bank,"positionContrast",(baseline.state_id,team.team_id),
                    team=name,strong=strong.position.value,weak=weak.position.value,
                    strongRank=strong.league_rank,weakRank=weak.league_rank)
        rows.append(row)
    return dict(kind="preseason", season=baseline.season, asOf=baseline.state_as_of.date().isoformat(),
                stateId=baseline.state_id, teams=rows)


def review_issue(season):
    rules = playoff_rules(season["league"])
    end = rules.round_weeks[0]-1
    labels = franchise_labels(season["users"], _owners(season), [r["roster_id"] for r in season["rosters"]])
    rows = []
    closest = None
    for rid, name in labels.items():
        games, totals = _regular_season(season, rid, end)
        for game in games:
            game["opponent"] = labels[game["opponent"]]
            margin = round(game["points"] - game["opposingPoints"],2)
            if margin > 0 and (closest is None or margin < closest["margin"]):
                closest = dict(team=name, margin=margin, **game)
        wins = sum(g["won"] for g in games)
        ties = sum(g["tied"] for g in games)
        best = max(games, key=lambda g:g["points"])
        losses = [g for g in games if not g["won"] and not g["tied"]]
        toughest = max(losses,key=lambda g:g["points"],default=None)
        story = winning_run(narrative_bank(), (season["league"]["league_id"], rid), name, trailing_wins(games))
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
    return dict(kind="review",closest=closest,hardLuck=hard_luck,season=int(season["league"]["season"]),weeks=end,teams=rows,final=final)


def offseason_deals(source, league, cutoff, names):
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
            if len(set(sides))!=2 or len(sides)!=2 or any(r not in labels for r in sides):
                continue
            move = (close,lid,receipt,sides[0],owners,row)
            if any(not _pick_key(move,pick) for pick in row.get("draft_picks") or []):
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
        return sorted(rows,key=lambda r:(len(r["incoming"])+len(r["outgoing"]),r["date"],r["id"]),reverse=True)[:2]
    except (OSError,KeyError,TypeError,ValueError):
        return []


def install_season_annuals(app,store,persistence,require_user,source_factory=SleeperLiveSource):
    @app.post("/api/reports/annual/{kind}/{year}")
    def generate(kind: str,year: int,user_id: str=Depends(require_user)):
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
        try:
            link_key = ArtifactKey("season_annual_link", "account_league_season",
                                   canonical_fingerprint(user_id, active, year), "verified", "v1")
            link = persistence.get_reusable_artifact(link_key) if persistence else None
            known = active if year == state.league.season else (link.payload.get("leagueId") if link else None)
            if known and kind == "review" and persistence:
                retained = persistence.get_reusable_artifact(ArtifactKey("season_annual_review", "account_league_season",
                    canonical_fingerprint(user_id,known,year), "completed", "v1"))
                if retained:
                    return dict(retained.payload)
            # A later frozen preseason publication supersedes a historical preview.
            # Historical editions can reopen from the account archive while offline.
            historical_key = ArtifactKey("season_annual_preseason_history","account_league_season",
                                         canonical_fingerprint(user_id,known,year),"completed","v1")
            if known and kind=="preseason" and persistence:
                canonical = state.league.league_id if known==active else f"sleeper:{known}"
                baseline = read_preseason_baseline(persistence,canonical,year)
                if baseline:
                    frozen_key = ArtifactKey("season_annual_preseason","account_league_season",
                        canonical_fingerprint(user_id,known,year),canonical_fingerprint(baseline.model_dump(mode="json")),"v1")
                    frozen = persistence.get_reusable_artifact(frozen_key)
                    if frozen:
                        return dict(frozen.payload)
                else:
                    historical = persistence.get_reusable_artifact(historical_key)
                    if historical:
                        return dict(historical.payload)
            source = source_factory(timeout_seconds=4)
            league = _linked_league(source,active,year) if year!=state.league.season or kind=="review" else None
            lid = str(league["league_id"]) if league else active
            if persistence and active != lid and not link:
                persistence.put_immutable_artifact(ReusableArtifactRecord(link_key, {"leagueId":lid}, datetime.now(UTC)))
            scope = canonical_fingerprint(user_id,lid,year)
            key = ArtifactKey("season_annual_"+kind,"account_league_season",scope,"completed","v1")
            if kind=="review":
                saved = persistence.get_reusable_artifact(key) if persistence else None
                if saved:
                    return dict(saved.payload)
                issue = review_issue(_read_season(source,league,scoreboard="full",transactions=False))
                if issue["final"] and persistence:
                    return dict(persistence.put_immutable_artifact(ReusableArtifactRecord(key,issue,datetime.now(UTC))).payload)
                return issue
            canonical = state.league.league_id if lid==active else f"sleeper:{lid}"
            baseline = read_preseason_baseline(persistence,canonical,year)
            names = {r.external_id:p.full_name for p in state.players for r in p.provider_refs if r.provider=="sleeper"}
            if not baseline:
                league = league or _linked_league(source, active, year)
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
                            deals=offseason_deals(source,league,state.as_of,names))
                if persistence and issue["deals"] and (year<state.league.season or (state.completed_through_week or 0)>0):
                    archive_key = ArtifactKey("season_annual_preseason_history","account_league_season",scope,"completed","v1")
                    return dict(persistence.put_immutable_artifact(ReusableArtifactRecord(archive_key,issue,state.as_of)).payload)
                return issue
            key = ArtifactKey("season_annual_preseason","account_league_season",scope,
                              canonical_fingerprint(baseline.model_dump(mode="json")),"v1")
            saved = persistence.get_reusable_artifact(key)
            if saved:
                return dict(saved.payload)
            users=source.fetch_championship_evidence(lid,"users")
            rosters=source.fetch_championship_evidence(lid,"rosters")
            labels=franchise_labels(users,_owners({"rosters":rosters}),[r["roster_id"] for r in rosters])
            labels={f"{canonical}:team:{r}":name for r,name in labels.items()}
            sim=runtime.simulation_analytics
            views={v.team_id:v for v in sim.team_views} if sim and state.state_id==baseline.state_id else {}
            issue=preseason_issue(baseline,labels,views)
            issue["deals"] = offseason_deals(source,{"league_id":lid,"season":year},baseline.state_as_of,names)
            if issue["teams"] and all(t["picks"] is not None for t in issue["teams"]):
                return dict(persistence.put_immutable_artifact(ReusableArtifactRecord(key,issue,baseline.state_as_of)).payload)
            return issue
        except (ValueError,KeyError,OSError,TypeError) as exc:
            raise HTTPException(409,str(exc) if type(exc) is ValueError else "The season archive could not be verified.") from exc
        finally:
            _admission.release()
