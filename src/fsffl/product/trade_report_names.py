"""Resolve Sleeper's league-specific team names against saved franchise bindings."""
from collections import Counter
from functools import lru_cache
from threading import Lock
from time import monotonic

from fsffl.persistence.contracts import ArtifactKey, canonical_fingerprint
from fsffl.providers.sleeper_live import SleeperLiveSource

_lock = Lock()
_cache = {}


def franchise_labels(users, owners, rosters):
    by_owner = {}
    for user in users:
        if not isinstance(user, dict) or not isinstance(user.get("metadata"), dict):
            continue
        name = user["metadata"].get("team_name")
        if isinstance(name, str) and name.strip() and user.get("user_id") is not None:
            by_owner[str(user["user_id"])] = name.strip()
    labels = {roster: by_owner.get(str(owners.get(roster)), f"Team {roster}") for roster in rosters}
    repeated = Counter(labels.values())
    return {r: f"{name} (roster {r})" if repeated[name] > 1 else name for r, name in labels.items()}


def report_franchise_names(league, owners, rosters):
    with _lock:
        expires, users = _cache.get(league, (0, ()))
        if monotonic() >= expires:
            try:
                rows = SleeperLiveSource(timeout_seconds=4).fetch_league_users(league)
                if not isinstance(rows, list) or not rows:
                    raise ValueError("Missing Sleeper league users")
                users = tuple(rows)
                ttl = 600
            except (OSError, ValueError):
                ttl = 60
            if len(_cache) >= 16 and league not in _cache:
                _cache.pop(next(iter(_cache)))
            _cache[league] = (monotonic() + ttl, users)
    return franchise_labels(users, owners, rosters)


# Presentation labels can change independently of a saved simulation or roster.
# Cache only the small roster-to-name directory across readers of one Sleeper league.
@lru_cache(maxsize=32)
def _current_roster_labels(league, period):
    source = SleeperLiveSource(timeout_seconds=3)
    users = source.fetch_league_users(league)
    rosters = source.fetch_championship_evidence(league, "rosters")
    owners = {int(row["roster_id"]): row.get("owner_id") for row in rosters}
    return franchise_labels(users, owners, owners)


def current_franchise_names(state):
    league = next((r.external_id for r in state.league.provider_refs if r.provider == "sleeper"), "")
    if not league.isdecimal():
        return {}
    labels = _current_roster_labels(league, int(monotonic() // 600))
    return {
        team.team_id: labels.get(int(ref.external_id), f"Team {ref.external_id}")
        for team in state.teams for ref in team.provider_refs
        if ref.provider == "sleeper" and ref.external_id.isdecimal()
    }


def opening_franchise_directory(persistence, user_id, league_id, season):
    """Read franchise labels from the authenticated account's immutable opening edition."""
    if persistence is None:
        return {}
    key = ArtifactKey("season_annual_preseason_opening", "account_league_season",
                      canonical_fingerprint(user_id, league_id, season), "completed", "v8")
    record = persistence.get_reusable_artifact(key)
    if record is None or record.payload.get("season") != season:
        return {}
    return {t["id"]: t["name"].strip() for t in record.payload.get("teams", ())
            if isinstance(t.get("id"), str) and t["id"].startswith(league_id + ":team:")
            and isinstance(t.get("name"), str) and t["name"].strip()}
