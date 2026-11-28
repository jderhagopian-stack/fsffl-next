"""Resolve Sleeper's league-specific team names against saved franchise bindings."""
from collections import Counter
from threading import Lock
from time import monotonic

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
