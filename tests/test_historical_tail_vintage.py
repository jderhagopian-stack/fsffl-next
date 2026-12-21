import pandas as pd
from scripts import run_foundation4_career_tail_research as tail


def test_vintage_labels_ignore_future_phi_and_censor_on_historical_last_observation():
    rows = pd.DataFrame([dict(player_id="p",position="RB",season=y,age_years=22,experience_years=2,
                              fantasy_points=50.) for y in [2010,2017,2020]])
    phi = {(2017,"p"):42., (2022,"p"):990.}
    at_2021 = tail._build_rows(rows,phi,right_censor_boundary=2020)
    assert at_2021.iloc[0].tail_target == 42 and bool(at_2021.iloc[0].right_censored)
    phi[2022,"p"] = 0.
    assert at_2021.equals(tail._build_rows(rows,phi,right_censor_boundary=2020))


def test_same_year_reuses_shapley_and_changed_points_use_new_result(tmp_path,monkeypatch):
    from scripts.research.historical_tail_vintage import _year_phi
    group = pd.DataFrame([dict(player_id="p",season=2010,position="WR",fantasy_points=10.)])
    calls = []
    def score(frame,rules):
        calls.append(len(frame))
        return {(2010,"p"):float(frame.fantasy_points.iloc[0])}
    monkeypatch.setattr(tail,"_annual_shapley",score)
    assert _year_phi(group,tail._rules(),tmp_path) == _year_phi(group,tail._rules(),tmp_path)
    group["fantasy_points"]=11.
    assert _year_phi(group,tail._rules(),tmp_path)[2010,"p"] == 11.
    assert calls == [1,1]
