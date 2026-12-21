"""Research-only DynastyProcess package prices available when an offer was made.

Pick ranges are bounds on vendor marks across hypothetical slots. They are not
probability intervals. No realized slot or selection is accepted as input.
"""
from __future__ import annotations

import csv
import math
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from io import StringIO

from fsffl.state.models import LeagueRules, RosterSlot
from fsffl.value.sources import normalize_dynastyprocess_values


@dataclass(frozen=True)
class Price:
    low: float
    high: float
    basis: str


class HistoricalMarketTerms:
    def __init__(self, values_csv: str, player_ids: dict[str, str], *,
                 rules: LeagueRules, published_at: datetime, version: str):
        if published_at.utcoffset() is None or not version.strip():
            raise ValueError("dated, versioned source required")
        self.published_at = published_at
        self.version = version
        self.rules = rules
        slots = {r.slot: r.count for r in rules.lineup}
        qb = slots.get(RosterSlot.QB, 0)
        sf = slots.get(RosterSlot.SUPERFLEX, 0)
        self.context = {(1, 0): "dynasty:1qb", (2, 0): "dynasty:2qb",
                        (1, 1): "dynasty:2qb"}.get((qb, sf))
        self.players = {}
        self.slots = defaultdict(dict)
        self.generic = {}
        if self.context is None:
            return
        imported = normalize_dynastyprocess_values(values_csv, asset_id_by_fp_id=player_ids,
                                                  source_version=version)
        for obs in imported.observations:
            if obs.format_context_id == self.context and obs.observed_at <= published_at:
                self._insert(self.players, obs.asset_id, obs.value)
        column = "value_" + self.context.split(":")[1]
        for row in csv.DictReader(StringIO(values_csv)):
            if row.get("pos") != "PICK" or not row.get(column):
                continue
            if datetime.fromisoformat(row["scrape_date"]).date() > published_at.date():
                continue
            name = row["player"]
            exact = re.fullmatch(r"(\d{4}) Pick (\d+)\.(\d+)", name)
            generic = re.fullmatch(r"(\d{4}) (\d+)(?:st|nd|rd|th)", name)
            if exact:
                year, rnd, slot = map(int, exact.groups())
                self._insert(self.slots[year, rnd], slot, float(row[column]))
            elif generic:
                self._insert(self.generic, tuple(map(int, generic.groups())), float(row[column]))

    @staticmethod
    def _insert(target, key, value):
        if not math.isfinite(value) or value < 0 or (key in target and target[key] != value):
            raise ValueError("invalid or conflicting quote")
        target[key] = value

    def price(self, asset_id: str, *, cutoff: datetime) -> Price | None:
        if cutoff.utcoffset() is None or self.published_at >= cutoff:
            raise ValueError("market source must predate the decision")
        if asset_id in self.players:
            value = self.players[asset_id]
            return Price(value, value, "player")
        match = re.fullmatch(r"sleeper:pick:(\d{4}):(\d+):(\d+)", asset_id)
        if not match:
            return None
        year, rnd, original = map(int, match.groups())
        if rnd < 1 or rnd > self.rules.rookie_draft_rounds or original < 1:
            return None
        marks = self.slots.get((year, rnd), {})
        if marks:
            if set(marks) != set(range(1, self.rules.team_count + 1)):
                return None
            return Price(min(marks.values()), max(marks.values()), "all source slots")
        # Bind a generic quote to the draft width evidenced by this release.
        boards = [set(board) for (_, r), board in self.slots.items() if r == rnd]
        required = set(range(1, self.rules.team_count + 1))
        if boards and all(board == required for board in boards) and (year, rnd) in self.generic:
            value = self.generic[year, rnd]
            return Price(value, value, "generic round")
        return None

    def side(self, received, sent, *, cutoff):
        legs = []
        missing = []
        for assets in (received, sent):
            quotes = {}
            for asset in assets:
                if asset in quotes:
                    raise ValueError("duplicate side asset")
                quotes[asset] = self.price(asset, cutoff=cutoff)
                if quotes[asset] is None:
                    missing.append(asset)
            legs.append(quotes)
        incoming, outgoing = legs
        bounds = None
        if not missing:
            bounds = (sum(p.low for p in incoming.values()) - sum(p.high for p in outgoing.values()),
                      sum(p.high for p in incoming.values()) - sum(p.low for p in outgoing.values()))
        return bounds, tuple(missing)
