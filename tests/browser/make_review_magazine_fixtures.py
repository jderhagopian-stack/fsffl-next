"""Synthetic inputs exercising the actual composition for an independent book and a large league."""
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
from runpy import run_path

composer = run_path(str(Path(__file__).resolve().parents[2] / "src/fsffl/product/year_in_review.py"))["compose_review"]


def fixture(year, count, weeks, stressful):
    first=datetime(year,9,1,tzinfo=UTC)
    dates={i:first+timedelta(days=7*(i-1)) for i in range(1,weeks+4)}
    teams, games, weekly, names={},{},{},{}
    for r in range(1,count+1):
        name = ("The Upper Valley and Metropolitan Football Association " + str(r)
                if stressful and r%3==0 else f"Franchise {r:02}")
        teams[r]=dict(id=str(r),name=name,weekly=[],wins=0,ties=0)
        names[str(r)]="Player "+str(r)
        names[f"b{r}"]="Surging Starter "+str(r)
        names[f"f{r}"]="Fading Starter "+str(r)
    rotation=list(teams)
    close=None
    for week in range(1,weeks+1):
        scores={rid:round(91+rid*1.98+(week*17+rid*19+week*rid*5)%64,2) for rid in teams}
        if stressful:
            scores[1]+=55
        elif week==1:
            scores[1]=scores[2]-.02
        opponents=dict(zip(rotation,reversed(rotation)))
        if not stressful and week==1:
            # Swap the rotation pair directly to place franchise 1 against 2.
            a,b=opponents[1],opponents[2]
            if a!=2:
                opponents.update({1:2,2:1,a:b,b:a})
        weekly[str(week)]=[
            dict(roster_id=r,starters=[str(r),f"b{r}",f"f{r}"],
                 starters_points=[round(v/3,2),6 if week<=weeks//2 else 16,17 if week<=weeks//2 else 8])
            for r,v in scores.items()]
        for rid,score in scores.items():
            op=opponents[rid]
            v=scores[op]
            row=dict(week=week,opponent=teams[op]["name"],points=score,opposingPoints=v,
                     allPlay=sum((score>s)+.5*(score==s) for other,s in scores.items() if other!=rid)/(count-1),
                     won=score>v,tied=score==v)
            games.setdefault(str(rid),[]).append(row)
            if score>v and (close is None or round(score-v,2)<close["margin"]):
                close=dict(team=teams[rid]["name"],margin=round(score-v,2),**row)
            team=teams[rid];team["weekly"].append(score);team["wins"]+=score>v;team["ties"]+=score==v
        rotation.insert(1,rotation.pop())
    for team in teams.values():
        g=games[team["id"]]
        team.update(points=round(sum(team["weekly"]),2),
                    record=f'{team["wins"]}–{weeks-team["wins"]-team["ties"]}',
                    allPlay=round(sum(q["allPlay"] for q in g),2),best=max(g,key=lambda q:q["points"]),
                    loss=max((q for q in g if not q["won"] and not q["tied"]),key=lambda q:q["points"],default=None))
    ranked=sorted(teams.values(),key=lambda r:-r["points"])
    issue=dict(kind="review",season=year,weeks=weeks,teams=ranked,closest=close,
               final=dict(winner=ranked[0]["name"],loser=ranked[1]["name"],week=weeks+3,points=174.3,against=100.77))
    tape=[dict(status="complete",status_updated=(dates[1]-timedelta(days=2)).timestamp()*1000,
               transaction_id="a",type="trade",adds={"2":2},drops={"2":1},
               draft_picks=[dict(season="2027",round=1,roster_id=2,previous_owner_id=2,owner_id=1)],
               waiver_budget=[dict(sender=2,receiver=1,amount=10)]),
          dict(status="complete",status_updated=(dates[2]-timedelta(days=2)).timestamp()*1000,
               transaction_id="b",type="waiver",adds={"3":3},drops={})]
    issue["editorial"]=composer(issue,dict(weeks=weekly,rosters=[dict(roster_id=r) for r in teams],transactions=tape if stressful else None),games,names,dates)
    return issue


print(json.dumps([fixture(2024,8,8,False),fixture(2025,22,14,True)]))
