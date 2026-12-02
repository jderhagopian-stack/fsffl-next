from copy import deepcopy
from datetime import UTC, datetime

import pytest

from fsffl.product.championship_edition import build_championship
from fsffl.product.championship_routes import ChampionshipArchive, _linked_league, _narratives


def _box(roster, points):
    return dict(roster_id=roster, points=points, matchup_id=1, starters=[str(roster)],
                starters_points=[points])


@pytest.fixture
def finished():
    return {
        "league": {"league_id": "10", "season": "2025", "status": "complete",
                   "settings": {"playoff_week_start": 3, "playoff_teams": 2, "last_scored_leg": 3}},
        "rosters": [{"roster_id": n, "owner_id": str(n)} for n in (1, 2)],
        "users": [{"user_id": str(n), "metadata": {"team_name": name}}
                  for n, name in ((1, "Foxes"), (2, "Hawks"))],
        "weeks": {"1": [_box(1, 90), _box(2, 101)], "2": [_box(1, 110), _box(2, 99)],
                  "3": [_box(1, 135), _box(2, 111)]},
        "bracket": [{"m": 20, "p": 1, "r": 1, "t1": 1, "t2": 2, "w": 1, "l": 2}],
        "transactions": [{"transaction_id": "16", "status": "complete", "type": "trade",
                          "adds": {"1": 1, "2": 2}, "drops": {"1": 2, "2": 1}, "status_updated": 1756338474472}],
    }


def _build(finished, *, final_cutoff=datetime(2025, 12, 26, tzinfo=UTC)):
    return build_championship([finished], {"1": "Test Starter", "2": "Other Starter"}, _narratives(),
                              final_cutoff=final_cutoff)


def test_magazine_uses_verified_winner_and_exact_receipt(finished):
    result = _build(finished)
    assert (result["champion"], result["runnerUp"], result["record"]) == ("Foxes", "Hawks", "1–1")
    assert result["winningPoints"] == 135
    assert result["streak"] == 2
    assert result["allPlay"] == 1
    assert result["champion"] in result["stories"]["final"]["body"]
    assert result["featured"]["incoming"] == ["Test Starter"]
    assert result["featured"]["outgoing"] == ["Other Starter"]
    assert result == _build(finished)


@pytest.mark.parametrize("problem", ["missing", "wrong_winner", "unfinalized", "partial_week", "multi_week"])
def test_magazine_requires_factual_completed_results(finished, problem):
    if problem == "missing":
        finished["bracket"] = []
    elif problem == "wrong_winner":
        finished["bracket"][0].update(w=2, l=1)
    elif problem == "unfinalized":
        finished["league"]["status"] = "in_season"
    elif problem == "partial_week":
        finished["weeks"]["1"].pop()
    else:
        finished["league"]["settings"]["playoff_round_type"] = 1
    with pytest.raises(ValueError):
        _build(finished)


def test_missing_cutoff_withholds_claims_and_later_moves_do_not_replace_earlier_receipt(finished):
    post_final = deepcopy(finished["transactions"][0])
    post_final.update(transaction_id="17", status_updated=1769999999999)
    baseline = _build(finished)
    finished["transactions"].append(post_final)
    assert _build(finished)["featured"] == baseline["featured"]
    preview = _build(finished, final_cutoff=None)
    assert preview["winningPoints"] == 135
    assert not preview["hasAcquisitionHistory"]
    assert preview["featured"] is None


class MemoryStore:
    def __init__(self):
        self.rows = {}

    def get_reusable_artifact(self, key):
        return self.rows.get(key)

    def put_immutable_artifact(self, record):
        return self.rows.setdefault(record.key, record)


def test_archive_is_account_scoped_first_publication_and_links_exact_season(finished):
    repository = MemoryStore()
    archive = ChampionshipArchive(repository)
    edition = _build(finished)
    assert archive.freeze("bob", edition) == (edition, True)
    archive.link("bob", "20", 2025, "10")
    assert ChampionshipArchive(repository).read_link("bob", "20", 2025) == edition
    assert archive.read_link("bob", "30", 2025) is None
    assert archive.read_link("alice", "20", 2025) is None
    assert archive.read_link("bob", "20", 2024) is None

    corrected = deepcopy(edition)
    corrected["winningPoints"] += 1
    assert archive.freeze("bob", corrected) == (edition, True)
    assert archive.freeze("alice", corrected) == (corrected, True)


def test_linked_archive_requires_real_ancestor_and_matching_provider_identity(finished):
    rows = {
        "20": {"league_id": "20", "season": "2026", "previous_league_id": "10"},
        "10": finished["league"],
    }
    class LinkedSource:
        def fetch_championship_evidence(self, league):
            return rows[league]

    assert _linked_league(LinkedSource(), "20", 2025) == finished["league"]
    with pytest.raises(ValueError, match="connected league"):
        _linked_league(LinkedSource(), "20", 2024)
    rows["10"] = {**rows["10"], "league_id": "99"}
    with pytest.raises(ValueError, match="could not be verified"):
        _linked_league(LinkedSource(), "20", 2025)
