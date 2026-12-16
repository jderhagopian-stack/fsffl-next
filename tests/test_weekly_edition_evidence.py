from types import SimpleNamespace

from fsffl.product.weekly_edition_evidence import (
    add_weekly_rank_movement, final_week_evidence, final_week_routes,
)


class MemoryArchive:
    def __init__(self):
        self.records = {}
        self.writes = 0

    def get_reusable_artifact(self, key):
        return self.records.get(key)

    def put_immutable_artifact(self, record):
        self.writes += 1
        return self.records.setdefault(record.key, record)


def test_rank_archive_join_is_versioned_private_and_immutable():
    archive = MemoryArchive()
    def sample(week, order):
        return {"preview_week": week, "matchups": [{"a": "a", "b": "b"}],
                "ranking_scoring_basis": ["scores-v1"],
                "teams": [{"id": id_, "rank": i} for i, id_ in enumerate(order, 1)]}
    state = SimpleNamespace(state_id="sample", rule_configuration=None, league=SimpleNamespace(
        league_id="league:a", season=2026,
        rules=SimpleNamespace(model_dump=lambda mode: {"scoring": "half"})))
    first = sample(7, "ab")
    add_weekly_rank_movement(first, state, archive, "u")
    add_weekly_rank_movement(sample(7, "ba"), state, archive, "u")
    assert archive.writes == 1
    current = sample(8, "ba")
    add_weekly_rank_movement(current, state, archive, "u")
    assert current["rank_comparison_week"] == 7
    assert [r["rank_delta"] for r in current["teams"]] == [1, -1]
    assert archive.writes == 2
    other = sample(8, "ba")
    add_weekly_rank_movement(other, state, archive, "another user")
    assert "rank_comparison_week" not in other
    new_model = sample(8, "ba")
    new_model["ranking_scoring_basis"] = ["scores-v2"]
    add_weekly_rank_movement(new_model, state, archive, "u")
    assert "rank_comparison_week" not in new_model
    incomplete = sample(9, "ba")
    incomplete["teams"][0]["rank"] = None
    add_weekly_rank_movement(incomplete, state, archive, "u")
    assert archive.writes == 4


def test_rank_explanation_requires_real_crossing_and_explains_a_hold():
    from fsffl.product.weekly_edition_evidence import _rank_explanation

    def components(projection):
        return dict(projection=projection, recent_form=10, season_form=10, record=5)

    a, b, c = (
        {"id": ident, "rank": rank, "power_components": components(score)}
        for ident, rank, score in (("a", 1, 30), ("b", 2, 25), ("c", 3, 22))
    )
    fields = {"a": components(24), "b": components(28), "c": components(21)}
    old = {"a": 2, "b": 1, "c": 3}
    assert _rank_explanation(a, [a, b, c], old, fields) == {
        "rival": "b", "before": -4, "after": 5, "component": "projection", "swing": 9,
    }
    assert _rank_explanation(b, [a, b, c], old, fields)["after"] == -5
    assert _rank_explanation(c, [a, b, c], old, fields) == {"rival": "b", "before": -7, "after": -3}
    assert _rank_explanation(a, [a, b, c], old, {}) is None
    assert _rank_explanation(a, [a, b, c], old, dict(fields, a=components(28))) is None
    assert _rank_explanation(a, [a, b, c], old, dict(fields, a=components(31))) is None


def team(id_, wins, points, odds):
    return {"id": id_, "record": [wins, 1, 0], "history": [{"points": points}],
            "playoff_odds": odds, "points_per_game": 125}


def test_final_week_witness_uses_strict_points_margin_and_fails_closed():
    teams = [team("a", 8, 1500, 1), team("b", 7, 1445.92, .69),
             team("c", 7, 1266.98, .15), team("d", 10, 1500, 1)]
    games = [{"a": "a", "b": "b"}, {"a": "c", "b": "d"}]
    rules = SimpleNamespace(qualification_unavailability_reason=lambda: None, bracket_authority="settings_derived_standard")
    assert final_week_evidence(teams,games,1,3,None) is None
    assert final_week_evidence(teams,games[:-1],1,3,rules) is None
    x = final_week_evidence(teams,games,1,3,rules)
    assert x["team"] == "a" and x["ahead_count"] == 3 and x["conditional_rules"]
    assert {g["winner"]: g["winner_points"] for g in x["games"]} == {"b": 155, "c": 334}
    assert final_week_routes(teams,games,2,rules) == {}
    assert final_week_routes(teams,games,3,rules)["b"] == [{"winner": "d", "loser": "c"}]
