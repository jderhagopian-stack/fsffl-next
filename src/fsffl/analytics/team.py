from __future__ import annotations
from fsffl.state.settled_draft_order import pick_positions

from collections.abc import Mapping

from pydantic import model_validator

from fsffl.forecast.models import ForecastHorizon, ForecastMetric, ForecastObservation
from fsffl.state.models import DraftPick, FrozenModel, LeagueState, Position, RosterSlot
from fsffl.team_utility.models import OptimizedTeamLineup
from fsffl.team_utility.position_strength import LeagueRelativePositionStrength
from fsffl.team_utility.utility import OwnerStrategicPosture, TeamUtilityVector
from fsffl.value.models import AssetValueProfile

from .models import AnalyticsContext


class PlayerAnalyticsRow(FrozenModel):
    player_id: str
    full_name: str
    position: Position
    roster_slot: RosterSlot
    age_years: float | None = None
    projected_starter: bool = False
    projected_lineup_slot: RosterSlot | None = None
    forecasts: tuple[ForecastObservation, ...] = ()
    season_fantasy_points_projection: float | None = None
    value_profile: AssetValueProfile | None = None

    @model_validator(mode="after")
    def validate_row(self) -> "PlayerAnalyticsRow":
        if not self.player_id.strip() or not self.full_name.strip():
            raise ValueError("player analytics identifiers cannot be blank")
        if self.projected_starter != (self.projected_lineup_slot is not None):
            raise ValueError("projected starter flag and lineup slot must agree")
        if any(observation.player_id != self.player_id for observation in self.forecasts):
            raise ValueError("player analytics forecasts must match player")
        if self.value_profile is not None and self.value_profile.asset_id != self.player_id:
            raise ValueError("player analytics value profile must match player")
        return self


class DraftPickAnalyticsRow(FrozenModel):
    pick: DraftPick
    position_label: str | None = None
    position_status: str | None = None
    position_reason: str | None = None
    value_profile: AssetValueProfile | None = None

    @model_validator(mode="after")
    def validate_pick(self) -> "DraftPickAnalyticsRow":
        if self.value_profile is not None and self.value_profile.asset_id != self.pick.pick_id:
            raise ValueError("pick analytics value profile must match pick")
        return self


class TeamAnalyticsView(FrozenModel):
    context: AnalyticsContext
    team_id: str
    display_name: str
    players: tuple[PlayerAnalyticsRow, ...]
    draft_picks: tuple[DraftPickAnalyticsRow, ...] = ()
    optimized_lineup: OptimizedTeamLineup | None = None
    position_strengths: tuple[LeagueRelativePositionStrength, ...] = ()
    utility: TeamUtilityVector | None = None
    owner_posture: OwnerStrategicPosture | None = None
    roster_average_age: float | None = None
    starter_average_age: float | None = None
    known_age_count: int = 0
    known_starter_age_count: int = 0
    view_model_version: str = "next7-team-view-v4:position-strength-age"

    @model_validator(mode="after")
    def validate_view(self) -> "TeamAnalyticsView":
        if not self.team_id.strip() or not self.display_name.strip() or not self.view_model_version.strip():
            raise ValueError("team analytics identifiers cannot be blank")
        if self.optimized_lineup is not None and self.optimized_lineup.team_id != self.team_id:
            raise ValueError("optimized lineup must match analytics team")
        if any(row.team_id != self.team_id for row in self.position_strengths):
            raise ValueError("position strength rows must match analytics team")
        if len({row.position for row in self.position_strengths}) != len(self.position_strengths):
            raise ValueError("position strength rows must be unique by position")
        if self.utility is not None and self.utility.team_id != self.team_id:
            raise ValueError("team utility must match analytics team")
        if len({row.player_id for row in self.players}) != len(self.players):
            raise ValueError("team analytics players must be unique")
        if self.known_age_count < 0 or self.known_starter_age_count < 0:
            raise ValueError("team analytics age counts cannot be negative")
        if self.known_starter_age_count > self.known_age_count:
            raise ValueError("known starter age count cannot exceed known roster age count")
        return self


def _season_fantasy_points_projection(observations: tuple[ForecastObservation, ...]) -> float | None:
    """Return the authoritative full-NFL-season fantasy-point mean for display.

    Player-facing analytics must never silently substitute the shorter fantasy
    regular-season horizon. If full-season evidence is absent, expose missing data
    rather than scaling or falling back in Presentation.
    """

    candidates = tuple(
        observation
        for observation in observations
        if observation.metric == ForecastMetric.FANTASY_POINTS
        and observation.horizon == ForecastHorizon.SEASON
    )
    if not candidates:
        return None
    selected = sorted(
        candidates,
        key=lambda item: (item.as_of, item.model_version, item.source),
        reverse=True,
    )[0]
    return selected.distribution.mean


def _average_known_age(rows: tuple[PlayerAnalyticsRow, ...] | list[PlayerAnalyticsRow]) -> tuple[float | None, int]:
    """Aggregate canonical point-in-time player ages for read-only Analytics.

    This is a transparent arithmetic summary, not a dynasty-value adjustment or a
    competitive-state input. Missing ages remain missing and are reported through
    the evidence count rather than imputed in Presentation.
    """

    known = [row.age_years for row in rows if row.age_years is not None]
    if not known:
        return None, 0
    return sum(known) / len(known), len(known)


def build_team_analytics_view(
    league_state: LeagueState,
    *,
    context: AnalyticsContext,
    team_id: str,
    forecasts: tuple[ForecastObservation, ...] = (),
    value_profiles: Mapping[str, AssetValueProfile] | None = None,
    optimized_lineup: OptimizedTeamLineup | None = None,
    position_strengths: tuple[LeagueRelativePositionStrength, ...] = (),
    utility: TeamUtilityVector | None = None,
    owner_posture: OwnerStrategicPosture | None = None,
    view_model_version: str = "next7-team-view-v4:position-strength-age",
) -> TeamAnalyticsView:
    """Join authoritative team evidence into a read-only analytics view."""

    if context.league_id != league_state.league.league_id:
        raise ValueError("analytics context league must match LeagueState")
    if context.league_state_id != league_state.state_id:
        raise ValueError("analytics context state id must match LeagueState")
    if context.as_of != league_state.as_of:
        raise ValueError("analytics context as_of must match LeagueState")

    forecast_cutoff = context.forecast_evaluation_as_of or context.as_of
    team = next((item for item in league_state.teams if item.team_id == team_id), None)
    team_state = next((item for item in league_state.team_states if item.team_id == team_id), None)
    if team is None or team_state is None:
        raise ValueError("unknown team_id")

    if optimized_lineup is not None:
        if optimized_lineup.team_id != team_id:
            raise ValueError("optimized lineup must describe team")
        if optimized_lineup.as_of > forecast_cutoff:
            raise ValueError("optimized lineup cannot postdate analytics context")
    if any(row.team_id != team_id for row in position_strengths):
        raise ValueError("position strengths must describe team")
    if utility is not None:
        if utility.team_id != team_id:
            raise ValueError("team utility must describe team")
        if utility.as_of > forecast_cutoff:
            raise ValueError("team utility cannot postdate analytics context")

    profiles = value_profiles or {}
    players_by_id = {player.player_id: player for player in league_state.players}
    states_by_id = {state.player_id: state for state in league_state.player_states}
    starter_slot_by_player = {
        assignment.player_id: assignment.slot
        for assignment in optimized_lineup.assignments
    } if optimized_lineup is not None else {}

    forecasts_by_player: dict[str, list[ForecastObservation]] = {}
    for observation in forecasts:
        if observation.as_of > forecast_cutoff:
            continue
        forecasts_by_player.setdefault(observation.player_id, []).append(observation)

    player_rows: list[PlayerAnalyticsRow] = []
    for entry in team_state.roster:
        player = players_by_id[entry.player_id]
        player_state = states_by_id[player.player_id]
        observations = tuple(
            sorted(
                forecasts_by_player.get(player.player_id, ()),
                key=lambda item: (
                    item.horizon.value,
                    item.metric.value,
                    item.period_start,
                    item.model_version,
                ),
            )
        )
        projected_slot = starter_slot_by_player.get(player.player_id)
        player_rows.append(
            PlayerAnalyticsRow(
                player_id=player.player_id,
                full_name=player.full_name,
                position=player.position,
                roster_slot=entry.slot,
                age_years=player_state.age_years,
                projected_starter=projected_slot is not None,
                projected_lineup_slot=projected_slot,
                forecasts=observations,
                season_fantasy_points_projection=_season_fantasy_points_projection(observations),
                value_profile=profiles.get(player.player_id),
            )
        )

    owned_pick_ids = {
        ownership.pick_id
        for ownership in league_state.pick_ownership
        if ownership.owner_team_id == team_id
    }
    picks_by_id = {pick.pick_id: pick for pick in league_state.draft_picks}
    positions = pick_positions(league_state)
    pick_rows = tuple(
        DraftPickAnalyticsRow(
            pick=picks_by_id[pick_id],
            position_label=positions[pick_id].label(picks_by_id[pick_id]) if positions[pick_id].slot else None,
            position_status=positions[pick_id].status,
            position_reason=positions[pick_id].reason,
            value_profile=profiles.get(pick_id),
        )
        for pick_id in sorted(
            owned_pick_ids,
            key=lambda pid: (
                picks_by_id[pid].season,
                picks_by_id[pid].round,
                pid,
            ),
        )
    )

    slot_order = {slot: index for index, slot in enumerate(RosterSlot)}
    player_rows.sort(
        key=lambda row: (
            0 if row.projected_starter else 1,
            slot_order[row.projected_lineup_slot or row.roster_slot],
            row.position.value,
            row.full_name,
            row.player_id,
        )
    )
    roster_average_age, known_age_count = _average_known_age(player_rows)
    starter_rows = [row for row in player_rows if row.projected_starter]
    starter_average_age, known_starter_age_count = _average_known_age(starter_rows)

    return TeamAnalyticsView(
        context=context,
        team_id=team_id,
        display_name=team.display_name,
        players=tuple(player_rows),
        draft_picks=pick_rows,
        optimized_lineup=optimized_lineup,
        position_strengths=tuple(sorted(position_strengths, key=lambda row: row.position.value)),
        utility=utility,
        owner_posture=owner_posture,
        roster_average_age=roster_average_age,
        starter_average_age=starter_average_age,
        known_age_count=known_age_count,
        known_starter_age_count=known_starter_age_count,
        view_model_version=view_model_version,
    )