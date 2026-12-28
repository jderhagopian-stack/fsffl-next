"""Retrospective Y2/Y3 research data. No acquisition or product runtime path.

nflverse / nflfastR player counts and nflverse weekly rosters via NFL Shield
(CC BY 4.0). FSFFL rebuilds core points and groups. Use only the pinned files
named in y23_research_sources.json, kept outside the checkout.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
import gzip
import hashlib
import json
from pathlib import Path

from fsffl.forecast.nflverse_weekly_workload import (
    COUNTS, GSIS, POSITIONS, YARDS, _core_hundredths, _signed_integer,
)

RELEASES = json.loads(Path(__file__).with_name("y23_research_sources.json").read_text())
ROSTER_STATUSES = frozenset(("ACT", "RES", "INA", "DEV", "PUP", "SUS", "RSN", "NFI", "EXE"))
CUTOFF = 15
FIRST_ORIGIN = 2012
LAST_TARGET = 2025


@dataclass(frozen=True)
class Line:
    games: int
    points: int  # hundredths of a core fantasy point
    volume: int


def verified_rows(folder, name):
    path = folder / name
    if hashlib.sha256(path.read_bytes()).hexdigest() != RELEASES[name]:
        raise ValueError(f"Retrospective source mismatch for {name}")
    with gzip.open(path, "rt", newline="", encoding="utf-8") as handle:
        yield from csv.DictReader(handle)


def line(row):
    values = {k: _signed_integer(row[k], 0) for k in COUNTS}
    values.update({k: _signed_integer(row[k], -99999) for k in YARDS})
    pos = row["position"]
    volume = (values["attempts"] if pos == "QB" else
              values["targets"] + (values["carries"] if pos == "RB" else 0))
    games = int(row.get("games", 1))
    if games < 1 or values["receptions"] > values["targets"]:
        raise ValueError("Inconsistent retrospective counts")
    return Line(games, _core_hundredths(values), volume)


def aggregate(rows, cutoff):
    """Return only observed regular-season rows. Never fill a blank player-week."""
    totals = {}
    seen = set()
    for row in rows:
        if row["season_type"] != "REG" or row["position"] not in POSITIONS:
            continue
        week = int(row.get("week", 1))
        if week > cutoff:
            continue
        key = row["player_id"]
        if not GSIS.fullmatch(key) or (key, week) in seen or week < 1:
            raise ValueError("Invalid or repeated player observation")
        seen.add((key, week))
        value = line(row)
        old = totals.get(key)
        if old:
            value = Line(old.games + value.games, old.points + value.points, old.volume + value.volume)
        totals[key] = value
    return totals


def snapshot(rows, year):
    """A dated NFL list prevents selecting players by later participation."""
    by_id = defaultdict(list)
    for r in rows:
        if (int(r["season"]) == year and int(r["week"]) == CUTOFF and r["game_type"] == "REG"
                and r["status"] in ROSTER_STATUSES and GSIS.fullmatch(r["gsis_id"])):
            by_id[r["gsis_id"]].append(r)
    return {key: group[0] for key, group in by_id.items()
            if len(group) == 1 and group[0]["position"] in POSITIONS}


def group_for(current, history, experience, drafted):
    if current is None:
        if any(history):
            return "no_week_history"
        if experience == 0:
            return "no_week_drafted_rookie" if drafted else "no_week_other_rookie"
        return "no_week_veteran"
    if history[0] is None and experience > 0:
        return "returning" if any(history) else "first_recorded"
    return "ordinary"


def issue_row(person, roster, year, current, history):
    """Features are facts as of the issue. Never read future player status."""
    experience = int(roster["years_exp"])
    birth = date.fromisoformat(person["birth_date"])
    age = (date(year, 9, 1) - birth).days / 365.2425
    year_drafted = int(person["draft_year"] or 0)
    pick = int(person["draft_pick"] or 0)
    if (len(history) != 3 or experience < 0 or not 18 <= age <= 55 or year_drafted > year
            or bool(pick) != bool(year_drafted) or pick < 0):
        raise ValueError("Inconsistent player history at evaluation")
    pos, status = roster["position"], roster["status"]
    group = group_for(current, history, experience, bool(pick))
    x = [float(pos == p) for p in sorted(POSITIONS)]
    x += [age, experience, float(pick > 0), float(pick or 350), float(status == "DEV"),
          float(status in {"RES", "PUP", "NFI", "RSN"}), float(status == "ACT")]
    # Presence is a separate feature. No invented denominator for an absent period.
    for obs in (current, *history):
        if obs is None:
            x.extend([0, 0, 0, 0, 0, 0])
        else:
            x.extend([1, obs.games, obs.points / 100, obs.volume,
                      obs.points / (100 * obs.games), obs.volume / obs.games])
    return dict(year=year, position=pos, group=group, practice=status == "DEV", x=x,
                selection=pick if year_drafted == year else None,
                early_draft=group == "no_week_drafted_rookie" and 1 <= pick <= 100,
                productive=group == "no_week_history" and any(v and v.points >= 10000 for v in history),
                last=next((v.points / 100 for v in history if v), 0.0))


def historical_periods(folder):
    """Reconcile the weekly and season files before constructing any labels."""
    people = {}
    for r in verified_rows(folder, "players.csv.gz"):
        key = r["gsis_id"]
        if key in people:
            raise ValueError("Ambiguous GSIS in research metadata")
        people[key] = {k: r[k] for k in ("birth_date", "draft_year", "draft_pick")}
    annual, partial = {}, {}
    for year in range(FIRST_ORIGIN - 3, LAST_TARGET + 1):
        annual[year] = aggregate(verified_rows(folder, f"stats_player_reg_{year}.csv.gz"), 18)
        if year < FIRST_ORIGIN:
            continue
        weekly = f"stats_player_week_{year}.csv.gz"
        if aggregate(verified_rows(folder, weekly), 18) != annual[year]:
            raise ValueError(f"Weekly credits do not reproduce {year} totals")
        partial[year] = aggregate(verified_rows(folder, weekly), CUTOFF)
    return people, annual, partial


def issue_rows(people, annual, issue, year, roster):
    """Yield only as-of features. Keep the join key outside the predictor."""
    for key, r in roster.items():
        person = people.get(key)
        if not person or not person["birth_date"] or not r["years_exp"]:
            continue
        history = tuple(annual[year-lag].get(key) for lag in (1, 2, 3))
        yield key, issue_row(person, r, year, issue.get(key), history)


def build_panel(folder):
    """Replay completed historical files. Late corrections are possible."""
    people, annual, partial = historical_periods(folder)
    panel, omitted = [], 0
    for year in range(FIRST_ORIGIN, LAST_TARGET):
        roster = snapshot(verified_rows(folder, f"roster_weekly_{year}.csv.gz"), year)
        omitted += len(roster)
        for key, item in issue_rows(people, annual, partial[year], year, roster):
            omitted -= 1
            for lead in (1, 2):
                target = year + lead
                if target <= LAST_TARGET:
                    # Only labels in a complete observed season can be zero on exit.
                    obs = annual[target].get(key)
                    item[lead] = obs.points / 100 if obs else 0.0
            panel.append(item)
    return panel, omitted
