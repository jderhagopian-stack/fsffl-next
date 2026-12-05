from types import SimpleNamespace as NS

from fsffl.product.almanac_features import with_projected_points_age
from fsffl.product.career_presentation import career_value_horizons
from fsffl.product.trade_report_names import opening_franchise_directory
from fsffl.product.scenario_cache import competitive_snapshots


def test_retained_starter_age_uses_only_covered_starter_points():
    def player(age, points, starts=True):
        return dict(age_years=age, season_fantasy_points_projection=points, projected_starter=starts)

    view = {"players": [player(20, 100), player(30, 300), player(None, 0), player(None, None, False)]}
    assert with_projected_points_age(view)["projected_points_age"] == 27.5
    assert "projected_points_age" not in view
    for bad in [player(None, 100), player(25, None), player(25, -1)]:
        assert with_projected_points_age({"players": view["players"] + [bad]})["projected_points_age"] is None
    assert with_projected_points_age({"players": [player(30, 0)]})["projected_points_age"] is None


def test_career_uses_native_marginal_points_and_separate_terminal():
    evidence = NS(current_y1_y3=[NS(target_season=2026, raw_shapley_contribution=12)],
                  long_horizon_y4_y7=[NS(target_season=2029, reference_center=5,
                                         authority_low=4, authority_high=6, authority_kind="set_valued")])
    result = career_value_horizons(NS(uncertainty=evidence, terminal_raw_y8_plus_reference=9))
    assert result["annual"] == [{"year": 2026, "center": 12},
                                {"year": 2029, "center": 5, "authority_low": 4, "authority_high": 6,
                                 "authority_kind": "set_valued"}]
    assert result["terminal"] == 9


def test_archived_labels_respect_season_and_league_bindings():
    store = NS(get_reusable_artifact=lambda key: NS(payload={"season":2026,"teams":[
        {"id":"sleeper:3:team:1","name":"Road Dogs"}, {"id":"sleeper:4:team:1","name":"Other"}]}))
    assert opening_franchise_directory(store,"a","sleeper:3",2026) == {"sleeper:3:team:1":"Road Dogs"}
    assert opening_franchise_directory(store,"a","sleeper:3",2025) == {}

def test_completed_scenario_respects_unavailable_probabilities():
    outcome = NS(expected_wins=7.5, playoff_probability=.4, playoff_unavailability_reason=None,
                 championship_probability=0, championship_unavailability_reason="Unverified bracket")
    pair = competitive_snapshots(NS(competitive_outcome=outcome), NS(competitive_outcome=None))
    assert pair["baseline"] == {
        "expected_wins": 7.5, "playoff_probability": .4, "championship_probability": None
    }
    assert pair["scenario"] == {}
