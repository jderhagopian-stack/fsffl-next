"""Week-one lineup choices, read from the opening publication without rerunning it."""


def depth_board(view):
    """Compare the marginal dedicated starter with the next active same-position option.

    An owner can have left the latter in a saved starting slot. A projected FLEX
    starter is already in use. Taxi and IR players require a roster move.
    """
    rooms = {}
    for position in ("QB", "RB", "WR", "TE"):
        active = [p for p in view.players if p.position.value == position
                  and p.roster_slot.value not in ("TAXI", "IR")]
        starters = [p for p in active if p.projected_starter and p.projected_lineup_slot.value == position]
        if not starters:
            continue
        unused = [p for p in active if not p.projected_starter]
        if any(p.season_fantasy_points_projection is None for p in starters + unused):
            continue
        key = lambda p: (-p.season_fantasy_points_projection, p.player_id)
        last = sorted(starters, key=key)[-1]
        next_up = min(unused, key=key) if unused else None

        def entry(p):
            return dict(id=p.player_id, name=p.full_name, points=p.season_fantasy_points_projection,
                        saved=p.roster_slot.value, age=p.age_years)

        rooms[position] = dict(count=len(starters), starter=entry(last),
                               reserve=entry(next_up) if next_up else None)
    return rooms


def edit_franchise(feature, team, view, rooms, waves, receiver_profile):
    if not feature or not rooms:
        return feature
    feature = dict(feature)
    first_years = sorted(p.pick.season for p in view.draft_picks if p.pick.round == 1)
    ranks = sorted(view.position_strengths, key=lambda r: (-r.league_rank, r.position.value))
    weak = next((r for r in ranks if r.position.value in rooms), None)
    if weak is None:
        return feature
    pos = weak.position.value
    room = rooms[pos]
    starter, other = room["starter"], room["reserve"]
    name = starter["name"]
    # This is a comparison of player forecasts, not a simulated injury or a trade return.
    measured = [(p, r) for p, r in rooms.items() if r["reserve"]]
    if measured:
        p, r = max(measured, key=lambda item: item[1]["starter"]["points"] - item[1]["reserve"]["points"])
        a, b = r["starter"], r["reserve"]
        gap = a["points"] - b["points"]
        if gap > 0:
            feature["breaking"] = (f"The steepest drop among the positions with a projected replacement is at {p}. "
                                   f"{a['name']} projects for {a['points']:.0f} points over the NFL season. "
                                   f"{b['name']}, the next option outside the lineup, has {b['points']:.0f}.")
            if waves:
                feature["breaking"] += f" Week {waves[0]} already shows an empty starting spot somewhere in the lineup after byes."
    sf = next((p for p in view.players if p.projected_starter and p.projected_lineup_slot.value == "SUPERFLEX"), None)
    state = team["competitiveState"]
    if room["reserve"] is None:
        feature["breaking"] = (f"Every active {pos} on the roster is already in the projected lineup. "
                               f"If {name} sits, moving a starter from another slot simply moves the vacancy.")
    if feature["chart"]["kind"] == "picks" and sf and sf.position.value == "QB":
        projection = sf.season_fantasy_points_projection
        outlook = f" His full-season forecast is {projection:.0f} points." if projection is not None else ""
        feature["call"] = (f"{sf.full_name} already projects at Superflex.{outlook} "
                           "Before spending a first, decide whether the target can win that spot and hold it into next year.")
        feature["turn"] = f"If {sf.full_name} holds the job, the firsts can go toward building the rest of the lineup."
    elif receiver_profile and receiver_profile.get("wr30Share", 0) > .5:
        wr = rooms.get("WR")
        if wr and wr["reserve"]:
            bench = wr["reserve"]
            feature["call"] = (f"Watch {bench['name']} before buying another tight end." if pos == "TE" else
                               f"Watch {bench['name']} before spending a first elsewhere.")
            feature["call"] += (f" Among receivers outside the projected lineup, he has the strongest full-season forecast "
                                f"({bench['points']:.0f} points). If he can earn Sunday work, there’s a succession plan on the roster.")
    elif feature["chart"]["kind"] == "rank" and not feature.get("turn"):
        if sf and sf.position.value != "QB" and state == "rebuilding":
            feature.update(headline=f"A second quarterback would change two jobs.",
                           lead=f"{sf.full_name} projects to start at Superflex. That’s an extra set of tight-end points each Sunday." if sf.position.value=="TE" else
                                f"{sf.full_name} projects at Superflex, a job a second quarterback could take.",
                           call=f"I’d shop for a quarterback who can start alongside {name}." if pos == "QB" else
                                "I’d ask what it costs to start a second quarterback.",
                           turn=f"Price the upgrade against the points {sf.full_name} already supplies there.")
        elif other:
            delta = starter["points"] - other["points"]
            if abs(delta) < 25:
                gap = abs(round(delta))
                plural = "point" if gap == 1 else "points"
                feature["headline"] = f"Let {name} and {other['name']} settle it."
                feature["lead"] = (f"{name} gets the opening {pos} start. The preseason forecasts put just {gap} "
                                   f"full-season {plural} between him and {other['name']}. "
                                   "There’s a real lineup decision here before the GM spends a pick.")
                feature["call"] = (f"Try the in-house rotation first. A trade target has to beat both {name} and "
                                   f"{other['name']} by enough to earn the spot every week.")
            elif delta < 0:
                feature["call"] = f"Give {other['name']} a look. His season projection exceeds {name}’s even though the opening lineup favors {name}."
            else:
                feature["call"] = (f"I’d ask about cover for {name}. {other['name']} is next at {pos}, "
                                   f"{delta:.0f} projected points back over a full NFL season.")
            if not first_years:
                feature["turn"] = "A seller asking for a first is asking for a pick this team would have to go out and acquire."
            elif len(first_years) == 1:
                feature["turn"] = f"The {first_years[0]} first is the last one in the cupboard. Save it for someone who starts every week."
            else:
                feature["turn"] = f"The earliest first on hand comes in {first_years[0]}. I’d move it for a starter I also want next year."
    # Describe the starting combination a team actually fields. A positional rank
    # alone cannot distinguish a third back at FLEX from a fourth receiver there.
    starters = [p for p in view.players if p.projected_starter]
    qb = next((p for p in starters if p.projected_lineup_slot.value == "QB"), None)
    flex = next((p for p in starters if p.projected_lineup_slot.value == "FLEX"), None)
    runners = [p for p in starters if p.projected_lineup_slot.value == "RB"]
    if qb and sf and sf.position.value == "QB":
        if not first_years:
            feature["path"] = (f"{qb.full_name} and {sf.full_name} already fill the two quarterback jobs. "
                               f"With no first to deal, the cheapest extra start is hiding on this roster. "
                               f"Start with the competition at {pos}.")
        elif feature["chart"]["kind"] == "picks":
            feature["path"] = (f"{qb.full_name} gives this rebuild a quarterback to build around. "
                               f"The question for next season is whether {sf.full_name} gets to stay beside him. "
                               "Solve that before chasing a running back for one autumn.")
        elif flex and flex.position.value == "TE":
            feature["path"] = (f"{qb.full_name} and {sf.full_name} fill both quarterback jobs. "
                               f"{flex.full_name} earns another start at FLEX. Trading a tight end here means "
                               "replacing real Sunday points, even with the dedicated TE slot covered.")
        elif receiver_profile and receiver_profile.get("wr30Share", 0) > .5:
            feature["path"] = (f"{qb.full_name} and {sf.full_name} can start together while the veteran receivers "
                               "still hold their jobs. Give that lineup a chance to win before spending a first to extend its life.")
        elif feature["chart"]["kind"] == "points" and pos == "TE" and rooms.get("WR", {}).get("reserve"):
            wr = rooms["WR"]
            feature["path"] = (f"{wr['starter']['name']} takes the last dedicated receiver start. "
                               f"{wr['reserve']['name']} waits outside the lineup. That gives the GM a receiver to offer "
                               "if a tight-end upgrade comes on the market, and a reason to keep the last first.")
        elif len(runners) == 2 and all(p.age_years is not None and p.age_years >= 30 for p in runners):
            feature["headline"] = "The backfield is ready now."
            feature["path"] = (f"Give {runners[0].full_name} and {runners[1].full_name} their Sundays together. "
                               f"If the tight ends hold up, the GM can keep all {len(first_years)} firsts for the day "
                               "one of the running-back jobs opens.") if pos == "TE" else feature["path"]
            feature["lead"] = (f"{runners[0].full_name} and {runners[1].full_name} both make the starting lineup "
                               f"at age 30 or older. {qb.full_name} gets the quarterback job. This is a team "
                               "that can buy a veteran for September and still build around a different position next year.")
        elif flex and flex.position.value == "RB" and len(runners) == 2:
            feature["path"] = (f"{runners[0].full_name} and {runners[1].full_name} get the two RB jobs. "
                               f"{flex.full_name} makes it three backs on Sunday by taking FLEX. "
                               "Dealing one away would open a real starting job.")
            tight = rooms.get("TE")
            if state == "developing" and feature.get("turn") and any(r.position.value == "WR" and r.league_rank == r.team_count for r in ranks):
                feature["path"] = (f"{runners[0].full_name}, {runners[1].full_name} and {flex.full_name} can all start. "
                                   "If the young receivers earn their jobs, this team gets to keep all three backs. "
                                   "That’s what the opening auditions are buying time for.")
            if tight and tight["reserve"] is None:
                feature["headline"] = "Three backs can start. Who covers tight end?"
                feature["call"] = f"I’d ask about a TE who can cover {tight['starter']['name']}’s bye. A one-week rental should cost less than breaking up the starting backfield."
                feature["breaking"] = (f"{tight['starter']['name']} has the dedicated TE job and every active tight end "
                                       "is already in the projected lineup. An extra running back cannot fill that slot.")
        elif pos == "RB" and rooms.get("QB", {}).get("reserve") and other:
            spare = rooms["QB"]["reserve"]["name"]
            feature["call"] = (f"Keep {qb.full_name} and {sf.full_name} together. If another owner calls about "
                               f"{spare}, ask about a back who could play ahead of {other['name']}. "
                               "That trades quarterback insurance for running-back insurance. Get a price on both.")
    return feature
