"""Shared, evidence-based stories for completed games."""
import json
from functools import lru_cache
from math import isfinite
from pathlib import Path
from string import Formatter

from fsffl.persistence.contracts import canonical_fingerprint


@lru_cache(maxsize=1)
def narrative_bank():
    return json.loads(Path(__file__).with_name("static").joinpath("report_narratives.json").read_text())


def render_story(bank, angle, seed, **facts):
    available = {key for key, value in facts.items()
                 if (isinstance(value, str) and value.strip())
                 or (type(value) in (int, float) and isfinite(value))}
    pool = [line for line in bank.get(angle, ())
            if all(key in available for _, key, _, _ in Formatter().parse(line) if key is not None)]
    if not pool:
        return None
    index = int(canonical_fingerprint(seed, angle)[:8], 16) % len(pool)
    headline, body = pool[index].format(**facts).split("\n", 1)
    return dict(headline=headline, body=body)


def almanac_question(bank, outlook, seed, facts, usage):
    """Favor questions supported by specific roster evidence, then vary equally fitting leads."""
    choices = []
    for template in bank.get("almanac_" + outlook, ()):
        fields = {field for _, field, _, _ in Formatter().parse(template) if field}
        if fields <= facts.keys():
            topics = fields & {"firsts", "weak", "flex", "sf"}
            choices.append((-len(topics), usage[template], canonical_fingerprint(seed, template), template))
    if not choices:
        return None
    template = min(choices)[-1]
    usage[template] += 1
    headline, body = template.format(**facts).split("\n", 1)
    return dict(headline=headline, body=body)


def trailing_wins(games):
    run = []
    for game in reversed(games):
        if game["points"] <= game["opposingPoints"] or (run and game["week"] != run[-1]["week"] - 1):
            break
        run.append(game)
    return run


def winning_run(bank, seed, team, run):
    """Describe a verified run supplied newest game first."""
    if len(run) < 3:
        return None
    narrow = sorted((g for g in run if 0 < round(g["points"]-g["opposingPoints"],2) <= 3),
                    key=lambda g: (round(g["points"]-g["opposingPoints"],2), g["week"]))
    if len(narrow)>=2:
        a,b = narrow[:2]
        return render_story(bank, "twoNarrowWins", seed, team=team, count=len(run),
                            average=f"{sum(g['points'] for g in run)/len(run):.1f}",
                            first=a["opponent"], second=b["opponent"], weekA=a["week"], weekB=b["week"],
                            marginA=f"{a['points']-a['opposingPoints']:.2f}", marginB=f"{b['points']-b['opposingPoints']:.2f}")
    tight = min(run, key=lambda g: round(g["points"]-g["opposingPoints"], 2))
    return render_story(bank, "winningRunMargins", seed, team=team, count=len(run),
                        first=run[-1]["week"], last=run[0]["week"], opponent=tight["opponent"],
                        week=tight["week"], margin=f"{tight['points']-tight['opposingPoints']:.2f}",
                        average=f"{sum(g['points'] for g in run)/len(run):.1f}")


def lineup_changes(before, after, names):
    """Compare complete starter sets. Several changes cannot establish slot-for-slot replacements."""
    if not before or not after or len(before) != len(after):
        return []
    entered, left = sorted(after.keys()-before.keys()), sorted(before.keys()-after.keys())
    if not entered or not all(names.get(pid) for pid in left):
        return []
    departing = [names[pid] for pid in left]
    departed = departing[0] if len(left)==1 else ", ".join(departing[:-1]) + " and " + departing[-1]
    return [dict(player=names[pid], departed=departed, points=f"{after[pid]:.2f}",
                 previousPoints=f"{before[left[0]]:.2f}" if len(left)==1 else None,
                 changes=len(entered), player_id=pid) for pid in entered if names.get(pid)]


def roster_decision(team):
    """Find a specific September lineup decision using recorded assignments only."""
    players = sorted(team["players"], key=lambda p: (p["name"], p["id"]))
    starting = [p for p in players if p["slot"] not in {"BENCH", "IR", "TAXI"}]
    bench = [p for p in players if p["slot"] == "BENCH"]
    bank = narrative_bank()
    seed = team["name"]
    firsts = [p for p in team["picks"] if p["round"] == 1]
    flex = next((p for p in starting if p["slot"] == "SUPERFLEX" and p["position"] != "QB"), None)
    qb = next((p for p in starting if p["slot"] == "QB"), None)
    if flex and qb and team["picksKnown"] and len(firsts) >= 2:
        return render_story(bank, "gmSuperflexChoice", seed, qb=qb["name"], flex=flex["name"], count=len(firsts))
    groups = []
    positions = {"QB":"quarterback", "RB":"running back", "WR":"wide receiver", "TE":"tight end"}
    for pos, label in positions.items():
        starters = [p for p in starting if p["position"] == pos]
        reserves = [p for p in bench if p["position"] == pos]
        if starters:
            groups.append((len(reserves), -len(starters), label, starters, reserves))
    if not groups:
        return None
    count, _, position, starters, reserves = min(groups, key=lambda g:g[:3])
    starter_names = [p["name"] for p in starters]
    names = " and ".join(starter_names) if len(starters) <= 2 else ", ".join(starter_names[:-1]) + ", and " + starter_names[-1]
    qbs = [p for p in starting if p["position"] == "QB"]
    spare_qbs = [p for p in bench if p["position"] == "QB"]
    if len(qbs) == 2 and len(spare_qbs) >= 3:
        return render_story(bank, "gmQbRoom", seed, left=qbs[0]["name"], right=qbs[1]["name"],
                            count=len(spare_qbs), reserves=", ".join(p["name"] for p in spare_qbs))
    if team["picksKnown"] and team["picks"] and not firsts and len(qbs)==2:
        pick = min(team["picks"], key=lambda p:(p["year"],p["round"]))
        return render_story(bank, "gmNoFirsts", seed, left=qbs[0]["name"], right=qbs[1]["name"],
                            year=pick["year"], round=pick["round"])
    if count == 1 and len(starters) >= 3:
        other = max(groups, key=lambda g:g[0])
        if other[0] >= 4:
            return render_story(bank, "gmUnevenBench", seed, position=position, lone=reserves[0]["name"],
                                deep=other[2], depth=other[0], names=names)
    if not count:
        return render_story(bank, "gmNoCover", seed, position=position, names=names)
    if count == 1:
        return render_story(bank, "gmOneBackup", seed, position=position, names=names,
                            reserve=reserves[0]["name"])
    return None
