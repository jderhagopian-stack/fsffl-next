"""Short franchise identities from the same opening roster as the GM file."""
from collections import Counter, defaultdict
from math import isfinite

from fsffl.persistence.contracts import canonical_fingerprint
from .periodical_stories import inventory_pitches
from .report_voice import LINES


def franchise_identities(issue):
    chapters = issue.get("chapters") or {}
    slots = (chapters.get("format") or {}).get("slots", {})
    files = {f["id"]: f for f in (issue.get("inventory") or {}).get("teams", ()) if f.get("id")}
    teams = issue.get("teams", ())
    known = all(files.get(t["id"], {}).get("picksKnown") for t in teams)
    years = [p["year"] for f in files.values() for p in f.get("picks", ())] if known else []
    used = set()
    usage = Counter()
    identities = {}
    for team in sorted(teams, key=lambda t: t["id"]):
        file = files.get(team["id"])
        if not file or not team.get("feature"):
            continue
        pitches = _candidates(team, file, chapters, slots, min(years) if years else None)
        seed = (issue.get("season"), issue.get("stateId"), team["id"])
        candidates = []
        for priority, cue, facts in pitches:
            for template in LINES.get("identity_" + cue, ()):
                line = template.format(**facts)
                if template not in used:
                    candidates.append((-priority, usage[cue], canonical_fingerprint(seed, cue, line),
                                       cue, template, line))
        if candidates:
            _, _, _, cue, template, line = min(candidates)
            used.add(template)
            usage[cue] += 1
            identities[team["id"]] = line
    return identities


def _candidates(team, file, chapters, slots, first_year):
    pitches = []
    def offer(priority, cue, **facts):
        pitches.append((priority, cue, facts))

    def pitch_inventory(_priority, _family, cue, **facts):
        offer(1, cue, **facts)

    inventory_pitches(file, slots, pitch_inventory, first_year)
    by_id = {p["id"]:p for p in file.get("players", ())}
    starts = defaultdict(list)
    for player in team.get("players", ()):
        if player["id"] in by_id:
            starts[player["slot"]].append(player)

    def only(slot):
        group = starts.get(slot, ())
        return group[0] if len(group)==1 else None

    def position(player):
        return by_id[player["id"]]["position"] if player else None

    def close(a, b):
        return (a and b and all(isinstance(p.get("points"), (float,int)) and isfinite(p["points"])
                                for p in (a,b)) and abs(a["points"]-b["points"])<=5)

    firsts = sum(p["round"]==1 for p in file["picks"]) if file.get("picksKnown") else None
    rooms = chapters.get("depth", {}).get(team["id"], {})
    qb, sf, flex, te = (only(slot) for slot in ("QB","SUPERFLEX","FLEX","TE"))
    rb = rooms.get("RB", {})
    wr = rooms.get("WR", {})
    tight = rooms.get("TE", {})
    spare = rooms.get("QB", {}).get("reserve")
    state = team.get("competitiveState")
    waves = chapters.get("byes", {}).get(team["id"], ())
    if firsts and firsts>=3 and qb and position(sf)=="QB" and state=="rebuilding":
        if isinstance(sf.get("points"), (int,float)) and 0<=sf["points"]<50:
            offer(8,"picksAndPasser",firsts=firsts,qb=qb["name"])
    if len(starts["RB"])==2 and firsts and firsts>=3 and state=="contender":
        a,b=starts["RB"]
        offer(6,"backsAndCapital",a=a["name"],b=b["name"])
    if len(waves)==1 and firsts==1:
        offer(6,"rentalWeek",week=waves[0])
    if position(flex)=="WR" and close(flex,wr.get("reserve")):
        offer(7,"nearFlexWR",a=flex["name"],b=wr["reserve"]["name"])
    if te and tight.get("reserve") and firsts==1 and state=="contender":
        offer(5,"tePair",a=te["name"],b=tight["reserve"]["name"])
    if position(flex)=="RB" and te and tight and tight.get("reserve") is None:
        offer(6,"backsThinTE",flex=flex["name"],te=te["name"])
    if qb and position(sf)=="QB" and spare and waves:
        offer(4,"thirdPasser",a=qb["name"],b=sf["name"],reserve=spare["name"])
    if firsts==0 and close(rb.get("starter"),rb.get("reserve")):
        offer(7,"coinFlipBack",a=rb["starter"]["name"],b=rb["reserve"]["name"])
    if state=="developing" and firsts:
        for p in starts["WR"]:
            if by_id[p["id"]]["slot"]=="BENCH":
                offer(6,"auditionWR",player=p["name"])
    age=chapters.get("ages",{}).get(team["id"],{})
    if age.get("wr30") and age.get("wr30Share",0)>.5:
        offer(5,"veteranWR",share=round(100*age["wr30Share"]))
    if position(flex)=="TE" and te:
        offer(7,"twoTEJobs",te=te["name"],flex=flex["name"])
    if qb and position(sf) in {"RB","WR","TE"}:
        offer(6,"sfWithoutQB",qb=qb["name"],sf=sf["name"])
    if slots.get("QB")==1 and not slots.get("SUPERFLEX") and qb and spare:
        offer(3,"singleQBDepth",qb=qb["name"],reserve=spare["name"])
    if slots.get("TE",0)>=2 and len(starts["TE"])==slots["TE"]:
        offer(3,"mandatoryTwoTE",count=slots["TE"])
    if slots.get("QB")==2 and len(starts["QB"])==2 and "QB" in rooms and not spare:
        active=sum(p["position"]=="QB" and p["slot"] not in {"IR","TAXI"} for p in by_id.values())
        if active==2:
            offer(4,"twoQBNoSpare")
    if slots.get("FLEX",0)>=2 and len(starts["FLEX"])==slots["FLEX"]:
        offer(3,"severalFlex",count=slots["FLEX"])
    return pitches
