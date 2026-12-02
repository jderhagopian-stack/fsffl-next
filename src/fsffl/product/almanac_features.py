"""Scouting arguments supported by the same opening publication as the roster."""
from collections import Counter


def scouting_feature(team, view):
    state = team.get("competitiveState")
    ranks = {r.position.value: r.league_rank for r in view.position_strengths}
    firsts = [p.pick for p in view.draft_picks if p.pick.round == 1]
    projected = {p.projected_lineup_slot.value: p for p in view.players if p.projected_starter}
    saved = {p.roster_slot.value: p for p in view.players}
    flex = projected.get("FLEX")
    positions = [{"label": p, "value": r} for p, r in sorted(ranks.items(), key=lambda pair:pair[1])]
    if not positions:
        return None
    size = view.position_strengths[0].team_count
    if any(r.team_count != size or r.league_rank > size for r in view.position_strengths):
        return None
    rank_chart = dict(kind="rank", title="Where the lineup stands", unit=f"Position rank among {size} teams",
                      max=size, rows=positions)
    if state == "contender" and ranks.get("TE") == max(ranks.values()) and len(firsts) == 1:
        starter = projected.get("TE")
        reserves = [p for p in view.players if p.position.value=="TE" and p.roster_slot.value=="BENCH"
                    and not p.projected_starter and p.season_fantasy_points_projection is not None]
        if not starter or starter.season_fantasy_points_projection is None or not reserves:
            return None
        reserve = max(reserves,key=lambda p:p.season_fantasy_points_projection)
        players = [starter,reserve]
        chart = dict(kind="points",title="The two in-house options",unit="Projected full-season fantasy points",
                     rows=[dict(label=p.full_name,value=round(p.season_fantasy_points_projection,1)) for p in players])
        return dict(headline="Keep the first. Make the tight end earn it.",
                    lead=f"{starter.full_name} opens at tight end, with {reserve.full_name} on the bench. A rival offering another tight end has to offer a real step up on {starter.full_name}. Cover for his bye is already on the roster.",
                    call=f"I’d start {starter.full_name} and keep the {firsts[0].season} first. A No. {ranks['TE']} ranking makes tight end worth shopping for. It doesn’t make every tight end worth buying.",
                    turn="I’d reopen talks if a seller offers a clear weekly starter and takes a smaller return. A bye-week fill-in can wait.",
                    chart=chart)
    starting_receivers = [p for p in view.players if p.projected_starter and p.position.value == "WR"]
    if (state=="competitive" and flex and flex.position.value=="WR"
            and ranks.get("WR")==1 and len(starting_receivers)==4):
        reserves=[p for p in view.players if p.position.value=="WR" and not p.projected_starter
                  and p.roster_slot.value not in ("IR","TAXI") and p.season_fantasy_points_projection is not None]
        if not reserves or flex.season_fantasy_points_projection is None or "RB" not in ranks or ranks["RB"]<=1:
            return None
        alternate=max(reserves,key=lambda p:p.season_fantasy_points_projection)
        return dict(headline="Listen to offers for the fourth receiver.",
                    lead=f"{flex.full_name} projects into FLEX. {alternate.full_name} is outside the projected lineup. This is where the league’s No. 1 receiver room can pay for help at running back.",
                    call=f"I’d get prices on both receivers. Start negotiations with the one who brings back more at RB, then check who fills FLEX. The move works only if the gain at running back survives that switch.",
                    turn=f"If the buyer prices {alternate.full_name} like a bench piece, keep the cover. There’s no prize for turning good depth into a small upgrade.",
                    chart=dict(kind="points",title="The FLEX decision",unit="Projected full-season fantasy points",
                           rows=[dict(label=p.full_name,value=round(p.season_fantasy_points_projection,1)) for p in (flex,alternate)]))
    if state=="developing" and ranks.get("WR")==size and len(firsts)>=2:
        receivers=[p for p in view.players if p.projected_starter and p.projected_lineup_slot.value=="WR"]
        audition=next((p for p in receivers if p.roster_slot.value=="BENCH"),None)
        if not audition:
            return None
        return dict(headline=f"Give {audition.full_name} the first audition.",
                    lead=f"The saved lineup had {audition.full_name} on the bench. The projection put him in a starting receiver spot. With the WR group ranked last, that’s an opening-day experiment worth running.",
                    call=f"I’d keep the {len(firsts)} first-round picks through the opening weeks. Find out whether {audition.full_name} can hold that job before paying someone else to fill it.",
                    turn="If the receivers still struggle while the rest of the lineup keeps this team in the playoff race, ask about a receiver you can start beyond this season.",
                    chart=rank_chart)
    qb, sf = saved.get("QB"), saved.get("SUPERFLEX")
    if state=="rebuilding" and len(firsts)>=2 and qb and sf and sf.position.value!="QB" and ranks.get("RB")==size:
        years=Counter(p.season for p in firsts)
        own=Counter(p.season for p in firsts if p.original_team_id == team["id"])
        return dict(headline=f"{len(firsts)} firsts. No reason to rush.",
                    lead=f"{qb.full_name} gives the rebuild a quarterback to keep. {sf.full_name}, a {dict(RB="running back", WR="receiver", TE="tight end").get(sf.position.value,sf.position.value)}, occupied the saved Superflex spot. At {team['wins']:.1f} projected wins, I’d let someone else pay September prices for a running back.",
                    call=f"My first call would be about a second quarterback who could still start alongside {qb.full_name} when these picks turn into players. The last-ranked RB room can wait.",
                    turn="If a quarterback already on the roster earns a steady NFL starting job, keep the picks. The biggest reason to spend one just got smaller.",
                    chart=dict(kind="picks",title="When the firsts come due",unit="One square per first-round pick",
                               rows=[dict(label=str(year),value=n,own=own[year]) for year,n in sorted(years.items())]))
    return None


def franchise_file(team, view, waves):
    """Four separate editorial calls from the club's own opening lineup and league ranks."""
    feature = scouting_feature(team, view)
    strengths = sorted(view.position_strengths, key=lambda r:(r.league_rank, r.position.value))
    starters = [p for p in view.players if p.projected_starter and p.season_fantasy_points_projection is not None]
    if not strengths or not starters or not team.get("competitiveState"):
        return feature
    high, low = strengths[0], strengths[-1]
    def leaders(position):
        return sorted((p for p in starters if p.position == position),
                      key=lambda p:(-p.season_fantasy_points_projection,p.player_id))
    anchors, exposed = leaders(high.position), leaders(low.position)
    if not anchors or not exposed:
        return feature
    anchor = " and ".join(p.full_name for p in anchors[:2])
    starter = exposed[0].full_name
    reserves = [p for p in view.players if p.position==low.position and p.roster_slot.value=="BENCH" and not p.projected_starter]
    if waves:
        breaking = f"Circle Week {waves[0]}. Even after shuffling the lineup for byes, the projection left a starting spot empty. A trade for depth has a specific Sunday to pay for itself."
    elif reserves:
        backup = max(reserves,key=lambda p:p.season_fantasy_points_projection or 0)
        breaking = f"If {starter} misses time, {backup.full_name} is a bench option at {low.position.value}. That asks more of a group already ranked No. {low.league_rank}."
    else:
        breaking = f"{starter} is in the projected lineup. There’s no spare {low.position.value} on the bench outside that lineup. One missed start could force a shuffle elsewhere."
    path = f"The {high.position.value} group ranks No. {high.league_rank}, with {anchor} in the projected lineup. "
    if team["competitiveState"]=="rebuilding":
        path += f"A future title team can build around that group. This season’s test is finding another position that can do as much, starting with {low.position.value}."
    else:
        path += f"The playoff route runs through those starts. Getting steadier points out of {low.position.value} would give this team a second way to win."
    if not feature:
        calls = {
            "contender":f"I’d shop for a player who could start ahead of {starter} this season. Keep the price low enough to leave the {high.position.value} starters together.",
            "competitive":f"Get a price on help at {low.position.value}. Before accepting, put the outgoing player’s replacement into the lineup too. The deal has to improve the whole Sunday.",
            "developing":f"Give {starter} the opening stretch. If the {low.position.value} group still trails the field while {anchor} keeps the team in games, that’s the time to buy.",
            "rebuilding":f"I’d keep {anchor} in the plan. At {low.position.value}, look for a player who could still hold the job next year, even if it costs points in September."}
        firsts=sum(p.pick.round==1 for p in view.draft_picks)
        if waves and high.league_rank==1:
            headline=f"The No. 1 {high.position.value} room still has to survive Week {waves[0]}."
        elif waves:
            headline=f"Buy cover for Week {waves[0]}."
        elif not firsts:
            headline=f"{anchor} have to carry the draft bill." if len(anchors)>1 else f"The next move starts with {anchor}."
        elif low.league_rank==low.team_count and firsts>=2:
            headline=f"How much is a starting {low.position.value} worth to this team?"
        elif high.league_rank==1:
            headline=f"The best {high.position.value} room is a place to bargain from."
        else:
            headline=f"Back {anchor}. Shop for help at {low.position.value}."
        feature=dict(headline=headline,
                     lead=f"{anchor} give this lineup its strongest group at No. {high.league_rank}." if len(anchors)>1 else f"{anchor} leads its best group, ranked No. {high.league_rank}.",
                     call=calls[team["competitiveState"]],chart=dict(kind="rank",title="The lineup across positions",
                     unit=f"Position rank among {high.team_count} teams",max=high.team_count,
                     rows=[dict(label=r.position.value,value=r.league_rank) for r in strengths]))
        feature["lead"] += f" At {team['wins']:.1f} projected wins, the hard call is how much to pay for help at {low.position.value}, where the team ranks No. {low.league_rank}."
    return dict(feature,breaking=breaking,path=path)


def age_of_production(view):
    """Compare entire-roster age with the players supplying projected starter points."""
    roster = view.players
    starters = [p for p in roster if p.projected_starter]
    if not roster or not starters or any(p.age_years is None for p in roster):
        return None
    profile = dict(rosterAge=sum(p.age_years for p in roster)/len(roster), starterCount=len(starters))
    missing = [p.full_name for p in starters if p.season_fantasy_points_projection is None]
    profile["missing"] = missing
    if not missing:
        total = sum(p.season_fantasy_points_projection for p in starters)
        if total > 0 and all(p.season_fantasy_points_projection >= 0 for p in starters):
            profile["pointsAge"] = sum(p.age_years*p.season_fantasy_points_projection for p in starters)/total
    receivers = [p for p in starters if p.position.value == "WR"]
    if receivers and all(p.season_fantasy_points_projection is not None and
                         p.season_fantasy_points_projection >= 0 for p in receivers):
        total = sum(p.season_fantasy_points_projection for p in receivers)
        older = [p for p in receivers if p.age_years >= 30]
        if total > 0:
            profile["wr30Share"] = sum(p.season_fantasy_points_projection for p in older)/total
            profile["wr30"] = [dict(name=p.full_name,age=p.age_years,points=p.season_fantasy_points_projection)
                               for p in older]
    return profile


def opening_chapters(views, labels, warnings):
    """Count observed assignments. Carry only identified preseason warnings into the book."""
    from collections import defaultdict
    from re import fullmatch
    aliases = defaultdict(list)
    for team_id, name in labels.items():
        aliases[name].append(team_id)
    byes = defaultdict(list)
    for w in warnings:
        if w.get("code")=="bye_week_unfilled_lineup_slots":
            listing=w["message"].partition("unfilled for: ")[2].partition(". Those week")[0]
            for item in listing.split("; "):
                match=fullmatch(r"(.+) W(\d+)", item)
                if match and len(aliases[match[1]])==1:
                    byes[aliases[match[1]][0]].append(int(match[2]))
    players = defaultdict(list)
    ages = {}
    auditions = []
    sf = Counter()
    slots = Counter()
    for tid, view in views.items():
        profile = age_of_production(view)
        if profile:
            ages[tid] = profile
        for p in view.players:
            if p.projected_starter:
                slots[p.projected_lineup_slot.value]+=1
                if p.roster_slot.value=="BENCH" and p.season_fantasy_points_projection is not None:
                    auditions.append(dict(team=tid,id=p.player_id,name=p.full_name,slot=p.projected_lineup_slot.value,
                                          points=p.season_fantasy_points_projection))
                if p.projected_lineup_slot.value=="SUPERFLEX":
                    sf[p.position.value]+=1
            if p.season_fantasy_points_projection is not None:
                players[p.position.value].append(dict(id=p.player_id,name=p.full_name,team=tid,
                    points=p.season_fantasy_points_projection))
    leaders={pos:sorted(group,key=lambda p:(-p["points"],p["id"]))[:2] for pos,group in players.items()}
    return dict(ages=ages,leaders=leaders,slots=dict(slots),superflex=dict(sf),byes=dict(byes),
                auditions=sorted(auditions,key=lambda p:(-p["points"],p["id"])))
