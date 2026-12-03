"""Shared story pitches driven by a report's own dated games, receipts or roster."""
import re
from collections import Counter
from math import isfinite

from .report_storylines import narrative_bank, render_story


def scorecard_story(bank, seed, team, games, *, used_headlines=None):
    """One angle on the latest finalized head-to-head game."""
    if not games:
        return None
    game = games[-1]
    week = game["week"]
    points, against = game["points"], game["opposingPoints"]
    if not all(isinstance(x,(int,float)) and isfinite(x) for x in (points, against)):
        return None
    margin = round(points-against, 2)
    facts = dict(team=team, opp=game["opponent"], week=week, pts=f"{points:.2f}",
                 against=f"{against:.2f}", gap=f"{abs(margin):.2f}")
    old = games[:-1]
    adjacent = old and old[-1]["week"] == week-1
    keys = []
    if adjacent:
        prev = old[-1]
        scored = prev["points"]
        net = round(scored-prev["opposingPoints"],2)
        facts.update(old=f"{scored:.2f}", oldgap=f"{abs(net):.2f}")
        if margin == 0 and net:
            keys.append("tieAfterWin" if net>0 else "tieAfterLoss")
        elif net == 0 and margin:
            keys.append("winAfterTie" if margin>0 else "lossAfterTie")
        if len(old)>=3 and [g["week"] for g in old[-3:]] == list(range(week-3,week)):
            margins = [round(g["points"]-g["opposingPoints"],2) for g in old[-3:]]
            if margin>0 and max(margins)<0:
                keys.append("endSlide")
            if margin<0 and min(margins)>0:
                keys.append("endRun")
        if 0 < abs(margin)<=3 and 0 < abs(net)<=3:
            keys.append("backToBackTight")
        if len(old)>=2 and old[-2]["week"]==week-2:
            two = old[-2]["points"]
            facts["two"] = f"{two:.2f}"
            if two < scored < points or two > scored > points:
                keys.append("threeUp" if points>scored else "threeDown")
        if net*margin<0 and scored != points:
            keys.append(("winAfterLoss" if points>scored else "winWithLess") if margin>0
                        else ("lossWithMore" if points>scored else "lossAfterWin"))
    rematch = next((g for g in reversed(old) if g["opponent"]==game["opponent"]),None)
    if rematch and margin:
        first = round(rematch["points"]-rematch["opposingPoints"],2)
        if first:
            facts["first"] = rematch["week"]
            keys.insert(0, ("revenge" if first<0 else "doubleWin") if margin>0
                        else ("caught" if first>0 else "doubleLoss"))
    if len(old)>=2 and [g["week"] for g in games] == list(range(1,week+1)):
        if margin<0 and points>max(g["points"] for g in old):
            keys.insert(0,"peakLoss")
        if margin>0 and points<min(g["points"] for g in old):
            keys.insert(0,"floorWin")
    if not margin:
        keys.append("tie")
    elif abs(margin)<=1:
        keys.append("squeakWin" if margin>0 else "squeakLoss")
    elif abs(margin)>=30:
        keys.append("wideWin" if margin>0 else "wideLoss")
    for key in keys:
        angle = "desk_" + key
        pool = bank.get(angle, ())
        if used_headlines:
            pool = [line for line in pool if line.split("\n",1)[0].format(**facts) not in used_headlines]
        story = render_story({angle:pool},angle,seed,**facts)
        if story:
            if used_headlines is not None:
                used_headlines.add(story["headline"])
            return story
    return None


def receipt_asset(label):
    """Read the Almanac's canonical display terms; Trade Annual supplies typed assets."""
    pick = re.fullmatch(r".+ · (\d{4}) Round (\d+)",label)
    if pick:
        return ("pick", int(pick[1]), int(pick[2]), label)
    return ("faab" if re.fullmatch(r"\$\d+ FAAB",label) else "player", None, None, label)


def receipt_story(seed, team, incoming, outgoing):
    if not incoming or not outgoing:
        return None
    def shape(side):
        return Counter(a[0] for a in side)
    def rounds(side):
        return [r for kind,_,r,_ in side if kind=="pick"]
    got, sent = shape(incoming),shape(outgoing)
    gr,sr = rounds(incoming),rounds(outgoing)
    if any(type(r) is not int or r<1 for r in gr+sr):
        return None
    key = None
    if set(got)==set(sent)=={"pick"}:
        key = "picksOnly"
        years = {a[1] for a in incoming+outgoing}
        if len(gr)==len(sr)==1 and gr==sr and None not in years and len(years)==2:
            key = "yearRoll" if incoming[0][1]>outgoing[0][1] else "yearAdvance"
        elif len(years)==1 and None not in years:
            if len(gr)==1 and len(sr)>1 and gr[0]<min(sr): key="moveUp"
            if len(sr)==1 and len(gr)>1 and sr[0]<min(gr): key="moveDown"
    elif set(got)==set(sent)=={"player"}:
        if len(incoming)==len(outgoing)==1: key="playerSwap"
        elif len(incoming)==2 and len(outgoing)==1: key="oneForPair"
        elif len(incoming)==1 and len(outgoing)==2: key="pairForOne"
        elif min(len(incoming),len(outgoing))>=2: key="allPlayerBundle"
    elif got=={"player":1} and set(sent)=={"pick"}:
        if len(sr)==1: key={1:"firstForPlayer",2:"secondForPlayer"}.get(sr[0],"lateForPlayer")
        elif min(sr)>=2: key="laterBundle"
        elif sr.count(1)>=2: key="firstBundle"
    elif sent=={"player":1} and got=={"pick":1}:
        key={1:"playerForFirst",2:"playerForSecond"}.get(gr[0],"playerForLate")
    elif got=={"player":1} and set(sent)=={"player","pick"} and sent["player"]==1:
        if len(sr)==1: key={1:"onePlusFirst",2:"onePlusSecond"}.get(sr[0],"onePlusLate")
        elif min(sr)>=2: key="playerLaterBundle"
    elif set(sent)=={"faab"} and got=={"player":1}: key="cashBuys"
    elif set(got)=={"faab"} and sent=={"player":1}: key="cashSale"
    elif "faab" in sent and len(sent)>1: key="cashRider"
    if key:
        angle="desk_"+key
        story=render_story(narrative_bank(),angle,seed,team=team,
                            got=", ".join(a[3] for a in incoming),sent=", ".join(a[3] for a in outgoing))
        if story:
            return dict(story,angle=angle)
    return None


def inventory_pitches(team, slots, pitch, first_year=None):
    def offer(key, **facts):
        pitch(1, "inventory", key, team=team["name"], **facts)
    if team.get("picksKnown"):
        picks=team["picks"]
        if not picks: offer("emptyHand")
        if len(picks)==1: offer("lonePick",year=picks[0]["year"],round=picks[0]["round"])
        years={p["year"] for p in picks}
        if len(picks)>=3 and len(years)==1: offer("singleClass",total=len(picks),year=min(years))
        classes={p["year"] for p in picks if p["round"]==1}
        if len(classes)>=3: offer("manyClasses",count=len(classes))
        group=[p for p in picks if p["year"]==first_year]
        if group:
            counts=Counter(p["round"] for p in group)
            firsts=counts[1]
            base=dict(year=first_year,total=len(group))
            if not firsts: offer("noNextFirst",**base)
            if firsts==2: offer("doubleNextFirst",**base)
            if firsts>=3: offer("threeNextFirst",count=firsts,**base)
            if min(counts)>=3: offer("onlyLate",**base)
            if set(counts)=={1}: offer("onlyEarly",**base)
            origins=[p.get("origin") for p in group if p["round"]==1]
            if origins and all(origins):
                if team["name"] not in origins: offer("noOwnFirst",**base)
                elif len(set(origins))>1: offer("ownPlusOther",**base)
            for r,key in ((2,"secondsPile"),(3,"thirdsPile")):
                if counts[r]>=3: offer(key,count=counts[r],**base)
    players=team.get("players",[])
    for pos in sorted({p["position"] for p in players}):
        roles=Counter(p["slot"] for p in players if p["position"]==pos)
        active=sum(n for k,n in roles.items() if k not in {"IR","TAXI"})
        if pos in {"QB","RB","WR","TE"} and active and active==slots.get(pos):
            offer("thin"+pos,pos=pos,count=active)
        if pos=="QB" and roles["TAXI"]: offer("taxiQB",count=roles["TAXI"])
        for slot,key,minimum in (("IR","irCluster",2),("TAXI","taxiCluster",2),("BENCH","benchCrowd",4)):
            if roles[slot]>=minimum: offer(key,pos=pos,count=roles[slot])
