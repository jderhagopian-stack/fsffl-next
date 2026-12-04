from types import SimpleNamespace

from fsffl.product import trade_report_names as names


def test_current_names_use_exact_roster_binding_and_share_league_read(monkeypatch):
    def ref(external):
        return SimpleNamespace(provider="sleeper", external_id=str(external))

    calls = []

    class Source:
        def __init__(self, **kwargs):
            pass

        def fetch_league_users(self, league):
            calls.append(league)
            return [{"user_id": "b", "display_name": "manager", "metadata": {"team_name": " Road Dogs "}}]

        def fetch_championship_evidence(self, league, section):
            return [{"roster_id": 1, "owner_id": "a"}, {"roster_id": 2, "owner_id": "b"}]

    monkeypatch.setattr(names, "SleeperLiveSource", Source)
    names._current_roster_labels.cache_clear()
    state = SimpleNamespace(
        league=SimpleNamespace(provider_refs=[ref(123)]),
        teams=[SimpleNamespace(team_id=f"club:{i}", provider_refs=[ref(i)]) for i in (2, 1)],
    )
    try:
        for _ in range(2):
            assert names.current_franchise_names(state) == {"club:2": "Road Dogs", "club:1": "Team 1"}
        assert calls == ["123"]
    finally:
        names._current_roster_labels.cache_clear()
