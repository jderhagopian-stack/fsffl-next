"""Explicit generation and immutable archive for connected-league magazines."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, time
from math import isfinite
from threading import BoundedSemaphore

from fastapi import Depends, HTTPException

from fsffl.forecast.late_start_snapshot import _schedule_coordinate
from fsffl.persistence.contracts import ArtifactKey, ReusableArtifactRecord, canonical_fingerprint
from fsffl.providers.sleeper_live import SleeperLiveSource
from fsffl.providers.trade_report_results import weekly_player_bios

from .report_storylines import narrative_bank as _narratives
from .championship_edition import _transaction_time, _with_archived_activity, _owners, build_championship, playoff_rules, regular_end_week, regular_rank_panel
from .trade_report_names import franchise_labels

_admission = BoundedSemaphore(1)


def _linked_league(source, active_id, year):
    external_id = active_id
    immediately_newer = None
    seen = set()
    for _ in range(12):
        if not external_id.isdecimal() or external_id in seen:
            break
        seen.add(external_id)
        league = source.fetch_championship_evidence(external_id)
        if not isinstance(league, dict) or str(league.get("league_id")) != external_id:
            raise ValueError("The linked league archive could not be verified.")
        season = int(league["season"])
        if immediately_newer is not None and season >= immediately_newer:
            break
        if season == year:
            return league
        if season < year or not league.get("previous_league_id"):
            break
        immediately_newer = season
        external_id = str(league["previous_league_id"])
    raise ValueError("That season could not be verified in the connected league’s history.")


def _transaction_archive(source, pool, league_id):
    receipts = []
    for rows in pool.map(lambda week: source.fetch_championship_evidence(league_id, f"transactions/{week}"),
                         range(1, 19)):
        if not isinstance(rows, list):
            raise ValueError("Incomplete league transaction archive.")
        receipts.extend(rows)
    return receipts


def _read_season(source, league, *, scoreboard, transactions=True):
    league_id = str(league["league_id"])
    final_week = regular_end_week(league) if scoreboard == "regular" else playoff_rules(league).round_weeks[-1]
    season = dict(league=league, weeks={}, transactions=None)
    edition = scoreboard == "full"
    paths = ["users", "rosters"]
    if scoreboard == "regular":
        paths += [f"matchups/{i}" for i in range(1, final_week + 1)]
    elif edition:
        paths += ["winners_bracket", *(f"matchups/{i}" for i in range(1, final_week+1))]
    elif (league.get("metadata") or {}).get("latest_league_winner_roster_id"):
        paths += ["winners_bracket", *(f"matchups/{i}" for i in range(1, final_week+1))]
    with ThreadPoolExecutor(max_workers=4) as pool:
        def read(part):
            try:
                return source.fetch_championship_evidence(league_id, part)
            except (OSError, KeyError, ValueError):
                if edition or part in ("users", "rosters"):
                    raise
                return []
        for path, data in zip(paths, pool.map(read, paths)):
            if not isinstance(data, list):
                if edition or path in ("users", "rosters"):
                    raise ValueError("Incomplete league archive.")
                continue
            if path.startswith("matchups/"):
                season["weeks"][path.split("/")[-1]] = data
            else:
                season["bracket" if path == "winners_bracket" else path] = data
        if transactions:
            try:
                season["transactions"] = _transaction_archive(source, pool, league_id)
            except (OSError, ValueError):
                pass
    if not season["rosters"] or not season["users"]:
        raise ValueError("Missing archived franchises.")
    return season


def _final_cutoff(source, year, week):
    try:
        coords = [_schedule_coordinate(row) for row in source.fetch_nfl_regular_season_schedule(season=year)
                  if int(row["week"]) == week]
        # When the archive gives only a date, use midnight on that date as a
        # conservative cutoff. Same-day transactions aren't attributed.
        return min(kickoff or datetime.combine(date, time.min, UTC) for kickoff, date in coords)
    except (OSError, KeyError, ValueError, TypeError):
        return None


def _generate(source, league, names):
    years = [league]
    for _ in range(3):
        previous = years[-1].get("previous_league_id")
        if not previous:
            break
        prior = _linked_league(source, str(previous), int(years[-1]["season"])-1)
        years.append(prior)
    seasons = [_read_season(source, years[0], scoreboard="full")]
    for index, row in enumerate(years[1:]):
        seasons.append(_read_season(source, row, scoreboard=None, transactions=index<2))
    cutoff = _final_cutoff(source, int(league["season"]), playoff_rules(league).round_weeks[-1])
    return build_championship(seasons, names, _narratives(), final_cutoff=cutoff,
                              bio_loader=weekly_player_bios)


class ChampionshipArchive:
    def __init__(self, store):
        self.store = store

    @staticmethod
    def _key(user, league_id, year, kind):
        return ArtifactKey(f"championship_{kind}", "account_league_season",
                           canonical_fingerprint(user, league_id, year), "first_publication", "v1")

    _preview_fields = ("leagueId", "season", "champion", "runnerUp", "winningPoints", "losingPoints")

    def _preview_payloads(self, keys):
        if self.store is None or not keys:
            return {}
        batch = getattr(self.store, "get_reusable_artifact_payloads", None)
        if callable(batch):
            return batch(keys, fields=self._preview_fields)
        # Non-Postgres adapters still obey the same exact-key and projection contract.
        payloads = {}
        for key in dict.fromkeys(keys):
            record = self.store.get_reusable_artifact(key)
            if record:
                payloads[key] = {field: record.payload[field] for field in self._preview_fields
                                 if field in record.payload}
        return payloads

    @staticmethod
    def _preview_summary(edition, league_id, year):
        if (not edition or edition.get("season") != year or edition.get("leagueId") != league_id
                or not edition.get("champion") or not edition.get("runnerUp")):
            return None
        scores = (edition.get("winningPoints"), edition.get("losingPoints"))
        if not all(type(score) in (int, float) and isfinite(score) for score in scores):
            return None
        return {"season": year, "champion": edition["champion"], "runner_up": edition["runnerUp"],
                "winning_points": scores[0], "losing_points": scores[1]}

    def latest_preview(self, user, active, latest_year):
        years = range(latest_year, latest_year - 12, -1)
        editions = {year: self._key(user, active, year, "edition") for year in years}
        links = {year: self._key(user, active, year, "link") for year in years}
        initial = self._preview_payloads([*editions.values(), *links.values()])
        if not initial:
            return None
        linked = []
        result = None
        for year in years:
            edition = initial.get(editions[year])
            result = self._preview_summary(edition, active, year)
            if result:
                break
            if edition and edition.get("season") == year and edition.get("leagueId") == active:
                # Preserve precedence of a direct saved edition, even if incomplete.
                continue
            league_id = initial.get(links[year], {}).get("leagueId")
            if isinstance(league_id, str) and league_id.isdecimal() and league_id != active:
                linked.append((year, league_id, self._key(user, league_id, year, "edition")))
        if linked:
            archived = self._preview_payloads([key for _, _, key in linked])
            for year, league_id, key in linked:
                preview = self._preview_summary(archived.get(key), league_id, year)
                if preview:
                    return preview
        return result

    def read(self, user, league_id, year):
        key = self._key(user, league_id, year, "edition")
        row = self.store.get_reusable_artifact(key) if self.store else None
        if row and row.payload.get("season") == year and row.payload.get("leagueId") == league_id:
            return dict(row.payload)
        return None

    def linked_id(self, user, active, year):
        key = self._key(user, active, year, "link")
        row = self.store.get_reusable_artifact(key) if self.store else None
        league = row.payload.get("leagueId") if row else None
        return league if isinstance(league, str) and league.isdecimal() else None

    def read_link(self, user, active, year):
        league = self.linked_id(user, active, year)
        return self.read(user, league, year) if league else None

    def link(self, user, active, year, league_id):
        if self.store and active != league_id:
            self.store.put_immutable_artifact(ReusableArtifactRecord(
                self._key(user, active, year, "link"), {"leagueId": league_id}, datetime.now(UTC),
            ))

    def freeze(self, user, edition):
        if not self.store or not edition["hasAcquisitionHistory"] or not edition["starters"]:
            return edition, False
        key = self._key(user, edition["leagueId"], edition["season"], "edition")
        row = self.store.put_immutable_artifact(ReusableArtifactRecord(key, edition, datetime.now(UTC)))
        return dict(row.payload), True


def install_championship_routes(application, store, persistence, require_user, *, source_factory=SleeperLiveSource):
    archive = ChampionshipArchive(persistence)

    @application.get("/api/reports/record-book/championship")
    def latest_saved_championship(state_id: str, user_id: str = Depends(require_user)) -> dict:
        # No provider lookup, generation, pin, or historical link writes from a tab entry.
        state = store.get(user_id).league_state
        if state is None or state.state_id != state_id:
            raise HTTPException(409, "League context changed. Reopen Record Book.")
        ids = [ref.external_id for ref in state.league.provider_refs if ref.provider == "sleeper"]
        if len(ids) != 1:
            return {"championship": None, "state_id": state_id}
        return {"championship": archive.latest_preview(user_id, ids[0], state.league.season),
                "state_id": state_id}

    @application.post("/api/reports/championship/{year}")
    def championship(year: int, state_id: str | None = None, rank_panel: bool = False, user_id: str = Depends(require_user), activity: bool = False) -> dict:
        state = store.get(user_id).league_state
        if state_id is not None and (state is None or state.state_id != state_id):
            raise HTTPException(409, "League context changed. Reopen this season.")
        if state is None:
            raise HTTPException(status_code=409, detail="Load a league to open its championship edition.")
        league_ids = [ref.external_id for ref in state.league.provider_refs if ref.provider == "sleeper"]
        if len(league_ids) != 1 or year > state.league.season or year < state.league.season-11:
            raise HTTPException(status_code=404, detail="Choose a season in the connected Sleeper league.")
        active = league_ids[0]
        if activity and (not rank_panel or year >= state.league.season):
            raise HTTPException(409, "Trade activity comparisons require a preceding league season.")

        def rank_key(league_id, with_activity=activity):
            return ArtifactKey("regular_season_scorecard_ranks", "provider_league_season",
                               canonical_fingerprint("sleeper", league_id, year), "scorecards_and_trade_receipts" if with_activity else "final_scorecards", "v1")

        def checked_panel(row, league_id):
            if not row or row.payload.get("league") != league_id or row.payload.get("year") != year:
                return None
            if activity and row.payload.get("latestTrade") and datetime.fromisoformat(row.payload["latestTrade"]) > state.as_of:
                raise HTTPException(409, "The trade archive extends beyond this league snapshot.")
            return row.payload

        panel = None
        verified_id = (active if year == state.league.season else archive.linked_id(user_id, active, year)) if rank_panel else None
        if rank_panel and verified_id and persistence:
            cached = persistence.get_reusable_artifact(rank_key(verified_id))
            if checked_panel(cached, verified_id):
                return {"panel": cached.payload}
        saved = archive.read(user_id, verified_id or active, year)
        if not rank_panel and not saved:
            saved = archive.read_link(user_id, active, year)
        if saved:
            if not rank_panel:
                return {"edition": saved, "archived": True}
            panel = next((p for p in saved.get("scoringRanks", ()) if p["year"] == year), None)
            if not activity and panel and panel["teams"] and all(t.get("ranks") for t in panel["teams"]):
                return {"panel": panel}
        if not _admission.acquire(blocking=False):
            raise HTTPException(status_code=429, detail="An edition is being checked. Try again shortly.")
        try:
            source = source_factory(timeout_seconds=5)
            league = _linked_league(source, active, year)
            league_id = str(league["league_id"])
            if rank_panel:
                if persistence and verified_id != league_id:
                    cached = persistence.get_reusable_artifact(rank_key(league_id))
                    if checked_panel(cached, league_id):
                        archive.link(user_id, active, year, league_id)
                        return {"panel": cached.payload}
                if activity and persistence:
                    scores = persistence.get_reusable_artifact(rank_key(league_id, False))
                    if scores and scores.payload.get("league") == league_id and scores.payload.get("year") == year:
                        panel = scores.payload
                if not panel or panel.get("league") != league_id or not all(t.get("ranks") for t in panel["teams"]):
                    season = _read_season(source, league, scoreboard="regular", transactions=False)
                    labels = franchise_labels(season["users"], _owners(season), [r["roster_id"] for r in season["rosters"]])
                    panel = regular_rank_panel(season, labels)
                if activity:
                    with ThreadPoolExecutor(max_workers=3) as pool:
                        moves = _transaction_archive(source, pool, league_id)
                    dates = [_transaction_time(t) for t in moves if t.get("status") == "complete" and t.get("type") == "trade"]
                    if any(d is None or d > state.as_of for d in dates):
                        raise ValueError("The completed trades could not be placed before this snapshot.")
                    # Preserve a retained scorecard even when an in-memory adapter returns it by reference.
                    panel = {**panel, "teams": [{**t, "values": dict(t["values"]), "ranks": dict(t["ranks"])} for t in panel["teams"]]}
                    _with_archived_activity(panel, moves)
                    if not all("deals" in t["ranks"] for t in panel["teams"]):
                        raise ValueError("The full transaction field could not be verified.")
                    panel["latestTrade"] = max(dates).isoformat() if dates else None
                if persistence:
                    row = persistence.put_immutable_artifact(ReusableArtifactRecord(rank_key(league_id), panel, datetime.now(UTC)))
                    archive.link(user_id, active, year, league_id)
                    panel = dict(row.payload)
                return {"panel": panel}
            saved = archive.read(user_id, league_id, year)
            if saved:
                archive.link(user_id, active, year, league_id)
                return {"edition": saved, "archived": True}
            names = {ref.external_id: player.full_name for player in state.players
                     for ref in player.provider_refs if ref.provider == "sleeper"}
            edition, archived = archive.freeze(user_id, _generate(source, league, names))
            if archived:
                archive.link(user_id, active, year, league_id)
            return {"edition": edition, "archived": archived}
        except (OSError, KeyError, ValueError, TypeError) as exc:
            message = str(exc) if type(exc) is ValueError else "The championship archive could not be read. Try again shortly."
            raise HTTPException(status_code=409, detail=message) from exc
        finally:
            _admission.release()
