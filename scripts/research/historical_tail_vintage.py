"""Offline Foundation 4 terminal component at a prior year-end.

The modern procedure and historical data revisions are retrospective. These
research fits cannot establish the value of a full historical Career board.
"""
from hashlib import sha256
from io import BytesIO
import argparse
import json
from pathlib import Path
from zipfile import ZipFile
from tempfile import NamedTemporaryFile

from fsffl.value import shapley_intrinsic

import numpy as np
import pandas as pd

from scripts import run_foundation4_career_tail_research as tail


SOURCE_DIGEST = "ea72f312148f01b8066419e8f12cb3a04a4dbbd99fd6e0b7dc975c65cc2446b5"


def build_release(source, annual_phi, season):
    past = source.loc[source.season < season]
    if past.empty or past.season.max() != season - 1:
        raise ValueError("last completed football season missing")
    rows = tail._build_rows(past, annual_phi, right_censor_boundary=season-2)
    rolling = tail._rolling_validation(rows)
    supported, _ = tail._candidate_disposition(rolling)
    eligible = rows.loc[~rows.right_censored]
    holdout = eligible.loc[eligible.base_season == tail.FINAL_HOLDOUT_ORIGIN]
    train = eligible.loc[(eligible.base_season < tail.FINAL_HOLDOUT_ORIGIN)
                         & ~eligible.player_id.isin(holdout.player_id)]
    evaluated = tail._predict(holdout, tail._fit_models(train))
    fitted = tail._fit_models(eligible)
    last = past.loc[(past.season == season-1) & past.position.isin(("QB","RB","WR","TE"))].dropna(
        subset=["age_years","experience_years"]).copy()
    prior = last.player_id.map(past.loc[past.season == season-2].set_index("player_id").fantasy_points)
    last["log_current_points"] = np.log1p(last.fantasy_points.clip(lower=0))
    last["log_prior_points"] = np.log1p(prior.fillna(0).clip(lower=0))
    last["prior_missing"] = prior.isna().astype(float)
    predictions = tail._predict(last,fitted)
    metrics = {k:tail._metrics(evaluated,k) for k in ("zero_tail",*tail.CANDIDATES)}
    # Correlation is undefined for constant predictions such as the zero-tail baseline.
    for scores in metrics.values():
        if not np.isfinite(scores["spearman"]):
            scores["spearman"] = None
    return dict(component="year_end_terminal_y8plus", method=tail.MODEL_VERSION,
                vintage=season, feature_base_season=season-1, last_label_season=int(past.season.max()),
                source_digest=SOURCE_DIGEST, complete_label_rows=len(eligible),
                censored_label_rows=len(rows)-len(eligible), holdout_rows=len(holdout),
                candidate_metrics=metrics,
                supported_methods=supported,
                fits={f"{position}/{method}":v for (position,method),v in fitted.items()},
                player_rows=predictions[["player_id","position",*supported]].to_dict("records"),
                publication_ready=False)


def _write_json(path, value):
    with NamedTemporaryFile(mode="w",dir=path.parent,delete=False) as staged:
        tmp = Path(staged.name)
        try:
            json.dump(value,staged,sort_keys=True,allow_nan=False)
            staged.flush()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def _year_phi(group, rules, cache):
    year = int(group.season.iloc[0])
    # Keep source row order: it is an input to permutation sampling.
    data = group[["player_id","position","fantasy_points"]].to_csv(index=False)
    digest = sha256(data.encode())
    for module in (tail,shapley_intrinsic):
        digest.update(Path(module.__file__).read_bytes())
    digest.update(rules.model_dump_json().encode())
    digest.update(str(year).encode())
    path = cache / f"annual-{year}-{digest.hexdigest()}.json"
    if path.exists():
        saved = json.loads(path.read_bytes())
        encoded = json.dumps(saved["points"],sort_keys=True).encode()
        if sha256(encoded).hexdigest() == saved["digest"]:
            return {(year,k):v for k,v in saved["points"].items()}
        raise ValueError("annual Shapley cache failed integrity check")
    values = tail._annual_shapley(group,rules)
    points = {pid:value for (_,pid),value in values.items()}
    _write_json(path,dict(points=points,digest=sha256(json.dumps(points,sort_keys=True).encode()).hexdigest()))
    return values


def run(source_zip, seasons, output):
    raw = source_zip.read_bytes()
    if sha256(raw).hexdigest() != SOURCE_DIGEST:
        raise ValueError("unrecognized Foundation 4 source bundle")
    with ZipFile(BytesIO(raw)) as archive:
        frame = pd.read_csv(archive.open("PLAYER_SEASONS.csv"))
    years = sorted(set(seasons))
    if not years or min(years)<2022 or max(years)>2025:
        raise ValueError("supported study origins are 2022–25")
    output.mkdir(mode=0o700,parents=True,exist_ok=True)
    # Compute a common season only once. _build_rows sums labels only through
    # the last season in its own historical frame.
    matured = frame.loc[frame.season.between(frame.season.min()+7,max(years)-1)]
    cache = output / "annual"
    cache.mkdir(mode=0o700,exist_ok=True)
    phi = {}
    for _, group in matured.groupby("season",sort=True):
        phi.update(_year_phi(group,tail._rules(),cache))
    for year in years:
        release = build_release(frame,phi,year)
        path = output / f"research-terminal-{year}.json"
        _write_json(path,release)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-zip",required=True,type=Path)
    parser.add_argument("--seasons",required=True,type=int,nargs="+")
    parser.add_argument("--output",required=True,type=Path)
    args = parser.parse_args()
    run(args.source_zip,args.seasons,args.output)
