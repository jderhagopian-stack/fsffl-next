"""Read-only annual lineup assignment used by Franchise Profile, not Explore."""
from __future__ import annotations
from fsffl.team_utility.lineup import (_STARTER_ELIGIBILITY, _PRESENTATION_SLOT_PRIORITY, Position, RosterSlot, LineupAssignment, UnfilledLineupSlot, OptimizedTeamLineup)
def optimize_roster_expectations(
    league_state: LeagueState, points_by_player: dict[str, float], *, team_id: str,
    as_of: datetime, horizon: ForecastHorizon, excluded_player_ids: frozenset[str] = frozenset(),
    allow_unfilled_slots: bool = False, model_version: str = "next4-lineup-v3",
    include_fantasy_reserve_slots: bool = False,
    scores_by_slot_mask: dict[int, float] | None = None,
) -> OptimizedTeamLineup:
    """Assign legal starters; reserved slots are opt-in for the annual outlook."""
    if as_of.tzinfo is None:
        raise ValueError("as_of must be timezone-aware")
    if not team_id.strip() or not model_version.strip():
        raise ValueError("lineup identifiers cannot be blank")

    team_state = next((item for item in league_state.team_states if item.team_id == team_id), None)
    if team_state is None:
        raise ValueError("unknown team_id")

    players_by_id = {player.player_id: player for player in league_state.players}
    active_roster_ids: list[str] = []
    unavailable: list[str] = []
    for entry in team_state.roster:
        if entry.player_id in excluded_player_ids:
            continue
        if (not include_fantasy_reserve_slots
                and entry.slot in {RosterSlot.TAXI, RosterSlot.IR}):
            unavailable.append(entry.player_id)
        else:
            active_roster_ids.append(entry.player_id)

    missing = sorted(player_id for player_id in active_roster_ids if player_id not in points_by_player)
    candidate_ids = sorted(player_id for player_id in active_roster_ids if player_id in points_by_player)

    slots: list[tuple[RosterSlot, int]] = []
    for requirement in league_state.league.rules.lineup:
        if requirement.slot not in _STARTER_ELIGIBILITY:
            continue
        for slot_index in range(1, requirement.count + 1):
            slots.append((requirement.slot, slot_index))
    if not slots:
        raise ValueError("league has no supported starting lineup slots")

    presentation_positions = tuple(
        sorted(
            range(len(slots)),
            key=lambda position: (
                _PRESENTATION_SLOT_PRIORITY[slots[position][0]],
                slots[position][1],
                position,
            ),
        )
    )

    def secondary_key(slot_points: tuple[float, ...]) -> tuple[float, ...]:
        return tuple(slot_points[position] for position in presentation_positions)

    empty_slot_points = tuple(float("-inf") for _ in slots)
    eligible_slot_positions = {
        position: tuple(
            slot_position
            for slot_position, (slot, _) in enumerate(slots)
            if position in _STARTER_ELIGIBILITY[slot]
        )
        for position in Position
    }
    states: dict[int, tuple[float, tuple[float, ...], tuple[tuple[int, str], ...]]] = {
        0: (0.0, empty_slot_points, ())
    }
    for player_id in candidate_ids:
        player = players_by_id[player_id]
        points = points_by_player[player_id]
        next_states = dict(states)
        for mask, (score, slot_points, assignments) in states.items():
            for slot_position in eligible_slot_positions.get(player.position, ()):
                bit = 1 << slot_position
                if mask & bit:
                    continue
                new_mask = mask | bit
                prior = next_states.get(new_mask)
                candidate_score = score + points
                if prior is None or candidate_score > prior[0] + 1e-12:
                    next_slot_points = list(slot_points)
                    next_slot_points[slot_position] = points
                    next_states[new_mask] = (
                        candidate_score,
                        tuple(next_slot_points),
                        assignments + ((slot_position, player_id),),
                    )
                    continue
                if abs(candidate_score - prior[0]) > 1e-12:
                    continue
                next_slot_points = list(slot_points)
                next_slot_points[slot_position] = points
                candidate_slot_points = tuple(next_slot_points)
                candidate_secondary = tuple(
                    candidate_slot_points[position]
                    for position in presentation_positions
                )
                prior_secondary = tuple(
                    prior[1][position] for position in presentation_positions
                )
                candidate_assignments = assignments + ((slot_position, player_id),)
                if candidate_secondary > prior_secondary or (
                    candidate_secondary == prior_secondary
                    and candidate_assignments < prior[2]
                ):
                    next_states[new_mask] = (
                        candidate_score,
                        candidate_slot_points,
                        candidate_assignments,
                    )
        states = next_states

    full_mask = (1 << len(slots)) - 1
    if full_mask in states:
        chosen_mask = full_mask
    elif allow_unfilled_slots:
        chosen_mask = max(
            states,
            key=lambda mask: (
                mask.bit_count(),
                states[mask][0],
                secondary_key(states[mask][1]),
                tuple(-item[0] for item in states[mask][2]),
            ),
        )
    else:
        detail = f"missing_forecasts={missing}" if missing else "roster positional coverage is insufficient"
        raise ValueError(
            f"team {team_id} cannot fill every required lineup slot from eligible forecasted players; {detail}"
        )

    if scores_by_slot_mask is not None:
        # Trade analysis can compare legal sub-lineups without solving again.
        scores_by_slot_mask.update((mask, entry[0]) for mask, entry in states.items())
    expected_points, _, chosen = states[chosen_mask]
    chosen_by_slot = {slot_position: player_id for slot_position, player_id in chosen}
    assignments = tuple(
        LineupAssignment(
            slot=slot,
            slot_index=slot_index,
            player_id=chosen_by_slot[position],
            position=players_by_id[chosen_by_slot[position]].position,
            expected_points=points_by_player[chosen_by_slot[position]],
        )
        for position, (slot, slot_index) in enumerate(slots)
        if position in chosen_by_slot
    )
    unfilled_slots = tuple(
        UnfilledLineupSlot(slot=slot, slot_index=slot_index)
        for position, (slot, slot_index) in enumerate(slots)
        if position not in chosen_by_slot
    )
    starter_ids = {assignment.player_id for assignment in assignments}
    bench_ids = tuple(sorted(set(candidate_ids) - starter_ids))

    return OptimizedTeamLineup(
        team_id=team_id,
        as_of=as_of,
        horizon=horizon,
        assignments=assignments,
        expected_points=expected_points,
        bench_player_ids=bench_ids,
        unavailable_player_ids=tuple(sorted(unavailable)),
        missing_forecast_player_ids=tuple(missing),
        unfilled_slots=unfilled_slots,
        model_version=model_version,
    )



