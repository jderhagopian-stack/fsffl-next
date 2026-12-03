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
    """Choose one question; keep its evidence, recommendation and watch condition together."""
    if not feature or not rooms:
        return feature
    starts = [p for p in view.players if p.projected_starter]
    slots = {p.projected_lineup_slot.value: p for p in starts}
    flex, sf, qb = (slots.get(k) for k in ("FLEX", "SUPERFLEX", "QB"))
    firsts = sorted(p.pick.season for p in view.draft_picks if p.pick.round == 1)
    ranks = {r.position.value: r.league_rank for r in view.position_strengths}
    state = team["competitiveState"]
    by_id = {p.player_id: p for p in view.players}

    def reserve(pos):
        row = rooms.get(pos, {}).get("reserve")
        return by_id[row["id"]] if row else None

    def starter(pos):
        row = rooms.get(pos, {}).get("starter")
        return by_id[row["id"]] if row else None

    def points(title, *players):
        return dict(kind="points", title=title, unit="Projected points over the full NFL season",
                    rows=[dict(label=p.full_name, value=round(p.season_fantasy_points_projection, 1))
                          for p in players if p is not None and p.season_fantasy_points_projection is not None])

    def spread(question, lead, chart, breaking, call, path, watch):
        return dict(headline=question, lead=lead, chart=chart, breaking=breaking, call=call, path=path, turn=watch)

    te, next_te = starter("TE"), reserve("TE")
    wr, next_wr = starter("WR"), reserve("WR")
    rb, next_rb = starter("RB"), reserve("RB")
    spare_qb = reserve("QB")
    runners = [p for p in starts if p.projected_lineup_slot.value == "RB"]
    if not qb or not sf:
        return feature
    if feature["chart"]["kind"] == "picks" and sf.position.value == "QB" and sf.season_fantasy_points_projection is not None:
        return spread(f"Which quarterback is worth spending a first on?",
            f"{qb.full_name} has one job sewn up. {sf.full_name} gets the other in the opening projection. With {len(firsts)} firsts, this owner can afford to wait for a quarterback who keeps it.",
            feature["chart"], f"If {sf.full_name} loses NFL starts, the GM is shopping for help at Superflex with every seller able to see those {len(firsts)} firsts.",
            f"{sf.full_name} projects for {sf.season_fantasy_points_projection:.0f} points over the NFL season. Ask what a replacement costs before offering one of those firsts.",
            f"A long-term starter beside {qb.full_name} gives this team two weekly quarterback starts while the draft classes arrive.",
            f"Watch whether {sf.full_name} wins regular NFL starts. Each one gives the GM another look before committing a pick.")
    if receiver_profile and receiver_profile.get("wr30Share", 0) > .5 and next_wr:
        older = [p for p in starts if p.position.value=="WR" and p.age_years is not None and p.age_years>=30
                 and p.season_fantasy_points_projection and p.season_fantasy_points_projection>0]
        if older:
            share = round(receiver_profile["wr30Share"]*100,1)
            chart = dict(kind="probability", title="Who supplies the starting receiver points?", unit="Share of projected starting WR points, including FLEX",
                         rows=[dict(label="Age 30 or older", value=share), dict(label="Under 30",value=round(100-share,1))])
            names = " and ".join(p.full_name for p in older)
            return spread("Who gets the catches next?",feature["lead"],chart,
                f"The succession question sits behind {names}. Losing one of those starts would move the timetable up immediately.",
                f"Give {next_wr.full_name} a chance to earn work before buying a receiver. Paying for a successor now also spends an asset this lineup could use elsewhere.",
                f"{qb.full_name} and {sf.full_name} hold the quarterback jobs. If the veterans keep delivering, this team can pursue the playoffs while it auditions their relief.",
                f"Does {next_wr.full_name} earn a start while {names} remain available? That would be the first sign the handoff is working.")
    if feature["chart"]["kind"] == "points" and te and next_te and len(firsts)==1 and feature["chart"]["rows"][0]["label"]==te.full_name:
        unused = sorted((p for p in view.players if p.position.value=="WR" and not p.projected_starter and
                         p.roster_slot.value not in ("IR","TAXI") and p.season_fantasy_points_projection is not None),
                        key=lambda p:(-p.season_fantasy_points_projection,p.player_id))
        if len(unused)>=2 and next_wr:
            offer, cover = unused[:2]
            chart = points("Two tight ends already on the payroll",te,next_te)
            chart["ifTraded"] = dict(outgoing=offer.full_name, remaining=cover.full_name)
            return spread("Who’s worth the last first?",f"{te.full_name} opens at tight end and {next_te.full_name} can step in. A seller wants the {firsts[0]} first? Show this owner a player who beats both.",
                chart,
                f"If {offer.full_name} goes, {cover.full_name} becomes the best unused receiver. One injury would put that depth to work.",
                f"Ask what {offer.full_name} buys before offering the pick. If the return would rotate with {te.full_name}, keep the receiver depth.",
                f"{qb.full_name} and {sf.full_name} give this team two quarterback starts. A genuine upgrade at tight end adds to that lineup without taking a starter off it.",
                f"If {next_te.full_name} earns the job ahead of {te.full_name}, take another look at the price of staying put.")
    if flex and flex.position.value=="WR" and ranks.get("WR")==1 and next_wr and rb:
        return spread("Which receiver buys a starting back?",feature["lead"],
            points("The FLEX starter and the receiver waiting behind him",flex,next_wr),
            f"Move {next_wr.full_name} and the starting lineup stays together, but the next missed receiver start gets harder to cover.",
            f"Get a quote for {next_wr.full_name} first. If the seller insists on {flex.full_name}, pencil {next_wr.full_name} into FLEX before judging the return.",
            f"The incoming back has to improve on {rb.full_name} by enough to cover whatever this team gives up at FLEX.",
            f"If {next_wr.full_name} starts taking the FLEX job from {flex.full_name}, reopen which receiver to shop.")
    if sf.position.value!="QB" and state=="rebuilding":
        return spread("How much would a second quarterback actually buy?",
            f"{qb.full_name} starts at QB. {sf.full_name} takes Superflex. A second quarterback would have to earn points that the lineup isn’t already getting there.",
            points("The two QB-eligible starting spots",qb,sf),
            f"One missed start from {qb.full_name} would leave this team looking for a quarterback for the mandatory slot as well.",
            f"When a seller names a price, measure the target against {sf.full_name}. Only send a future asset for someone likely to hold the job beyond this autumn.",
            f"A second quarterback who sticks frees {sf.full_name} to compete for another slot. Count that second benefit only if he actually wins it.",
            f"Watch the starting lineup. If a rostered QB pushes {sf.full_name} out of Superflex, the shopping list changes.")
    if flex and flex.position.value=="TE" and te and wr and next_wr:
        return spread("Would selling a tight end really create a receiver upgrade?",
            f"{te.full_name} starts at TE and {flex.full_name} starts at FLEX. Both pay rent on Sundays. A buyer calling the second one spare should have to name his replacement.",
            points("Two receivers bidding for a Sunday",wr,next_wr),
            f"Trading {flex.full_name} opens FLEX. Moving a starting receiver over to fill it creates another vacancy.",
            f"Try {next_wr.full_name} against {wr.full_name} first. Revisit a tight-end sale if the incoming receiver improves the whole lineup after FLEX is filled.",
            f"{qb.full_name} and {sf.full_name} give the team a base. A productive receiver emerging in-house lets the GM keep both tight-end starts.",
            f"If {next_wr.full_name} takes {wr.full_name}’s job, see who earns the next FLEX start before answering the phone.")
    if len(runners)==2 and all(p.age_years is not None and p.age_years>=30 for p in runners) and firsts and next_rb:
        a,b=runners
        return spread("How long can the GM leave the backfield alone?",
            f"{a.full_name} and {b.full_name} both start at age 30 or older. This team has {len(firsts)} firsts in reserve. The case for patience is sitting in the starting lineup.",
            points("The starting backs and the next unused back",a,b,next_rb),
            f"If either veteran sits, {next_rb.full_name} is the first unused back by projection. That’s the first phone call the GM needs to price.",
            f"Keep the firsts while both backs start. If a rival offers a runner for one, compare him with {next_rb.full_name} as well as the veteran he might eventually succeed.",
            f"Those two backs can score now while {qb.full_name} anchors the passing side. This roster can pursue a title without buying its next back in September.",
            f"Does {next_rb.full_name} earn a starting role before either veteran misses time? That would make it easier to hold the picks.")
    if flex and flex.position.value=="RB" and te and "TE" in rooms and not next_te:
        return spread("Three backs can start. Who covers tight end?",
            f"{flex.full_name} gives this team another back at FLEX. {te.full_name} fills tight end, and there is no unused active TE behind him.",
            dict(kind="count", title="How much active cover is outside the projected lineup?", unit="Active players outside the starting lineup, by position",
                 rows=[dict(label=pos, value=sum(not p.projected_starter and p.position.value==pos and
                       p.roster_slot.value not in ("IR","TAXI") for p in view.players)) for pos in ("RB","TE")]),
            f"The first Sunday {te.full_name} sits, the extra runner cannot fill his mandatory spot.",
            f"Price a one-week tight end before discussing {flex.full_name}. Moving a starting back to cover one Sunday makes the other Sundays worse unless the return fills FLEX too.",
            f"Keep the three-back lineup together and cover {te.full_name} cheaply enough to preserve it.",
            f"If another tight end earns an active roster spot behind {te.full_name}, cross that rental off the list.")
    audition = next((p for p in starts if p.projected_lineup_slot.value=="WR" and p.roster_slot.value=="BENCH"),None)
    if state=="developing" and audition and ranks.get("WR")==max((r.team_count for r in view.position_strengths),default=0) and firsts:
        receivers=[p for p in starts if p.projected_lineup_slot.value=="WR"]
        return spread(f"How long does {audition.full_name} get?",feature["lead"],
            points("The receivers competing for weekly production",*receivers),
            f"The receiver room ranked last even with {audition.full_name} in the projection. Writing his name into the lineup solves only half the problem.",
            f"Keep the {len(firsts)} firsts through his opening audition. If a receiver becomes available, compare the price with giving {audition.full_name} another month.",
            feature["path"] if not flex else f"{flex.full_name} already takes FLEX. A receiver who sticks in a dedicated spot lets the team keep that extra start.",
            f"Watch whether {audition.full_name} keeps the starting spot through a week when the other receivers are available.")
    if not firsts and rb and next_rb:
        return spread("Where does the next upgrade come from with no first to spend?",
            f"{qb.full_name} and {sf.full_name} can start together. The cheaper decision is at RB, where {rb.full_name} has the opening job and {next_rb.full_name} is close enough to challenge.",
            points("The running-back decision inside the roster",rb,next_rb),
            f"Paying for a back with a starting receiver would open another hole. Any bid requiring a first also requires finding one.",
            f"Give {next_rb.full_name} a shot at the job before trading a starter. Let the competition with {rb.full_name} set the price of going outside.",
            f"If that second back produces, the team can keep its quarterback pair and devote the next move to a different position.",
            f"If neither {rb.full_name} nor {next_rb.full_name} holds the job for consecutive weeks, revisit the player-for-player market.")
    if waves and ranks.get("QB")==1 and spare_qb and rb and next_rb:
        return spread("What would it take to part with the third quarterback?",
            f"{qb.full_name} and {sf.full_name} start together. {spare_qb.full_name} sits behind them. Across the roster, {next_rb.full_name} is the next unused back.",
            points("The insurance on each side of the negotiation",spare_qb,next_rb,rb),
            f"Move {spare_qb.full_name} and the next missed QB start becomes your problem. Week {waves[0]} already carries a warning about an unfilled spot.",
            f"Ask a QB-needy owner for a back who can challenge {rb.full_name}. A modest step up from {next_rb.full_name} is a poor reason to thin the league’s top quarterback room.",
            f"Keep both starting quarterbacks and use a deal only if it puts another scorer into the lineup.",
            f"If {next_rb.full_name} earns regular work, the reason to deal {spare_qb.full_name} gets smaller.")
    if waves and len(firsts)==1 and sf.position.value=="QB" and spare_qb:
        return spread("Is one Sunday worth the last first?",
            f"Week {waves[0]} projects to leave a spot empty even after the lineup shifts for byes. The only first left is in {firsts[0]}. That is a steep price for a one-week problem.",
            dict(kind="count", title=f"What happens to the {firsts[0]} first?", unit="First-round picks left across the saved draft window",
                 rows=[dict(label="Keep it", value=1), dict(label="Pay a first", value=0)]),
            f"The bye warning identifies a week. It doesn’t establish which position a new signing would need to fill.",
            f"Check the Week {waves[0]} lineup before bidding. Start with a rental for the vacant slot and save the first for someone who would also start the following Sunday.",
            f"{qb.full_name} and {sf.full_name} already project into the two quarterback jobs. A permanent upgrade has to displace a real starter.",
            f"If the vacancy disappears when Week {waves[0]} lineups settle, keep the pick and close the shopping list.")
    return feature
