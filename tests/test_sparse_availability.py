"""Synthetic time guards for the offline study. No raw data in CI."""
import json
from types import SimpleNamespace

import numpy as np
import pytest

from scripts import check_sparse_availability as study
from scripts.y23_research_panel import Line


def roster(week, status, **changes):
    return dict(dict(season="2025", game_type="REG", week=str(week), position="QB",
                     gsis_id="00-1234567", status=status), **changes)


def test_history_uses_only_dated_unambiguous_weeks_without_filling_absences():
    rows = [
        roster(15, "INA"), roster(15, "TRD"), roster(9, "RES"), roster(10, "PUP"),
        roster(1, "ACT"), roster(1, "INA"), roster(16, "ACT"), roster(11, "ACT"),
        roster(14, "INA", season="2024"), roster(6, "RES", game_type="POST"),
        roster(12, "DEV"), roster(5, "ACT", gsis_id="00-7654321"),
    ]
    current, history = study.roster_history(rows, 2025)
    assert set(current) == set(history) == {"00-1234567"}
    assert study.status_features(history["00-1234567"]) == [5, 1, 1, 2, 1]
    assert study.roster_history(rows + [roster(15, "ACT")], 2025) == ({}, {})


def test_history_features_never_mutate_control_or_cross_status_vintages():
    row = dict(year=2020, x=[5], counts=[2, 0, 1, 1, 0])
    treated = study.add_history([row])
    assert treated[0]["x"] == [5, 2, 0, 1, 1, 0]
    assert row["x"] == [5]
    with pytest.raises(ValueError, match="comparable"):
        study.add_history([{**row, "year": 2018}])


@pytest.mark.parametrize("origin,lead", [(2025, 1), (2024, 2)])
def test_no_target_at_or_after_issuance_reaches_any_fit(monkeypatch, origin, lead):
    issues = {year: [("one", dict(year=year, group="returning", position="QB", x=[1], counts=[2]))]
              for year in range(study.FIRST_ORIGIN, origin + 1)}
    targets = {year: {"one": Line(1, year * 100, 0)} for year in range(study.FIRST_ORIGIN, origin)}
    calls = []

    def predict(train, test, horizon):
        assert horizon == lead and len(test) == 1 and lead not in test[0]
        assert all(r[lead] == r["year"] + lead < origin for r in train)
        calls.append((min(r["year"] for r in train), len(test[0]["x"])))
        return np.zeros(len(train)), np.ones((1, len(train))) / len(train)

    monkeypatch.setattr(study, "predict", predict)
    selected, methods = study.forecast(issues, targets, origin, lead)
    assert calls == [(2012, 1), (2019, 1), (2019, 2)]
    assert set(methods) == {"peers", "original", "recent", "history"}
    assert selected == issues[origin]
    with pytest.raises(ValueError, match="two settled"):
        study.training_rows(issues, targets, 2022, 2)


def receipt():
    return dict(season=2026, completed_week=15, stats_source_sha256=study.RELEASES[study.WEEKLY_FILE],
                weeks=[dict(week=w, games={f"2026_{w:02d}_NYG_PHI": dict(
                    provider_game_id=str(w), state="FINAL", official_phase="FINAL_OVERTIME")})
                       for w in range(1, 16)])


@pytest.mark.parametrize("fault", ["week", "future", "phase", "changed", "duplicate", "asset"])
def test_partial_target_rejects_incomplete_or_unsettled_schedule(tmp_path, fault):
    doc = receipt()
    games = doc["weeks"][-1]["games"]
    game = next(iter(games.values()))
    if fault == "week":
        doc["weeks"].pop()
    elif fault == "future":
        games["2026_16_NYG_PHI"] = games.pop("2026_15_NYG_PHI")
    elif fault == "phase":
        game["official_phase"] = "IN_PROGRESS"
    elif fault == "duplicate":
        game["provider_game_id"] = "1"
    elif fault == "asset":
        doc["stats_source_sha256"] = "0" * 64
    # Even a syntactically valid alternate schedule must fail.
    (tmp_path / "finals.json").write_text(json.dumps(doc))
    with pytest.raises(ValueError):
        study.observed_window(tmp_path)


def test_partial_target_requires_exact_independent_receipt_and_unique_players(tmp_path, monkeypatch):
    doc = receipt()
    keys = sorted(k for w in doc["weeks"] for k in w["games"])
    monkeypatch.setattr(study, "FINAL_KEYS", study.sha256("\n".join(keys).encode()).hexdigest())
    (tmp_path / "finals.json").write_text(json.dumps(doc))
    (tmp_path / study.WEEKLY_FILE).write_bytes(b"sample")
    row = SimpleNamespace(gsis_id="one", recorded_weeks=1, core_hundredths=1234, opportunities=8)
    players = [row]

    def parser(data, **kwargs):
        assert data == b"sample"
        assert kwargs["expected_final_game_ids"] == frozenset(keys)
        assert kwargs["completed_week"] == 15 and kwargs["season"] == 2026
        return SimpleNamespace(players=players)

    monkeypatch.setattr(study, "parse_qualified_weekly_workload", parser)
    assert study.observed_window(tmp_path) == {"one": Line(1, 1234, 8)}
    players.append(row)
    with pytest.raises(ValueError, match="Ambiguous"):
        study.observed_window(tmp_path)


def test_full_and_partial_horizons_are_never_mixed(monkeypatch):
    annual, partial, observed = {2024: "A", 2025: "B"}, {2024: "C"}, {"new": "D"}
    monkeypatch.setattr(study, "historical_periods", lambda _: ({}, annual, partial))
    monkeypatch.setattr(study, "cohorts", lambda *_: {})
    calls = []

    def fit(issues, targets, origin, lead):
        assert (targets is partial) == (origin + lead == 2026)
        calls.append((origin, lead))
        return origin + lead

    def load(_):
        assert (2024, 2) in calls and (2025, 1) in calls
        return observed

    def evaluate(year, labels):
        assert labels == (observed if year == 2026 else annual[year])
        return []

    monkeypatch.setattr(study, "forecast", fit)
    monkeypatch.setattr(study, "observed_window", load)
    monkeypatch.setattr(study, "evaluate", evaluate)
    assert set(study.run(None)) == {"full", "weeks_1_to_15_2026"}
    assert sorted(calls) == [(2023, 1), (2023, 2), (2024, 1), (2024, 2), (2025, 1)]
