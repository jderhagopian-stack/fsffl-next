"""Read today's draft rights over matching saved views without republishing them."""
from fsffl.state.settled_draft_order import pick_positions

from .native_pick_prior_runtime import _price_positions


def current_rights(runtime, generation_binding):
    """Join once per inventory. Generation binding is the same memory-only
    authority as Trade Center. Never spend a simulation or read player values.
    """
    state = runtime.league_state
    positions = pick_positions(state)
    owners = {o.pick_id: o.owner_team_id for o in state.pick_ownership}
    values, sources = {}, {}
    if (generation_binding and runtime.publication_generation_id
            and any(p.slot is not None for p in positions.values())):
        release, _, _ = generation_binding(runtime)
        values, sources = _price_positions(runtime, release, None, positions, None)
    result = {}
    for pick in state.draft_picks:
        key = pick.pick_id
        if key not in owners:
            continue
        position = positions[key]
        price = None
        if position.slot and key in sources:
            price = {
                "three_year": values["three_year"][key], "career": values["career"][key],
                "status": sources[key]["status"],
            }
        result[key] = (pick, owners[key], {**position.display(pick), "slot_intrinsic": price})
    return result


def _match(runtime, payload, context, state_id):
    state = runtime.league_state
    return (state and context.get("league_id") == state.league.league_id
            and payload.get("publication_generation_id") == runtime.publication_generation_id
            and context.get("league_state_id") == state_id)


def with_current_rights(runtime, views, generation_binding, *, surface=None):
    """Attach to the selected team's holdings only on the same edition."""
    if not runtime.league_state or not any(view.get("draft_picks") for view in views):
        return views
    state_id = runtime.league_state.state_id
    # League views are stamped once on the enclosing publication. Never
    # override a contradictory stamp on an individual view.
    if surface is not None and (
        surface.get("league_state_id") != state_id
        or surface.get("league_id", runtime.league_state.league.league_id) != runtime.league_state.league.league_id
        or surface.get("publication_generation_id") != runtime.publication_generation_id
    ):
        return views
    rights = None
    result = []
    for view in views:
        stamp = view if "publication_generation_id" in view or surface is None else surface
        if not view.get("draft_picks") or not _match(runtime, stamp, view.get("context") or {}, state_id):
            result.append(view)
            continue
        if rights is None:
            rights = current_rights(runtime, generation_binding)
        rows = []
        for row in view["draft_picks"]:
            saved = row.get("pick") or {}
            item = rights.get(saved.get("pick_id"))
            if item:
                pick, holder, extra = item
                if holder == view["team_id"] and all(
                    saved.get(k) == getattr(pick, k) for k in ("season", "round", "original_team_id")
                ):
                    row = {**row, **extra}
            rows.append(row)
        result.append({**view, "draft_picks": rows})
    return result


def with_current_capital(runtime, payload, generation_binding):
    capital = payload.get("pick_map")
    if not capital or not runtime.league_state or not _match(runtime, payload, payload, runtime.league_state.state_id):
        return payload
    rights = current_rights(runtime, generation_binding)

    def enrich(team, key):
        for row in team.get(key, ()):
            item = rights.get(row.get("pick_id"))
            if item:
                pick, holder, extra = item
                if (holder == row.get("owner_team_id")
                        and team.get("team_id") == (holder if key == "owned" else pick.original_team_id)
                        and all(row.get(k) == getattr(pick, k) for k in ("season", "round", "original_team_id"))):
                    row = {**row, **extra}
                    if extra["position_status"] != "projected":
                        row.update(projected_slot=None, fsffl_intrinsic_pick_value=None)
            yield row

    teams = [{**team, **{key: list(enrich(team, key)) for key in ("owned", "traded_away_original_picks")}}
             for team in capital.get("teams", ())]
    return {**payload, "pick_map": {**capital, "teams": teams}}
