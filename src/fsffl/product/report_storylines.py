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
