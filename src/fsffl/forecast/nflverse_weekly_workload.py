"""Strict, side-effect-free parse for qualified nflverse completed-week inputs.

This is not a source policy grant or a live acquisition entry point. Callers
must supply a verified release receipt and independently reconciled final games,
not produce those receipts from the player-stat file being parsed.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import csv
import gzip
import hashlib
from io import BytesIO, StringIO
import re


POSITIONS = frozenset(("QB", "RB", "WR", "TE"))
MAX_GZIP_BYTES = 4 * 1024 * 1024
MAX_CSV_BYTES = 20 * 1024 * 1024
COUNTS = (
    "attempts", "carries", "targets", "receptions", "passing_tds", "rushing_tds",
    "receiving_tds", "special_teams_tds", "passing_interceptions",
    "sack_fumbles_lost", "rushing_fumbles_lost", "receiving_fumbles_lost",
    "passing_2pt_conversions", "rushing_2pt_conversions", "receiving_2pt_conversions",
)
YARDS = ("passing_yards", "rushing_yards", "receiving_yards")
COLUMNS = frozenset((
    "season", "week", "season_type", "game_id", "position", "player_id",
    "team", "opponent_team", *COUNTS, *YARDS,
))
GSIS = re.compile(r"[0-9]{2}-[0-9]{7}")
GAME = re.compile(r"([0-9]{4})_([0-9]{2})_([A-Z]{2,3})_([A-Z]{2,3})")
HEX64 = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class Workload:
    gsis_id: str
    position: str
    core_hundredths: int
    opportunities: int
    recorded_weeks: int


@dataclass(frozen=True)
class WorkloadCapture:
    season: int
    completed_week: int
    asset_sha256: str
    final_games_receipt_sha256: str
    game_count: int
    player_week_rows: int
    players: tuple[Workload, ...]


def _signed_integer(value: str, minimum: int) -> int:
    if value is None or not re.fullmatch(r"-?[0-9]{1,5}", value):
        raise ValueError("invalid or missing weekly count/yardage")
    result = int(value)
    if result < minimum:
        raise ValueError("negative weekly counting stat")
    return result


def _core_hundredths(row: dict[str, int]) -> int:
    return (
        4 * row["passing_yards"] + 400 * row["passing_tds"]
        + 10 * (row["rushing_yards"] + row["receiving_yards"])
        + 600 * (row["rushing_tds"] + row["receiving_tds"] + row["special_teams_tds"])
        + 200 * (row["passing_2pt_conversions"] + row["rushing_2pt_conversions"]
                 + row["receiving_2pt_conversions"])
        + 50 * row["receptions"]
        - 100 * (row["passing_interceptions"] + row["sack_fumbles_lost"]
                 + row["rushing_fumbles_lost"] + row["receiving_fumbles_lost"])
    )


def parse_qualified_weekly_workload(
    body: bytes, *, season: int, completed_week: int, expected_sha256: str,
    final_games_receipt_sha256: str, expected_final_game_ids: frozenset[str],
) -> WorkloadCapture:
    """Match exact asset bytes and a complete independent set of final games."""
    if type(season) is not int or not 2000 <= season <= 2099:
        raise ValueError("invalid season")
    if type(completed_week) is not int or not 1 <= completed_week <= 18:
        raise ValueError("invalid completed week")
    if not HEX64.fullmatch(expected_sha256) or not HEX64.fullmatch(final_games_receipt_sha256):
        raise ValueError("missing asset or final-games receipt fingerprint")
    if not 0 < len(body) <= MAX_GZIP_BYTES:
        raise ValueError("weekly asset exceeds compressed size limit")
    if hashlib.sha256(body).hexdigest() != expected_sha256:
        raise ValueError("weekly asset digest mismatch")

    finals: dict[str, tuple[str, str]] = {}
    final_weeks = set()
    for game_id in expected_final_game_ids:
        match = GAME.fullmatch(game_id)
        if match is None:
            raise ValueError("invalid independently verified game identifier")
        year, week, away, home = match.groups()
        if int(year) != season or not 1 <= int(week) <= completed_week or away == home:
            raise ValueError("independent final outside the admitted coordinate")
        finals[game_id] = (away, home)
        final_weeks.add(int(week))
    if final_weeks != set(range(1, completed_week + 1)):
        raise ValueError("independent receipt lacks required weeks")

    try:
        with gzip.GzipFile(fileobj=BytesIO(body)) as stream:
            unpacked = stream.read(MAX_CSV_BYTES + 1)
    except (OSError, EOFError) as exc:
        raise ValueError("invalid compressed weekly asset") from exc
    if len(unpacked) > MAX_CSV_BYTES:
        raise ValueError("weekly asset exceeds decoded size limit")
    rows = csv.DictReader(StringIO(unpacked.decode("utf-8"), newline=""))
    fields = rows.fieldnames or []
    if len(fields) != len(set(fields)) or not COLUMNS.issubset(fields):
        raise ValueError("weekly asset lacks required unique fields")
    checked_games: dict[str, set[str]] = defaultdict(set)
    totals: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0, 0])
    seen = set()
    try:
        for row in rows:
            if None in row or any(row[name] is None for name in COLUMNS):
                raise ValueError("malformed weekly CSV row")
            if row["season"] != str(season):
                raise ValueError("unexpected season in weekly asset")
            if row["season_type"] != "REG":
                continue
            week = _signed_integer(row["week"], 1)
            if week > completed_week:
                continue
            position = row["position"]
            if position not in POSITIONS:
                continue
            game, team, opp, gsis = (row[k] for k in ("game_id", "team", "opponent_team", "player_id"))
            if (game not in finals or int(game[5:7]) != week or team == opp
                    or {team, opp} != set(finals[game])):
                raise ValueError("weekly game does not match an independent final")
            if not GSIS.fullmatch(gsis):
                raise ValueError("invalid player identity")
            row_key = (gsis, position, week)
            if row_key in seen:
                raise ValueError("duplicate player-position-week")
            seen.add(row_key)
            checked_games[game].add(team)
            values = {name: _signed_integer(row[name], 0) for name in COUNTS}
            values.update({name: _signed_integer(row[name], -99999) for name in YARDS})
            if values["receptions"] > values["targets"]:
                raise ValueError("weekly receptions exceed targets")
            total = totals[(gsis, position)]
            total[0] += _core_hundredths(values)
            total[1] += (
                values["attempts"] if position == "QB" else values["targets"]
                + (values["carries"] if position == "RB" else 0)
            )
            total[2] += 1
    except csv.Error as exc:
        raise ValueError("malformed weekly CSV") from exc
    if any(checked_games.get(game) != set(teams) for game, teams in finals.items()):
        raise ValueError("weekly player stats do not cover both sides of every final")
    return WorkloadCapture(
        season, completed_week, expected_sha256, final_games_receipt_sha256,
        len(finals), len(seen),
        tuple(Workload(gsis, position, *totals[(gsis, position)]) for gsis, position in sorted(totals)),
    )
