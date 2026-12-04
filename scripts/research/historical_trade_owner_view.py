"""Render a private, read-only owner exhibit from an already computed panel."""
from collections import defaultdict
from html import escape


def owner_exhibit(study):
    if study["version"] != "historical-realized-panel-v1":
        raise ValueError("unsupported outcome publication")
    records = defaultdict(list)
    for row in study["franchises"]:
        records[row["franchise"]].append(row)
    output = []
    for name, rows in sorted(records.items()):
        items = []
        for r in sorted(rows, key=lambda row: row["season"]):
            season = str(r["season"]) if r["complete_season"] else f'{r["season"]} · W{r["weeks"]}'
            items.append(f'<tr><th>{escape(season)}</th><td>{int(r["trades"])}</td>'
                         f'<td>{r["ppg"]:.1f}</td><td>{r["all_play"]:.0%}</td>'
                         f'<td>{r["win_pct"]:.0%}</td></tr>')
        output.append(f'<details><summary>{escape(name)}</summary>'
                      '<table><thead><tr><th>Season</th><th>Trades</th><th>PPG</th>'
                      '<th>All-play</th><th>Win %</th></tr></thead><tbody>'
                      + ''.join(items) + '</tbody></table></details>')
    return '<section><h2>Franchise history</h2><p>Choose a franchise to see how often it traded, scored and won. All-play measures its weekly record against every opponent.</p>' + ''.join(output) + '</section>'
