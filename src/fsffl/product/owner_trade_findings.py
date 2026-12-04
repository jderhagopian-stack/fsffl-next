"""Owner-level findings grounded in completed trade receipts and lineup evidence."""
from collections import defaultdict
from datetime import datetime


def owner_trade_findings(trades, dates, regular_end, cutoff, linked_year):
    by_owner = defaultdict(list)
    for trade in trades:
        for side in trade["sides"]:
            if side["owner"]:
                by_owner[side["owner"]].append((trade, side))

    output = {}
    for owner, rows in by_owner.items():
        findings = []
        if regular_end and len(dates) >= regular_end and dates.get(regular_end):
            end = dates[regular_end][1]
            deadline = []
            for trade, side in rows:
                if (side["players"] and side["priorWeeks"] >= max(1, regular_end // 2)
                        and datetime.fromisoformat(trade["completed"]).date() <= end):
                    deadline.append((trade, side))
            started = [(t, s) for t, s in deadline if any(p["playoffStarts"] for p in s["players"])]
            known = [(t, s) for t, s in deadline if s["playoffGames"] is not None and (
                s["playoffGames"] == 0 or any(p["playoffStarts"] for p in s["players"]) or all(p["playoffChecked"] == s["playoffGames"] for p in s["players"])
            )]
            if any(side["playoffGames"] for _, side in known):
                names = list(dict.fromkeys(p["name"] for _, s in started for p in s["players"] if p["playoffStarts"]))
                misses = [(t, s) for t, s in known if not any(p["playoffStarts"] for p in s["players"])]
                detail = f" {', '.join(names[:3])} made the playoff lineup." if names else ""
                if len(known) == 1 and started:
                    starters = ', '.join(names[:3])
                    summary = f"{starters} started in the playoffs after the only second-half trade with verified results."
                    detail = ""
                else:
                    summary = f"Incoming players started a playoff game in {len(started)} of {len(known)} checked second-half trades."
                if misses:
                    _, miss = misses[-1]
                    if miss["playoffGames"] == 0:
                        detail += " This franchise missed the championship bracket."
                    else:
                        detail += f" {miss['players'][0]['name']} was among the additions who never started in the bracket."
                unknown = len(deadline) - len(known)
                if unknown:
                    detail += f" {unknown} other late trade{'s have' if unknown != 1 else ' has'} incomplete lineup evidence."
                findings.append(dict(
                    title="What the second-half trades delivered",
                    text=summary + detail, tradeIds=[t["id"] for t, _ in known],
                ))
        first_round = [(t, p) for t, s in rows for p in s["firsts"]]
        moved = [(t, p) for t, p in first_round if p["reused"]]
        used = [(t, p) for t, p in first_round if p["selected"] and not p["reused"]]
        if moved or used:
            grouped = defaultdict(dict)
            for _, pick in moved:
                if pick.get("package"):
                    grouped[pick["package"]["id"]][pick["right"]] = pick["package"]
            package = list(max(grouped.values(), key=len, default={}).values())
            package_note = ""
            if len(package) > 1 and package[0]["players"]:
                names = ", ".join(package[0]["players"][:3])
                package_note = (f" {len(package)} went into the same later deal, "
                                f"which brought back a package including {names}.")
            scope = f" through the linked {linked_year} archive" if linked_year else " in the same-season archive"
            findings.append(dict(
                title="What happened to the firsts they acquired",
                text=f"This GM traded away {len(moved)} of the {len(first_round)} firsts they acquired, based on receipts{scope}."
                + (f" A draft selection is verified on {len(used)} other pick{'s' if len(used) != 1 else ''}." if used else "")
                + package_note
                + f" Review cutoff {cutoff:%b %d, %Y}.",
                tradeIds=list(dict.fromkeys(t["id"] for t, _ in first_round)),
            ))
        if findings:
            output[owner] = findings
    return output
