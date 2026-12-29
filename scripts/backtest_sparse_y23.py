"""Offline Week 15 sparse-coverage challenger. No production model or outputs.

Run from the checkout with python -m scripts.backtest_sparse_y23 PRIVATE_FOLDER.
Write only aggregate diagnostics to stdout. The input files and individual
forecasts stay private. See y23_research_panel and the annual workstream.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor

from scripts.y23_research_panel import LAST_TARGET, build_panel

FIRST_TEST = 2020
TREE_COUNT = 96
MIN_LEAF = 12
SEED = 706


def split(panel, origin, lead):
    """Training labels must have settled before the issue season."""
    if lead not in (1, 2) or origin + lead > LAST_TARGET:
        raise ValueError("A complete historical Y2 or Y3 target is required")
    train = [row for row in panel if row["year"] + lead < origin]
    test = [row for row in panel if row["year"] == origin and row["group"] != "ordinary"]
    if not train or not test or any(lead not in row for row in train + test):
        raise ValueError("Incomplete evaluation fold")
    return train, test


def leaf_weights(train, test):
    """Each tree contributes equal probability, split across its leaf's observations."""
    if train.shape[1] != test.shape[1] or not train.shape[1]:
        raise ValueError("Incompatible leaf assignments")
    weights = np.zeros((len(test), len(train)))
    for tree in range(train.shape[1]):
        members = defaultdict(list)
        for i, leaf in enumerate(train[:, tree]):
            members[leaf].append(i)
        for j, leaf in enumerate(test[:, tree]):
            idx = members.get(leaf)
            if not idx:
                raise ValueError("No historical outcomes in a predicted leaf")
            weights[j, idx] += 1.0 / (len(idx) * train.shape[1])
    return weights


def peer_weights(train, test):
    """Simple comparator with the same position and evidence at the same cutoff."""
    groups = defaultdict(list)
    for i, r in enumerate(train):
        groups[r["position"], r["group"]].append(i)
    weights = np.zeros((len(test), len(train)))
    for j, r in enumerate(test):
        idx = groups.get((r["position"], r["group"]))
        if not idx:
            raise ValueError("Empty position and evidence pool")
        weights[j, idx] = 1.0 / len(idx)
    return weights


def draft_weights(train, test):
    """Exploratory only. Pool nearby draft picks, ignoring first-year usage."""
    weights = np.zeros((len(test), len(train)))
    for j, row in enumerate(test):
        pick = row["selection"]
        if not pick or row["group"] != "no_week_drafted_rookie":
            raise ValueError("Expected a current draft pick without a recorded week")
        peers = sorted((abs(item["selection"] - pick), i) for i, item in enumerate(train)
                       if item["position"] == row["position"] and item["selection"])
        if not peers:
            raise ValueError("Missing historical draft peers")
        limit = peers[min(20, len(peers)) - 1][0]
        idx = [i for distance, i in peers if distance <= limit]
        weights[j, idx] = 1.0 / len(idx)
    return weights


def scores(values, weights, actual):
    """Empirical predictive distribution. CRPS is E|X-y| minus E|X-X'| / 2."""
    if (weights.shape != (len(actual), len(values)) or np.any(weights < 0)
            or not np.isfinite(values).all() or not np.isfinite(actual).all()
            or not np.allclose(weights.sum(axis=1), 1.0, atol=1e-10, rtol=0)):
        raise ValueError("Invalid empirical distribution")
    order = np.argsort(values)
    w, x = weights[:, order], values[order]
    cdf = np.cumsum(w, axis=1)
    mean = w @ x
    prob = w @ (x > 0)
    error = mean - actual
    lower = x[np.argmax(cdf >= .1, axis=1)]
    upper = x[np.argmax(cdf >= .9, axis=1)]
    return dict(
        bias=error, abs_error=np.abs(error), squared=error ** 2,
        crps=(w * (np.abs(x - actual[:, None]) - x * (2 * cdf - w - 1))).sum(axis=1),
        positive=prob, brier=(prob - (actual > 0)) ** 2,
        covered=(lower <= actual) & (actual <= upper), width=upper - lower,
        effective_n=1.0 / (w * w).sum(axis=1),
    )


def predict(train, test, lead, *, use_status=True):
    """Offline forecast before reading any evaluation outcomes.

    Return observed outcomes and their probabilities. Restrict callers to one
    issue season and reject any fitting label that was not then observable.
    """
    years = {r["year"] for r in test}
    if (lead not in (1, 2) or len(years) != 1 or not train
            or any(r["group"] == "ordinary" for r in test)
            or any(r["year"] + lead >= min(years) or lead not in r for r in train)):
        raise ValueError("Invalid low-evidence population or target cutoff")
    X = np.asarray([r["x"] for r in train])
    query = np.asarray([r["x"] for r in test])
    if not use_status:
        # Sensitivity only. The three status indicators follow position,
        # age, experience, draft availability and pick.
        X, query = (np.delete(matrix, [8, 9, 10], axis=1) for matrix in (X, query))
    y = np.asarray([r[lead] for r in train])
    model = ExtraTreesRegressor(n_estimators=TREE_COUNT, max_features=.85, min_samples_leaf=MIN_LEAF,
                                random_state=SEED, n_jobs=1, bootstrap=False)
    model.fit(X, y)
    weights = leaf_weights(model.apply(X), model.apply(query))
    if not np.allclose(weights @ y, model.predict(query), rtol=0, atol=1e-9):
        raise ValueError("Predictive distribution does not reproduce the point forecast")
    return y, weights


def evaluate(train, test, lead, *, use_status=True):
    y, weights = predict(train, test, lead, use_status=use_status)
    actual = np.asarray([r[lead] for r in test])
    challenger = scores(y, weights, actual)
    peers = scores(y, peer_weights(train, test), actual)
    drafted = [i for i, r in enumerate(test) if r["group"] == "no_week_drafted_rookie" and r["selection"]]
    draft = {}
    if drafted:
        w = draft_weights(train, [test[i] for i in drafted])
        results = scores(y, w, actual[drafted])
        draft = {i: {key: value[j] for key, value in results.items()} for j, i in enumerate(drafted)}
    for i, row in enumerate(test):
        yield dict(group=row["group"], position=row["position"], year=row["year"],
                   practice=row["practice"], productive=row["productive"], early_draft=row["early_draft"],
                   actual=actual[i], last=row["last"], draft=draft.get(i),
                   challenger={k: v[i] for k, v in challenger.items()},
                   peers={k: v[i] for k, v in peers.items()})


def metrics(rows):
    def mean(a):
        return round(float(np.mean(a)), 5)

    def rmse(squared):
        return round(float(np.sqrt(np.mean(squared))), 5)

    result = dict(n=len(rows), mean=mean([r["actual"] for r in rows]),
                  positive=mean([r["actual"] > 0 for r in rows]),
                  last_rmse=rmse([(r["actual"] - r["last"]) ** 2 for r in rows]),
                  zero_rmse=rmse([r["actual"] ** 2 for r in rows]))
    methods = ["challenger", "peers"]
    if all(r["draft"] is not None for r in rows):
        methods.append("draft")
    for method in methods:
        items = [r[method] for r in rows]
        result[method] = {key: mean([r[key] for r in items]) for key in items[0] if key != "squared"}
        result[method]["rmse"] = rmse([r["squared"] for r in items])
    return result


def backtest(panel, lead, *, use_status=True):
    rows, boundaries = [], []
    for year in range(FIRST_TEST, LAST_TARGET - lead + 1):
        train, test = split(panel, year, lead)
        rows.extend(evaluate(train, test, lead, use_status=use_status))
        boundaries.append(dict(issue=year, latest_training_target=max(r["year"] for r in train)+lead,
                               training=len(train), tested=len(test)))
    result = {"folds": boundaries, "all": metrics(rows),
              "without_practice": metrics([r for r in rows if not r["practice"]])}
    drafted = [r for r in rows if r["draft"] is not None]
    if drafted:
        result["current_draft"] = metrics(drafted)
        early = [r for r in drafted if r["early_draft"]]
        if early:
            result["current_draft_top_100"] = metrics(early)
    # Exploratory stress groups, excluded from model inputs and selection.
    for key in ("early_draft", "productive"):
        sample = [r for r in rows if r[key]]
        if sample:
            result[key] = metrics(sample)
    for key in ("group", "year", "position"):
        result[key] = {v: metrics([r for r in rows if r[key] == v]) for v in sorted({r[key] for r in rows})}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private_inputs", type=Path)
    parser.add_argument("--without-status", action="store_true", help="Run status-blind sensitivity only")
    args = parser.parse_args()
    panel, omitted = build_panel(args.private_inputs)
    results = {f"Y{lead+1}": backtest(panel, lead, use_status=not args.without_status) for lead in (1, 2)}
    print(json.dumps(dict(uses_status=not args.without_status, origin_rows=len(panel), missing_metadata=omitted, **results), indent=2))


if __name__ == "__main__":
    main()
