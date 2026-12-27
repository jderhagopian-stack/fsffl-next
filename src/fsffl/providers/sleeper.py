from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Mapping, Sequence

from fsffl.state.models import (
    DraftPick,
    League,
    LeagueMatchup,
    LeagueRules,
    LeagueState,
    LineupRequirement,
    PickOwnership,
    Player,
    PlayerState,
    PlayerStatus,
    Position,
    Provenance,
    ProviderRef,
    RookiePickWindow,
    RosterEntry,
    RosterSlot,
    ScoringRule,
    Team,
    TeamState,
    canonical_nfl_team,
)


def _owned_provider_text(value: str) -> str:
    """Detach retained text from large raw-catalog allocator arenas.

    A handful of names/IDs can otherwise pin arenas containing thousands of
    discarded catalog rows. Copy only these retained scalars, preserving exact
    Unicode content; neither the provider payload nor canonical facts change.
    """
    return (" " + value)[1:]


def _normalize_sleeper_nfl_ir(raw: Mapping[str, Any]) -> bool | None:
    """Retain explicit NFL reserve status without inferring it from Out/Q/D."""
    ir_labels = {"ir", "injured reserve", "reserve/injured", "reserve injured"}
    for key in ("injury_status", "status"):
        value = " ".join(str(raw.get(key) or "").lower().replace("_", " ").replace("-", " ").split())
        if value in ir_labels:
            return True
    return None


def _normalize_sleeper_player_status(raw: Mapping[str, Any]) -> PlayerStatus:
    """Normalize available NFL status facts without inferring season-long absence."""
    injury = str(raw.get("injury_status") or "").strip().lower()
    if injury in {"out", "out indefinitely", "injured", "doubtful", "questionable", "ir", "injured reserve"}:
        return PlayerStatus.INJURED
    if injury == "pup":
        return PlayerStatus.PUP
    status = str(raw.get("status") or "").strip().lower().replace("-", " ")
    status_key = " ".join(status.replace("_", " ").split())
    status_map = {
        "active": PlayerStatus.ACTIVE,
        "inactive": PlayerStatus.INACTIVE,
        "injured": PlayerStatus.INJURED,
        "injured reserve": PlayerStatus.INJURED,
        "reserve/injured": PlayerStatus.INJURED,
        "reserve injured": PlayerStatus.INJURED,
        "ir": PlayerStatus.INJURED,
        "pup": PlayerStatus.PUP,
        "physically unable to perform": PlayerStatus.PUP,
        "suspended": PlayerStatus.SUSPENDED,
        "practice squad": PlayerStatus.PRACTICE_SQUAD,
        "free agent": PlayerStatus.FREE_AGENT,
        "retired": PlayerStatus.RETIRED,
    }
    return status_map.get(status_key, PlayerStatus.UNKNOWN)


@dataclass(frozen=True)
class SleeperPayloadBundle:
    league: Mapping[str, Any]
    users: Sequence[Mapping[str, Any]]
    rosters: Sequence[Mapping[str, Any]]
    players: Mapping[str, Mapping[str, Any]]
    traded_picks: Sequence[Mapping[str, Any]] = ()
    matchups: Mapping[str, Sequence[Mapping[str, Any]]] | None = None
    nfl_state: Mapping[str, Any] | None = None
    retrieved_at: datetime | None = None
    rookie_ancestors: tuple = ()
    rookie_drafts: list | None = None
    rookie_transfers: Sequence[Mapping[str, Any]] = ()
    rookie_selections: list | None = None
    prior_pick_window: RookiePickWindow | None = None


def sleeper_completed_week(league, nfl_state):
    raw_leg = league.get("settings", {}).get("leg")
    try:
        current_matchup_week = int(raw_leg) if raw_leg is not None else None
    except (TypeError, ValueError):
        current_matchup_week = None
    league_leg_completed = (
        max(0, current_matchup_week - 1)
        if current_matchup_week is not None and current_matchup_week >= 1
        else None
    )

    nfl_state_completion_candidates: list[int] = []
    if isinstance(nfl_state, Mapping):
        raw_season = nfl_state.get("season")
        try:
            nfl_season = int(raw_season) if raw_season not in (None, "") else None
        except (TypeError, ValueError):
            nfl_season = None
        season_type = str(nfl_state.get("season_type") or "regular").lower()
        if nfl_season in (None, int(league.get("season"))) and season_type == "regular":
            # Sleeper can temporarily lag display_week and league.settings.leg
            # behind its NFL state week/leg after a completed slate. Treat all
            # same-season regular-season week coordinates as factual provider
            # evidence and retain the strongest completed-week boundary.
            for key in ("display_week", "week", "leg"):
                raw_value = nfl_state.get(key)
                try:
                    value = int(raw_value) if raw_value not in (None, "") else None
                except (TypeError, ValueError):
                    value = None
                if value is not None and value >= 1:
                    nfl_state_completion_candidates.append(max(0, value - 1))

    completion_candidates = [
        week
        for week in (league_leg_completed, *nfl_state_completion_candidates)
        if week is not None
    ]
    return max(completion_candidates, default=None)


class IncompleteSleeperRosterCatalog(ValueError):
    """A roster membership cannot be resolved from the same provider capture."""


class SleeperNormalizer:
    """Pure mapping layer from Sleeper-shaped payloads to canonical FSFFL state.

    Network access is intentionally outside this class. This keeps historical
    replay and tests independent from live-provider behavior.
    """

    provider_name = "sleeper"

    _slot_map = {
        "QB": RosterSlot.QB,
        "RB": RosterSlot.RB,
        "WR": RosterSlot.WR,
        "TE": RosterSlot.TE,
        "FLEX": RosterSlot.FLEX,
        "SUPER_FLEX": RosterSlot.SUPERFLEX,
        "K": RosterSlot.K,
        "DEF": RosterSlot.DST,
    }

    _position_map = {
        "QB": Position.QB,
        "RB": Position.RB,
        "WR": Position.WR,
        "TE": Position.TE,
        "K": Position.K,
        "DEF": Position.DST,
    }

    @staticmethod
    def _age_years(raw_age: Any) -> float | None:
        """Preserve explicit provider age without inferring or backfilling it."""

        if isinstance(raw_age, bool) or raw_age is None:
            return None
        try:
            age = float(raw_age)
        except (TypeError, ValueError):
            return None
        return age if age >= 0 else None

    @staticmethod
    def _points(row: Mapping[str, Any]) -> float | None:
        raw = row.get("custom_points")
        if raw is None:
            raw = row.get("points")
        if raw is None or isinstance(raw, bool):
            return None
        try:
            return float(raw)
        except (TypeError, ValueError):
            return None

    def normalize(self, bundle: SleeperPayloadBundle, *, as_of: datetime) -> LeagueState:
        if as_of.tzinfo is None:
            raise ValueError("as_of must be timezone-aware")
        retrieved_at = bundle.retrieved_at or as_of
        if retrieved_at.tzinfo is None:
            raise ValueError("retrieved_at must be timezone-aware")

        league_external_id = str(bundle.league["league_id"])
        league_id = f"sleeper:{league_external_id}"
        completed_through_week = sleeper_completed_week(bundle.league, bundle.nfl_state)
        settings = bundle.league.get("settings") or {}
        playoff_start = settings.get("playoff_week_start")
        # The NFL clock alone cannot certify that this league posted its totals.
        scored_week = settings.get("last_scored_leg")
        final_totals_week = None
        if (type(playoff_start) is int and 2 <= playoff_start <= 19
                and type(scored_week) is int and playoff_start - 1 <= scored_week <= 18
                and (completed_through_week or 0) >= playoff_start - 1):
            final_totals_week = playoff_start - 1
        roster_positions = list(bundle.league.get("roster_positions", []))
        scoring_settings = bundle.league.get("scoring_settings", {})

        starter_slots = [
            self._slot_map[str(raw_slot)]
            for raw_slot in roster_positions
            if str(raw_slot) in self._slot_map
        ]
        lineup_counts: dict[RosterSlot, int] = {}
        for slot in starter_slots:
            lineup_counts[slot] = lineup_counts.get(slot, 0) + 1

        lineup = tuple(
            LineupRequirement(slot=slot, count=count)
            for slot, count in sorted(lineup_counts.items(), key=lambda item: item[0].value)
        )
        scoring = tuple(
            ScoringRule(stat=str(stat), points=float(points))
            for stat, points in sorted(scoring_settings.items())
            if isinstance(points, (int, float))
        )
        roster_size = int(settings.get("roster_size") or len(roster_positions) or 1)
        team_count = int(settings.get("num_teams") or len(bundle.rosters) or 2)
        faab_budget = int(settings.get("waiver_budget") or 0)
        raw_playoff_teams = settings.get("playoff_teams")
        try:
            playoff_team_count = int(raw_playoff_teams) if raw_playoff_teams not in (None, "", 0) else None
        except (TypeError, ValueError):
            playoff_team_count = None
        if playoff_team_count is not None and not 1 <= playoff_team_count <= team_count:
            playoff_team_count = None
        raw_playoff_start = settings.get("playoff_week_start")
        try:
            playoff_start_week = int(raw_playoff_start) if raw_playoff_start not in (None, "", 0) else None
        except (TypeError, ValueError):
            playoff_start_week = None
        if playoff_start_week is not None and not 2 <= playoff_start_week <= 19:
            playoff_start_week = None

        league = League(
            league_id=league_id,
            name=str(bundle.league.get("name") or "Sleeper League"),
            season=int(bundle.league.get("season")),
            rules=LeagueRules(
                team_count=team_count,
                roster_size=roster_size,
                taxi_size=int(settings.get("taxi_slots") or 0),
                ir_size=int(settings.get("reserve_slots") or 0),
                rookie_draft_rounds=int(settings.get("draft_rounds") or 0),
                playoff_team_count=playoff_team_count,
                fantasy_regular_season_end_week=(
                    playoff_start_week - 1 if playoff_start_week is not None else None
                ),
                playoff_start_week=playoff_start_week,
                lineup=lineup,
                scoring=scoring,
            ),
            provider_refs=(ProviderRef(provider="sleeper", external_id=league_external_id),),
        )

        user_names = {
            str(user.get("user_id")): str(
                user.get("display_name") or user.get("username") or user.get("user_id")
            )
            for user in bundle.users
            if user.get("user_id") is not None
        }

        teams: list[Team] = []
        team_states: list[TeamState] = []
        referenced_player_ids: set[str] = set()
        roster_id_to_team_id: dict[int, str] = {}

        for roster in bundle.rosters:
            roster_id = int(roster["roster_id"])
            team_id = f"{league_id}:team:{roster_id}"
            roster_id_to_team_id[roster_id] = team_id
            owner_id = roster.get("owner_id")
            teams.append(
                Team(
                    team_id=team_id,
                    league_id=league_id,
                    display_name=user_names.get(str(owner_id), f"Team {roster_id}"),
                    provider_refs=(ProviderRef(provider="sleeper", external_id=str(roster_id)),),
                )
            )

            raw_starters = [str(pid) for pid in (roster.get("starters") or []) if pid]
            starter_slot_by_player = {
                pid: starter_slots[index]
                for index, pid in enumerate(raw_starters)
                if index < len(starter_slots)
            }
            reserve = {str(pid) for pid in (roster.get("reserve") or []) if pid}
            taxi = {str(pid) for pid in (roster.get("taxi") or []) if pid}
            entries: list[RosterEntry] = []
            for pid_raw in roster.get("players") or []:
                pid = str(pid_raw)
                referenced_player_ids.add(pid)
                if pid in taxi:
                    slot = RosterSlot.TAXI
                elif pid in reserve:
                    slot = RosterSlot.IR
                elif pid in starter_slot_by_player:
                    slot = starter_slot_by_player[pid]
                else:
                    slot = RosterSlot.BENCH
                entries.append(RosterEntry(player_id=f"sleeper:player:{pid}", slot=slot))

            roster_settings = roster.get("settings") or {}
            used_faab = int(roster_settings.get("waiver_budget_used") or 0)
            current_faab = max(faab_budget - used_faab, 0) if faab_budget else 0

            max_points_for: float | None = None
            raw_ppts = roster_settings.get("ppts")
            if raw_ppts not in (None, ""):
                try:
                    whole = float(raw_ppts)
                    decimal = float(roster_settings.get("ppts_decimal") or 0)
                    if whole < 0 or not whole.is_integer() or not decimal.is_integer() or not 0 <= decimal < 100:
                        raise ValueError("Invalid Sleeper Max PF")
                    max_points_for = whole + decimal / 100.0
                except (TypeError, ValueError):
                    max_points_for = None
            max_points_for_provenance = (
                Provenance(
                    source="sleeper:roster_settings:ppts",
                    retrieved_at=retrieved_at,
                    effective_at=as_of,
                    provider_ref=ProviderRef(
                        provider="sleeper",
                        external_id=f"{league_external_id}:roster:{roster_id}:ppts",
                    ),
                    source_version="ppts+ppts_decimal",
                )
                if max_points_for is not None
                else None
            )
            record = tuple(roster_settings.get(key) for key in ("wins", "losses", "ties"))
            final_record = (record if final_totals_week is not None
                            and all(type(n) is int and n >= 0 for n in record) else None)
            team_states.append(
                TeamState(
                    team_id=team_id,
                    roster=tuple(entries),
                    faab_balance=current_faab,
                    final_regular_record=final_record,
                    max_points_for=max_points_for,
                    max_points_for_provenance=max_points_for_provenance,
                )
            )

        provenance = Provenance(
            source="sleeper",
            retrieved_at=retrieved_at,
            effective_at=as_of,
            provider_ref=ProviderRef(provider="sleeper", external_id=league_external_id),
        )

        canonical_matchups: list[LeagueMatchup] = []
        for week_text, rows in sorted(
            (bundle.matchups or {}).items(),
            key=lambda item: int(item[0]),
        ):
            try:
                week = int(week_text)
            except (TypeError, ValueError):
                continue
            grouped: dict[str, list[Mapping[str, Any]]] = {}
            for row in rows:
                matchup_id = row.get("matchup_id")
                roster_id = row.get("roster_id")
                if matchup_id is None or roster_id is None:
                    continue
                grouped.setdefault(str(matchup_id), []).append(row)

            for matchup_id, pair in sorted(grouped.items()):
                if len(pair) != 2:
                    continue
                resolved: list[tuple[str, Mapping[str, Any]]] = []
                for row in pair:
                    try:
                        roster_id = int(row["roster_id"])
                    except (KeyError, TypeError, ValueError):
                        continue
                    team_id = roster_id_to_team_id.get(roster_id)
                    if team_id is not None:
                        resolved.append((team_id, row))
                if len(resolved) != 2:
                    continue
                resolved.sort(key=lambda item: item[0])
                (team_a_id, row_a), (team_b_id, row_b) = resolved
                points_a = self._points(row_a)
                points_b = self._points(row_b)
                if (points_a is None) != (points_b is None):
                    points_a = None
                    points_b = None
                if completed_through_week is not None and week > completed_through_week:
                    # Sleeper emits numeric zero placeholders for future schedule rows.
                    # Canonical State uses missing points for matchups that are not yet
                    # proven complete; the provider's current fantasy-week coordinate
                    # is the authoritative completion boundary.
                    points_a = None
                    points_b = None
                canonical_matchups.append(
                    LeagueMatchup(
                        week=week,
                        team_a_id=team_a_id,
                        team_b_id=team_b_id,
                        team_a_points=points_a,
                        team_b_points=points_b,
                        provenance=Provenance(
                            source="sleeper:matchups",
                            retrieved_at=retrieved_at,
                            effective_at=as_of,
                            provider_ref=ProviderRef(
                                provider="sleeper",
                                external_id=f"{league_external_id}:week:{week}:matchup:{matchup_id}",
                            ),
                        ),
                    )
                )

        players: list[Player] = []
        player_states: list[PlayerState] = []
        for external_id in sorted(referenced_player_ids):
            raw = bundle.players.get(external_id)
            raw_position = raw.get("position") if isinstance(raw, Mapping) else None
            if not isinstance(raw_position, str) or not raw_position.strip():
                raise IncompleteSleeperRosterCatalog(
                    f"Sleeper has incomplete player details for rostered player ID {external_id}."
                )
            position = self._position_map.get(raw_position.strip())
            if position is None:
                continue
            player_id = f"sleeper:player:{external_id}"
            full_name = str(
                raw.get("full_name")
                or " ".join(filter(None, [raw.get("first_name"), raw.get("last_name")]))
                or external_id
            )
            raw_nfl_team = raw.get("team")
            if position == Position.DST:
                # Sleeper represents D/ST roster assets in its player-id namespace.
                # Preserve that roster compatibility in State, but attach canonical
                # team identity so Forecast can map the asset to a team-season unit
                # rather than modeling it as a human player.
                try:
                    nfl_team = canonical_nfl_team(str(raw_nfl_team or external_id))
                except ValueError:
                    nfl_team = None
            else:
                try:
                    nfl_team = canonical_nfl_team(str(raw_nfl_team)) if raw_nfl_team else None
                except ValueError:
                    nfl_team = None
            players.append(
                Player(
                    player_id=player_id,
                    full_name=_owned_provider_text(full_name),
                    position=position,
                    nfl_team=nfl_team,
                    provider_refs=(ProviderRef(provider="sleeper", external_id=_owned_provider_text(external_id)),),
                )
            )
            status = _normalize_sleeper_player_status(raw)
            player_states.append(
                PlayerState(
                    player_id=player_id,
                    as_of=as_of,
                    age_years=self._age_years(raw.get("age")),
                    nfl_team=nfl_team,
                    status=status,
                    nfl_injured_reserve=_normalize_sleeper_nfl_ir(raw),
                    provenance=provenance,
                )
            )

        valid_player_ids = {player.player_id for player in players}
        team_states = [
            state.model_copy(
                update={
                    "roster": tuple(
                        entry for entry in state.roster if entry.player_id in valid_player_ids
                    )
                }
            )
            for state in team_states
        ]

        draft_picks: list[DraftPick] = []
        pick_ownership: list[PickOwnership] = []
        rounds = league.rules.rookie_draft_rounds
        from .sleeper_rookie_window import in_family, inventory, upcoming_slots
        governed = bundle.prior_pick_window is not None or in_family(bundle.league, bundle.rookie_ancestors)
        policy = inventory(bundle, bundle.prior_pick_window) if governed else None
        board = upcoming_slots(bundle) if policy and policy.window.status == "verified" else {}
        first = policy.window.first_year if policy else league.season + 1
        for season in range(first, first + 3) if first is not None else ():
            for roster_id, original_team_id in roster_id_to_team_id.items():
                for round_number in range(1, rounds + 1):
                    slot = board.get(roster_id) if season == league.season + 1 else None
                    if policy and season <= league.season:
                        slot = policy.slots.get(roster_id)
                        if (round_number, slot) in policy.spent or (not slot and any(
                                rnd == round_number and used not in policy.slots.values() for rnd, used in policy.spent)):
                            continue
                    pick_id = f"{league_id}:pick:{season}:{round_number}:{roster_id}"
                    draft_picks.append(
                        DraftPick(
                            pick_id=pick_id,
                            league_id=league_id,
                            season=season,
                            round=round_number,
                            original_team_id=original_team_id, verified_slot=slot,
                        )
                    )
                    pick_ownership.append(
                        PickOwnership(pick_id=pick_id, owner_team_id=original_team_id)
                    )

        ownership_by_pick = {entry.pick_id: entry.owner_team_id for entry in pick_ownership}
        reported_holders = {}
        transfers = (*bundle.traded_picks, *bundle.rookie_transfers) if policy else bundle.traded_picks
        for trade in transfers:
            try:
                season = int(trade["season"])
                round_number = int(trade["round"])
                original_roster_id = int(trade["roster_id"])
                owner_roster_id = int(trade["owner_id"])
            except (KeyError, TypeError, ValueError):
                continue
            pick_id = f"{league_id}:pick:{season}:{round_number}:{original_roster_id}"
            owner_team_id = roster_id_to_team_id.get(owner_roster_id)
            if pick_id in ownership_by_pick and owner_team_id is not None:
                ownership_by_pick[pick_id] = owner_team_id
                if policy:
                    reported_holders.setdefault(pick_id, set()).add(owner_team_id)
        for pick_id, holders in reported_holders.items():
            if len(holders) > 1:
                # A disputed transfer cannot authorize either owner to offer the right.
                del ownership_by_pick[pick_id]
        pick_ownership = [
            PickOwnership(pick_id=pick_id, owner_team_id=owner_team_id)
            for pick_id, owner_team_id in sorted(ownership_by_pick.items())
        ]

        return LeagueState(
            league=league,
            as_of=as_of.astimezone(UTC),
            teams=tuple(teams),
            team_states=tuple(team_states),
            players=tuple(players),
            player_states=tuple(player_states),
            previous_league_id=(f"sleeper:{bundle.league['previous_league_id']}"
                                if policy and bundle.league.get("previous_league_id")
                                and first == league.season else None),
            rookie_pick_window=policy.window if policy else None,
            draft_picks=tuple(draft_picks),
            pick_ownership=tuple(pick_ownership),
            matchups=tuple(
                sorted(
                    canonical_matchups,
                    key=lambda item: (item.week, item.team_a_id, item.team_b_id),
                )
            ),
            overall_record_standings=bool(final_totals_week and settings.get("divisions") == 0),
            regular_totals_observed_leg=scored_week if final_totals_week else None,
            final_regular_totals_week=final_totals_week,
            completed_through_week=completed_through_week,
            provenance=(provenance,),
        )
