"""Resolve exercised pick rights to the official selection for the report-date view."""
from threading import Lock
from time import monotonic

from fsffl.providers.sleeper_historical_pick_inventory import _ms, sleeper_linear_draft_allotment
from fsffl.providers.sleeper_live import SleeperLiveSource
from fsffl.providers.sleeper_rookie_window import ordinary_draft

_lock = Lock()
_cache = {}


def exercised_picks(raw, owners):
    league, drafts, selections = raw
    draft = ordinary_draft(league, drafts)
    if not draft or draft.get("status") != "complete":
        return None, None, {}
    start, end = _ms(draft.get("start_time")), _ms(draft.get("last_picked"))
    if not start or not end or start > end:
        return None, None, {}
    draft_id = str(draft["draft_id"])
    _, bindings = sleeper_linear_draft_allotment(
        {"drafts": [{"draft": draft}],
         "rosters": [{"roster_id": roster, "owner_id": owner} for roster, owner in owners.items()]},
        draft_id=draft_id, purpose="rookie", purpose_source_ref=f"sleeper:draft:{draft_id}",
        roster_identity_source_ref=f"sleeper:league:{league['league_id']}",
    )
    declared_slots = draft.get("slot_to_roster_id") or {}
    if any(int(r) not in owners or bindings.get((draft_id, 1, int(slot))) !=
           f"{league['season']}:1:{r}" for slot, r in declared_slots.items()):
        return None, None, {}
    if not isinstance(selections, list) or len(selections) != len(bindings):
        return None, None, {}
    board = {}
    players = set()
    for selection in selections:
        slot, rnd = selection["draft_slot"], selection["round"]
        right = bindings.get((str(selection["draft_id"]), rnd, slot))
        player = str(selection.get("player_id") or "")
        if (not right or not player.isdecimal() or player in players or right in board
                or selection.get("is_keeper")
                or selection.get("pick_no") != (rnd - 1) * len(owners) + slot
                or int(selection["roster_id"]) not in owners):
            return None, None, {}
        players.add(player)
        board[right] = (f"sleeper:player:{player}", f"{rnd}.{slot:02}")
    return start, end, {f"sleeper:pick:{right}": selection for right, selection in board.items()}


def report_exercised_picks(league, season, owners, cutoff):
    with _lock:
        expires, raw = _cache.get((league, season), (0, None))
        if monotonic() >= expires:
            try:
                raw = SleeperLiveSource(timeout_seconds=4).fetch_rookie_draft_report(league, season)
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                raw = None
            if len(_cache) >= 8:
                _cache.pop(next(iter(_cache)))
            _cache[league, season] = (monotonic() + (3600 if raw else 60), raw)
    if not raw:
        return None
    try:
        start, end, board = exercised_picks(raw, owners)
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    return (start, board) if board and end <= cutoff else None
