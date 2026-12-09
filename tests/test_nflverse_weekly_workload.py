import csv
import gzip
import hashlib
from io import StringIO

import pytest

from fsffl.forecast.nflverse_weekly_workload import COLUMNS, parse_qualified_weekly_workload


def _row(player_id, game_id, team, opp, *, position="QB", week=1, **fields):
    row = dict.fromkeys(COLUMNS, "0")
    row.update(season=2026, week=week, season_type="REG", game_id=game_id,
               team=team, opponent_team=opp, position=position, player_id=player_id,
               **fields)
    return row


def _parse(rows, *, games=frozenset({"2026_01_NE_BUF"}), week=1, digest=None):
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=sorted(COLUMNS))
    writer.writeheader()
    writer.writerows(rows)
    data = gzip.compress(out.getvalue().encode("utf-8"))
    return parse_qualified_weekly_workload(
        data, season=2026, completed_week=week,
        expected_sha256=digest or hashlib.sha256(data).hexdigest(),
        final_games_receipt_sha256="a" * 64, expected_final_game_ids=games,
    )


def _good_rows():
    return [
        _row("00-0000001", "2026_01_NE_BUF", "NE", "BUF",
             attempts=26, passing_yards=300, passing_tds=2, rushing_yards=-3,
             passing_interceptions=1, sack_fumbles_lost=1),
        _row("00-0000002", "2026_01_NE_BUF", "BUF", "NE", position="RB",
             carries=15, targets=4, receptions=4, rushing_yards=80,
             receiving_yards=23, rushing_tds=1, receiving_fumbles_lost=1),
    ]


def test_exact_counts_rebuilt_from_raw_stats_without_vendor_score():
    rows = _good_rows()
    # In-progress next week is out of scope even if it already has a box score.
    rows.append(_row("00-0000001", "2026_02_NE_TEN", "NE", "TEN", week=2, attempts=80))
    result = _parse(rows)
    assert result.completed_week == 1
    assert result.game_count == 1
    assert result.player_week_rows == 2
    assert [(x.gsis_id, x.position, x.core_hundredths, x.opportunities, x.recorded_weeks)
            for x in result.players] == [
        ("00-0000001", "QB", 1770, 26, 1),
        ("00-0000002", "RB", 1730, 19, 1),
    ]


@pytest.mark.parametrize("case", ["missing-side", "duplicate", "blank", "outside-receipt",
                                  "digest", "incomplete-receipt", "receptions"])
def test_bad_receipts_or_player_counts_fail_closed(case):
    rows = _good_rows()
    kwargs = {}
    if case == "missing-side":
        rows.pop()
    elif case == "duplicate":
        rows.append(rows[0].copy())
    elif case == "blank":
        rows[0]["sack_fumbles_lost"] = ""
    elif case == "outside-receipt":
        rows[0]["game_id"] = "2026_01_NE_TEN"
    elif case == "digest":
        kwargs["digest"] = "0" * 64
    elif case == "incomplete-receipt":
        kwargs["week"] = 2
    elif case == "receptions":
        rows[1]["receptions"] = 5
    with pytest.raises(ValueError):
        _parse(rows, **kwargs)
