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
