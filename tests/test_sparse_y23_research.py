"""Synthetic receipts, time boundaries and distribution arithmetic only."""
import numpy as np
import pytest

from fsffl.forecast.nflverse_weekly_workload import COUNTS, YARDS
from scripts import backtest_sparse_y23 as study
from scripts import y23_research_panel as panel


def week(when, **changes):
    row = dict.fromkeys((*COUNTS, *YARDS), "0")
    row.update(player_id="00-1234567", position="WR", week=str(when), season_type="REG",
               targets="3", receptions="2", receiving_yards="21")
    return {**row, **changes}


def test_historical_issue_never_sees_later_weeks_or_provider_fantasy_points():
    assert panel.aggregate([week(16), week(1, season_type="POST")], 15) == {}
    assert panel.aggregate([week(15, fantasy_points="99"), week(16)], 15) == {
        "00-1234567": panel.Line(1, 310, 3)
    }
    with pytest.raises(ValueError, match="repeated"):
        panel.aggregate([week(1), week(1)], 15)
    with pytest.raises(ValueError):
        panel.aggregate([week(1, targets="")], 15)
    for fault in (dict(targets="1"), dict(games="0")):
        with pytest.raises(ValueError, match="counts"):
            panel.aggregate([week(1, **fault)], 15)


def test_nfl_eligibility_is_dated_unique_and_excludes_transactions():
    row = dict(season="2019", game_type="REG", week="15", position="RB",
               status="RES", gsis_id="00-1234567")
    assert panel.snapshot([row], 2019) == {row["gsis_id"]: row}
    assert not panel.snapshot([row, row], 2019)
    assert not panel.snapshot([{**row, "status": "CUT"}, {**row, "week": "16"}], 2019)


def test_no_record_is_different_from_recorded_zero_and_missing_annual_anchor():
    observed = panel.Line(1, 0, 0)
    blank = (None,) * 3
    assert panel.group_for(None, blank, 0, True) == "no_week_drafted_rookie"
    assert panel.group_for(None, blank, 0, False) == "no_week_other_rookie"
    assert panel.group_for(None, blank, 1, False) == "no_week_veteran"
    assert panel.group_for(None, (observed, None, None), 1, False) == "no_week_history"
    assert panel.group_for(observed, blank, 0, True) == "ordinary"
    assert panel.group_for(observed, blank, 1, True) == "first_recorded"
    assert panel.group_for(observed, (None, observed, None), 2, True) == "returning"
    assert panel.group_for(observed, (observed, None, None), 2, True) == "ordinary"


def test_feature_vector_rejects_future_draft_and_excludes_current_team():
    person = dict(birth_date="1997-02-01", draft_year="2019", draft_pick="35")
    roster = dict(position="WR", status="INA", years_exp="0")
    args = (2019, None, (None, None, None))
    a = panel.issue_row(person, roster, *args)
    assert a["selection"] == 35
    assert panel.issue_row({**person, "draft_year": "2018"}, roster, *args)["selection"] is None
    b = panel.issue_row({**person, "latest_team": "OTHER"}, {**roster, "fantasy_slot": "bench"}, *args)
    assert a == b
    with pytest.raises(ValueError):
        panel.issue_row({**person, "draft_year": "2020"}, roster, *args)


@pytest.mark.parametrize("lead", [1, 2])
def test_training_players_only_have_completed_targets(lead):
    records = [{"year": y, "group": "returning", lead: y} for y in range(2014, 2025)]
    train, test = study.split(records, 2020, lead)
    assert max(row["year"] for row in train) == 2019 - lead
    assert [row["year"] for row in test] == [2020]
    with pytest.raises(ValueError, match="complete"):
        study.split(records, 2026 - lead, lead)
    del records[0][lead]
    with pytest.raises(ValueError, match="Incomplete"):
        study.split(records, 2020, lead)


def test_leaf_probabilities_are_empirical_and_each_tree_has_equal_weight():
    leaves = np.array([[0, 2], [1, 2], [1, 3]])
    w = study.leaf_weights(leaves, np.array([[1, 2]]))
    np.testing.assert_allclose(w, [[.25, .5, .25]])
    with pytest.raises(ValueError):
        study.leaf_weights(leaves, np.array([[1, 4]]))


def test_exploratory_draft_comparison_includes_cutoff_ties_and_excludes_other_positions():
    test = dict(position="WR", selection=100, group="no_week_drafted_rookie")
    train = [dict(position="WR", selection=pick) for pick in (*range(81, 100), 80, 120, 121, None)]
    train.append(dict(position="RB", selection=100))
    weights = study.draft_weights(train, [test])
    np.testing.assert_allclose(weights[0], [1 / 21] * 21 + [0] * 3)
    with pytest.raises(ValueError):
        study.draft_weights(train, [{**test, "selection": None}])
    with pytest.raises(ValueError):
        study.draft_weights(train, [{**test, "position": "QB"}])


def test_distribution_metrics_against_pairwise_definition_with_tied_zeros():
    outcomes = np.array([0., 20., -1., 0.])
    p = np.array([.2, .3, .1, .4])
    actual = 6.
    result = study.scores(outcomes, p[None, :], np.array([actual]))
    pairwise = sum(a*b*abs(x-y) for a, x in zip(p, outcomes) for b, y in zip(p, outcomes))
    assert result["crps"][0] == pytest.approx(p @ abs(outcomes - actual) - .5 * pairwise)
    assert result["positive"][0] == pytest.approx(.3)
    assert result["brier"][0] == pytest.approx(.49)
    assert result["bias"][0] == pytest.approx(-.1)
    with pytest.raises(ValueError):
        study.scores(outcomes, (p * 2)[None, :], np.array([actual]))


def test_model_predicts_only_from_past_and_preserves_zero_outcomes():
    def row(i):
        return {"year": 2018, "group": "returning", "position": "RB", "practice": False,
                "early_draft": False, "productive": False, "x": [i % 2] * 11, "last": 0, 1: i % 2 * 100}

    train = [row(i) for i in range(100)]
    query = {**row(1), "year": 2020}
    unlabeled = {k: v for k, v in query.items() if k != 1}
    outcomes, weights = study.predict(train, [unlabeled], 1)
    assert (weights @ outcomes)[0] == pytest.approx(100)
    with pytest.raises(ValueError, match="cutoff"):
        study.predict(train, [unlabeled], 2)
    with pytest.raises(ValueError, match="population"):
        study.predict(train, [{**unlabeled, "group": "ordinary"}], 1)
    a, b = study.evaluate(train, [query, {**query, 1: 0}], 1)
    for method in ("peers", "challenger"):
        assert a[method]["bias"] + 100 == pytest.approx(b[method]["bias"])
        assert a[method]["positive"] == pytest.approx(b[method]["positive"])
    assert b["challenger"]["positive"] > b["peers"]["positive"]


def test_wrong_source_hash_fails_before_parsing(tmp_path):
    name = "stats_player_reg_2012.csv.gz"
    (tmp_path / name).write_bytes(b"unverified")
    with pytest.raises(ValueError, match="source mismatch"):
        list(panel.verified_rows(tmp_path, name))
