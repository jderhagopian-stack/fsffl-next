"""Offline test of weekly roster history, with a separate matched-window check.

Run python -m scripts.check_sparse_availability PRIVATE_FOLDER. Only aggregates
are emitted. The private NFL finality receipt is required for the 2026 check.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from fsffl.forecast.nflverse_weekly_workload import parse_qualified_weekly_workload
from scripts.backtest_sparse_y23 import peer_weights, predict, scores
from scripts.y23_research_panel import (
    CUTOFF, FIRST_ORIGIN, GSIS, LAST_TARGET, RELEASES, ROSTER_STATUSES, Line,
    historical_periods, issue_rows, snapshot, verified_rows,
)

FIRST_COMPARABLE = 2019
HELD_OUT = 2026
WEEKLY_FILE = "stats_player_week_2026.csv.gz"
# Digest of the sorted, normalized game keys in the independently checked
# official scoreboard receipt. Never build this key set from player stats.
FINAL_KEYS = "c4a85118faf922ca34255a449aac32bf83bdcc0d94d9adbfee260c113611c228"


def observed_window(folder):
    receipt = (folder / "finals.json").read_bytes()
    record = json.loads(receipt)
    if (record["season"] != HELD_OUT or record["completed_week"] != CUTOFF
            or record["stats_source_sha256"] != RELEASES[WEEKLY_FILE]
            or [w["week"] for w in record["weeks"]] != list(range(1, CUTOFF + 1))):
        raise ValueError("Wrong held-out window")
    games = {}
    for week in record["weeks"]:
        for key, game in week["games"].items():
            if (not key.startswith(f'{HELD_OUT}_{week["week"]:02d}_') or key in games
                    or game["state"] != "FINAL" or game["official_phase"] not in {"FINAL", "FINAL_OVERTIME"}
                    or not game["provider_game_id"]):
                raise ValueError("Unverified held-out game")
            games[key] = game["provider_game_id"]
    if (len(set(games.values())) != len(games)
            or sha256("\n".join(sorted(games)).encode()).hexdigest() != FINAL_KEYS):
        raise ValueError("Independent final game set differs")
    capture = parse_qualified_weekly_workload(
        (folder / WEEKLY_FILE).read_bytes(), season=HELD_OUT, completed_week=CUTOFF,
        expected_sha256=RELEASES[WEEKLY_FILE], final_games_receipt_sha256=sha256(receipt).hexdigest(),
        expected_final_game_ids=frozenset(games),
    )
    result = {p.gsis_id: Line(p.recorded_weeks, p.core_hundredths, p.opportunities)
              for p in capture.players}
    if len(result) != len(capture.players):
        raise ValueError("Ambiguous identity in partial target")
    return result


def roster_history(rows, year):
    """One distinct eligible status per player-week, never fill missing weeks."""
    weeks = defaultdict(list)
    cutoff_rows = []
    for r in rows:
        week = int(r["week"])
        if int(r["season"]) != year or r["game_type"] != "REG" or not 1 <= week <= CUTOFF:
            continue
        if r["status"] not in ROSTER_STATUSES or not GSIS.fullmatch(r["gsis_id"]):
            continue
        if week == CUTOFF:
            cutoff_rows.append(r)
        weeks[r["gsis_id"], week].append(r["status"])
    roster = snapshot(cutoff_rows, year)
    history = {key: [] for key in roster}
    for (key, _), states in weeks.items():
        if key in roster and len(states) == 1:
            history[key].append(states[0])
    return roster, history


def status_features(statuses):
    reserve = sum(s in {"RES", "PUP", "NFI", "RSN"} for s in statuses)
    return [len(statuses), statuses.count("ACT"), statuses.count("INA"), reserve, statuses.count("DEV")]


def cohorts(folder, people, annual, partial):
    issues = {}
    for year in range(FIRST_ORIGIN, LAST_TARGET + 1):
        roster, history = roster_history(verified_rows(folder, f"roster_weekly_{year}.csv.gz"), year)
        if year >= FIRST_COMPARABLE and not {"ACT", "INA", "RES", "DEV"} <= {r["status"] for r in roster.values()}:
            raise ValueError("Incompatible status reporting")
        issues[year] = [(key, dict(r, counts=status_features(history[key])))
                        for key, r in issue_rows(people, annual, partial[year], year, roster)]
    return issues


def points(target, key):
    """Realized label for complete target files, including exits from scoring."""
    return target[key].points / 100 if key in target else 0.


def training_rows(issues, targets, origin, lead):
    if lead not in (1, 2) or origin - lead - FIRST_COMPARABLE < 2:
        raise ValueError("Need two settled comparable origins")
    train = []
    for year in range(FIRST_ORIGIN, origin - lead):
        target = targets[year + lead]
        train.extend({**row, lead: points(target, key)} for key, row in issues[year])
    return train


def add_history(rows):
    if any(r["year"] < FIRST_COMPARABLE for r in rows):
        raise ValueError("Earlier status history is not comparable")
    return [dict(r, x=r["x"] + r["counts"]) for r in rows]


def forecast(issues, targets, origin, lead):
    """Fit all methods before opening the outcome file for the held-out year."""
    train = training_rows(issues, targets, origin, lead)
    selected = [(k, r) for k, r in issues[origin] if r["group"] != "ordinary"]
    test = [r for _, r in selected]
    recent = [r for r in train if r["year"] >= FIRST_COMPARABLE]
    base = predict(train, test, lead)
    models = {
        "peers": (base[0], peer_weights(train, test)),
        "original": base,
        "recent": predict(recent, test, lead),
        "history": predict(add_history(recent), add_history(test), lead),
    }
    return selected, models


def evaluate(predictions, observed):
    selected, models = predictions
    actual = np.array([points(observed, k) for k, _ in selected])
    results = {name: scores(y, w, actual) for name, (y, w) in models.items()}
    for i, (_, row) in enumerate(selected):
        _, _, inactive, reserve, _ = row["counts"]
        groups = ["all", row["group"], row["position"], str(row["year"])]
        if row["early_draft"]:
            groups.append("top_100_no_week")
        if row["productive"]:
            groups.append("productive_no_week")
        if row["group"].startswith("no_week"):
            if reserve * 2 >= CUTOFF:
                groups.append("reserve_no_week")
            if inactive * 2 >= CUTOFF:
                groups.append("inactive_no_week")
        yield groups, actual[i], {
            m: {k: values[i] for k, values in metrics.items()} for m, metrics in results.items()
        }


def summarize(rows):
    groups = defaultdict(list)
    for memberships, actual, metrics in rows:
        for name in memberships:
            groups[name].append((actual, metrics))
    result = {}
    for name, items in sorted(groups.items()):
        data = dict(n=len(items), actual=round(float(np.mean([v for v, _ in items])), 5))
        for model in items[0][1]:
            means = {k: float(np.mean([m[model][k] for _, m in items]))
                     for k in ("squared", "crps", "bias", "brier", "abs_error")}
            means["rmse"] = means.pop("squared") ** .5
            data[model] = {k: round(v, 5) for k, v in means.items()}
        result[name] = data
    return result


def run(folder):
    people, annual, partial = historical_periods(folder)
    issues = cohorts(folder, people, annual, partial)
    full, held = {}, {}
    for lead in (1, 2):
        rows = []
        for origin in range(2023, LAST_TARGET - lead + 1):
            fit = forecast(issues, annual, origin, lead)
            rows.extend(evaluate(fit, annual[origin + lead]))
        full[f"Y{lead + 1}"] = summarize(rows)
        held[f"Y{lead + 1}"] = forecast(issues, partial, HELD_OUT - lead, lead)
    observed = observed_window(folder)
    return {"full": full, "weeks_1_to_15_2026": {
        name: summarize(evaluate(fit, observed)) for name, fit in held.items()
    }}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private_inputs", type=Path)
    print(json.dumps(run(parser.parse_args().private_inputs), indent=2, allow_nan=False))
