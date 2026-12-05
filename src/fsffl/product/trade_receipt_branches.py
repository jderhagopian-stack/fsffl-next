"""Join consecutive custody observations without allocating package returns."""
from collections import defaultdict
from itertools import groupby


def receipt_branches(ordered, draft, holders, names, cutoff):
    events = defaultdict(list)
    for when, row in ordered:
        adds, drops = row.get("adds") or {}, row.get("drops") or {}
        trade = row.get("type") == "trade"
        parties = set(row.get("roster_ids") or [])
        receipt = str(row["transaction_id"])
        for pid in adds.keys() | drops.keys():
            old, new = drops.get(pid), adds.get(pid)
            eligible = trade and old != new and old in parties and new in parties
            events[f"sleeper:player:{pid}"].append((when, old, new, receipt if eligible else None))
        for pick in row.get("draft_picks") or ():
            asset = f"sleeper:pick:{pick['season']}:{pick['round']}:{pick['roster_id']}"
            old, new = pick["previous_owner_id"], pick["owner_id"]
            events[asset].append((when, old, new, receipt if trade and old != new and {old,new} <= parties else None))
    labels = {}
    if draft[0] and draft[1] and draft[1] <= cutoff:
        for right, (player, slot) in draft[2].items():
            holder = holders.get(player)
            if holder is None:
                continue
            node = "draft:" + right
            # Rights disappear at the start of the draft. Only assert player
            # custody after its verified completion.
            events[right].append((draft[0], holder, None, node))
            amid = any(draft[0] <= row[0] <= draft[1] for row in events[player])
            if not amid:
                events[player].append((draft[1], None, holder, node))
            labels[node] = dict(player=player, name=names.get(player.split(":")[-1], player), slot=slot)
    branches = []
    for asset, rows in events.items():
        prior = None
        for _, group in groupby(sorted(rows, key=lambda r:r[0]), key=lambda r:r[0]):
            same_time = list(group)
            if len(same_time) != 1:
                prior = None
                continue
            _, old, new, receipt = same_time[0]
            if prior and receipt and old is not None and old == prior[0]:
                branches.append(dict(source=prior[1], target=receipt, roster=old, receivedBy=new, asset=asset))
            prior = (new, receipt) if receipt and new is not None else None
    return dict(branches=branches, drafts=labels)
