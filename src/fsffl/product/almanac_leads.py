"""Choose opening arguments from one preseason issue. Priorities are editorial only."""
from collections import Counter, defaultdict
from datetime import date
from math import isfinite

from fsffl.persistence.contracts import canonical_fingerprint

from .periodical_stories import inventory_pitches, receipt_asset, receipt_story
from .report_storylines import narrative_bank, render_story


def _number(value):
    return type(value) in (int, float) and isfinite(value)


def _position_stories(teams, chapters, slots, pitch):
    rooms = defaultdict(list)
    for p in chapters.get("scouts", ()):
        if p["slot"] not in {"IR", "TAXI"}:
            rooms[p["team"], p["pos"]].append(p)
    specialist = {"K": "specialist", "DST": "specialist", "DEF": "specialist", "DL": "front", "DE": "front",
                  "DT": "front", "LB": "linebacker", "DB": "secondary", "CB": "secondary",
                  "S": "secondary"}
    for pos, count in slots.items():
        if not isinstance(count, int) or count < 1:
            continue
        depth = count
        if pos == "QB":
            depth += slots.get("SUPERFLEX", 0)
            key = "superflex" if depth > count else "twoQB" if depth > 1 else "oneQB"
        elif pos == "WR":
            key = "deepWR" if count >= 3 else "twoWR" if count == 2 else "oneWR"
        elif pos == "RB":
            key = "multiRB" if count > 1 else "oneRB"
        elif pos == "TE":
            key = "twoTE" if count > 1 else "oneTE"
        else:
            key = specialist.get(pos)
        if not key:
            continue
        board = []
        for team in teams:
            room = rooms[team["id"], pos]
            if len(room) >= depth and all(_number(p["points"]) for p in room):
                player = sorted(room, key=lambda p: (-p["points"], p["id"]))[depth-1]
                board.append((player["points"], team["id"], player["name"], team["name"]))
        if len(board) < max(2, (2*len(teams)+2)//3):
            continue
        board.sort()
        low, high = board[0], board[-1]
        gap = high[0] - low[0]
        if gap < 1 or high[0] <= 0:
            continue
        # A visibly large gap in a mandatory deeper slot can carry the cover.
        priority = 3 if depth > 1 and gap >= high[0]*.35 else 1
        pitch(priority, "lineup", key, pos=pos, n=depth, player=high[2], team=high[3],
              rival=low[2], other=low[3], gap=f"{gap:.0f}")


def opening_stories(issue):
    chapters = issue.get("chapters") or {}
    teams = sorted(issue.get("teams", ()), key=lambda t: t["id"])
    if not chapters or not teams:
        return []
    fmt = chapters.get("format") or {}
    choices = []
    seed = (issue.get("season"), issue.get("stateId"), issue.get("asOf"))

    def pitch(priority, family, key, **facts):
        angle = "opening_" + key
        story = render_story(narrative_bank(), angle, (*seed, facts), **facts)
        if story:
            choices.append((priority, canonical_fingerprint(seed, angle, facts), family, angle, story))

    _position_stories(teams, chapters, fmt.get("slots", {}), pitch)
    holdings = {t["id"]: sum(p["round"] == 1 for p in t["picks"])
                for t in (issue.get("inventory") or {}).get("teams", ()) if t.get("picksKnown")}
    files = (issue.get("inventory") or {}).get("teams", ())
    years = [p["year"] for t in files if t.get("picksKnown") for p in t["picks"]]
    first_year = min(years) if years and len(holdings)==len(teams) else None
    def inventory_pitch(priority, family, key, **facts):
        angle = "desk_"+key
        story = render_story(narrative_bank(),angle,(*seed,facts),**facts)
        if story:
            choices.append((priority, canonical_fingerprint(seed,angle,facts), family, angle, story))
    names = {t["id"]:t["name"] for t in teams}
    for file in files:
        if file.get("id") not in names:
            continue
        inventory_pitches(dict(file,name=names[file["id"]]),fmt.get("slots",{}),inventory_pitch,first_year)
    places = fmt.get("playoffs")
    if all(_number(t.get("wins")) for t in teams) and isinstance(places, int) and 0 < places < len(teams):
        ranked = sorted(teams, key=lambda t: -t["wins"])
        top = ranked[0]
        for i, team in enumerate(ranked):
            firsts = holdings.get(team["id"])
            key = None
            if firsts is None:
                continue
            if i == 0 and top["wins"] > ranked[1]["wins"]:
                key = "favoriteBare" if not firsts else "favoriteRich" if firsts >= 4 else None
            if i < places and firsts == 1 and team["wins"] > ranked[places]["wins"]:
                key = "chaserLast"
            if (i >= places and team["wins"] < ranked[places-1]["wins"] and firsts >= 4
                    and len(holdings) == len(teams) and firsts == max(holdings.values())):
                key = "stockpile"
            if key:
                pitch(4 if key == "favoriteBare" else 2, "capital", key, team=team["name"],
                      firsts=firsts, left=firsts-1, wins=f"{team['wins']:.1f}")
        inside, outside = ranked[places-1:places+1]
        gap = inside["wins"]-outside["wins"]
        if .05 <= gap <= .5:
            pitch(2, "race", "bubble", team=inside["name"], other=outside["name"],
                  gap=f"{gap:.1f}", places=places)
    if len(teams) >= 2 and all(_number(t.get("title")) and 0 <= t["title"] <= 1 for t in teams):
        a, b = sorted(teams, key=lambda t: -t["title"])[:2]
        if b["title"] > 0 and a["title"]-b["title"] <= .02:
            pitch(2, "race", "openRace", team=a["name"], other=b["name"], odds=f"{100*a['title']:.1f}",
                  next=f"{100*b['title']:.1f}", gap=f"{100*(a['title']-b['title']):.1f}")
    positions = {p["id"]: p["pos"] for p in chapters.get("scouts", ())}
    for t in teams:
        weeks = sorted(set(chapters.get("byes", {}).get(t["id"], ())))
        if weeks:
            pitch(2 if len(weeks)>1 else 1, "schedule", "repeatBye" if len(weeks)>1 else "bye",
                  team=t["name"], week=weeks[0], weeks=", ".join(map(str, weeks)))
        profile = chapters.get("ages", {}).get(t["id"], {})
        share = profile.get("wr30Share")
        if profile.get("wr30") and _number(share) and share > .5:
            pitch(2, "age", "oldReceivers", team=t["name"], share=f"{100*share:.0f}")
        flex = [p for p in t.get("players", ()) if p["slot"] == "FLEX"]
        flex_slots = fmt.get("slots", {}).get("FLEX", 0)
        if flex_slots and len(flex) == flex_slots:
            kinds = [positions.get(p["id"]) for p in flex]
            if all(pos in {"RB","WR","TE"} for pos in kinds):
                key = None
                if len(flex) >= 2:
                    key = "flexMix" if len(set(kinds)) > 1 else "flexStack"
                elif kinds == ["TE"]:
                    key = "flexTE"
                if key:
                    pitch(2, "lineup", key, team=t["name"], players=", ".join(p["name"] for p in flex),
                          slots=len(flex), pos=kinds[0])
        for p in t.get("players", ()):
            if fmt.get("slots", {}).get("SUPERFLEX") and p["slot"] == "SUPERFLEX" and positions.get(p["id"]) in {"RB","WR","TE"}:
                pitch(2, "lineup", "flexPass", team=t["name"], player=p["name"])
    tape = issue.get("tradeTape") or []
    activity = Counter(p["name"] for deal in tape for p in deal["parties"])
    for name, count in activity.items():
        if count >= 3 and count == max(activity.values()):
            pitch(2, "trade", "tradeDesk", team=name, count=count, total=len(tape))
    for deal in tape:
        trade_day = date.fromisoformat(deal["date"]).strftime("%B %d").replace(" 0", " ")
        parties = sorted(p["name"] for p in deal["parties"])
        if len(parties) >= 3:
            pitch(2, "trade", "manyClubs", count=len(parties),
                  date=trade_day, clubs=", ".join(parties))
        for side in deal["parties"]:
            receipt = receipt_story((seed,deal["date"],side["name"]),side["name"],
                                    [receipt_asset(a) for a in side["incoming"]],
                                    [receipt_asset(a) for a in side["outgoing"]])
            if receipt:
                choices.append((1,canonical_fingerprint(seed,receipt),"trade",receipt["angle"],receipt))
            firsts = sum(asset.endswith(" Round 1") for asset in side["incoming"])
            team = next((t for t in teams if t["name"] == side["name"]), None)
            if not team:
                continue
            starters = [p["name"] for p in team.get("players", ()) if p["name"] in side["incoming"]]
            if len(starters) >= 2 and firsts:
                pitch(3, "trade", "jobsAndRights", team=side["name"], players=", ".join(starters[:-1])+" and "+starters[-1],
                      firsts=firsts, date=trade_day,
                      price=side["outgoing"][0] if len(side["outgoing"])==1 else None)
            elif firsts >= 3:
                pitch(3, "trade", "pickHaul", team=side["name"], firsts=firsts, date=trade_day)

    # Within an editorial tier use an edition-stable tie break. Give the editor
    # three different subjects before offering a second take on one subject.
    leads = {}
    for _, _, family, angle, story in sorted(choices, key=lambda choice: (-choice[0], choice[1])):
        leads.setdefault(family, dict(story, angle=angle))
        if len(leads) == 3:
            break
    return list(leads.values())
