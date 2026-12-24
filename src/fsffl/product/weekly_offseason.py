"""Semifinal edition copy from the verified draw, regular-season results and draft board."""


def _record(games):
    wins = sum(g["result"] == "W" for g in games)
    ties = sum(g["result"] == "T" for g in games)
    return f"{wins}–{len(games) - wins - ties}" + (f"–{ties}" if ties else "")


def _exit_story(loss, games, field, names):
    """Match the latest knockout to earlier opponents by franchise ID, never display name."""
    winner = names[loss.winner]
    margin = abs(loss.left_points - loss.right_points)
    scored = loss.left_points if loss.left == loss.loser else loss.right_points
    conceded = loss.right_points if loss.left == loss.loser else loss.left_points
    closer = [g for g in games if g["result"] == "L" and g["opposingPoints"] - g["points"] < margin - .005]
    if margin < 6 and len(closer) == 1:
        g = closer[0]
        return (f"Only one loss was closer. In Week {g['week']}, {g['opponent']} "
                f"edged {names[loss.loser]} by {g['opposingPoints'] - g['points']:.2f} points, "
                f"{g['opposingPoints']:.2f}–{g['points']:.2f}.")
    meetings = [g for g in games if g["opponent_id"] == loss.winner]
    beaten = {g["opponent_id"] for g in games if g["result"] == "W"}
    if meetings:
        g = meetings[-1]
        if field - beaten == {loss.winner} and g["result"] == "L" and scored > g["points"]:
            return (f"{names[loss.loser]} beat every other semifinalist in the regular season. "
                    f"Even a {scored - g['points']:.2f}-point improvement over Week {g['week']} wasn’t enough "
                    f"against {winner}, who scored {g['opposingPoints']:.2f} then and {conceded:.2f} in the rematch.")
        if g["result"] == "L" and scored > g["points"]:
            return (f"Scoring jumped from {g['points']:.2f} in Week {g['week']} to {scored:.2f} "
                    f"in the rematch. {winner} put up {g['opposingPoints']:.2f} and {conceded:.2f}.")
        return (f"In Week {g['week']}, the score against {winner} was "
                f"{g['points']:.2f}–{g['opposingPoints']:.2f}. In the playoffs it was {scored:.2f}–{conceded:.2f}.")
    return (f"{winner} scored {conceded:.2f} to end the run. "
            f"The {scored:.2f} on the other side left a {margin:.2f}-point gap.")


def _draft_update(team, loss, picks, by_origin, exits, first_owners, names, interest):
    """Only used for complete holdings. A pending pick never gets a projected number."""
    firsts = [row for number, row in picks if number == 1]
    seconds = sorted(row["slot"] for number, row in picks if number == 2 and row["slot"])
    if interest:
        if loss and len(firsts) == 2 and len(seconds) == 2 and seconds[1] == seconds[0] + 1:
            return (f"{interest} With back-to-back picks at 2.{seconds[0]:02d} and 2.{seconds[1]:02d}, "
                    "would you shop one for a starter and keep both firsts?")
        return interest
    origin = by_origin[team]
    holder = first_owners[team]
    moved = ""
    if holder != team and origin["slot"]:
        moved = f"Pick 1.{origin['slot']:02d} belongs to {names[holder]}. "
    if not picks:
        return moved + "Getting into this rookie draft would take a trade."
    if all(number == 3 for number, _ in picks):
        thirds = sorted(row["slot"] for _, row in picks if row["slot"])
        if len(thirds) == len(picks) == 2:
            return (moved + f"With only 3.{thirds[0]:02d} and 3.{thirds[1]:02d} left, "
                    "is it worth moving a veteran to get back into Round 2?")
        return moved + "The first chance to add a rookie comes in Round 3."
    for source in exits:
        row = by_origin[source]
        if source == team or not row["slot"]:
            continue
        for number, held in picks:
            if held is row:
                place = f"{number}.{row['slot']:02d}"
                if len(picks) == 1:
                    return f"The loss by {names[source]} locked in {place}, the only pick on the books."
                return (f"The Round {number} pick from {names[source]} is now {place}. "
                        f"That’s one of {len(picks)} selections, including {len(picks) - len(firsts)} after Round 1.")
    pending = [(r, p) for r, p in picks if not p["slot"]]
    if len(pending) == 1 and pending[0][1]["status"] == "projected" and firsts and all(p["slot"] for p in firsts):
        number, row = pending[0]
        return f"Only the Round {number} pick from {row['origin']} is still open."
    if not firsts and seconds:
        if len(seconds) == sum(n == 2 for n, _ in picks):
            return moved + f"The first pick in hand is 2.{seconds[0]:02d}."
        return moved + "The first pick in hand is in Round 2."
    return moved.strip()


def semifinal_story(team, *, names, opponents, field, exits, picks, by_origin, first_owners, interest):
    """Give every eliminated franchise a story, even without a complete draft inventory."""
    key = team["id"]
    loss = exits.get(key)
    games = [dict(g, opponent_id=opponents[key, g["week"]]) for g in team["history"]] if opponents else []
    vs_field = [g for g in games if g["opponent_id"] in field]
    others = [g for g in games if g["opponent_id"] not in field]
    notes = []
    row = {"team_id": key, "team": names[key], "newly_out": bool(loss)}
    if loss:
        notes.append(f"Lost to {names[loss.winner]} by {abs(loss.left_points - loss.right_points):.2f}")
        row["analysis"] = _exit_story(loss, games, field, names)
        if vs_field and others:
            row["records"] = [_record(games), _record(vs_field), _record(others)]
    elif games:
        notes.append(_record(games))
    if games:
        notes.append(f"{team['points_per_game']:.1f} regular-season PPG")
    update = interest
    if by_origin:
        update = _draft_update(key, loss, picks, by_origin, exits, first_owners, names, interest)
        if not loss and not interest and update and vs_field and all(g["result"] != "W" for g in vs_field):
            update = f"{names[key]} went {_record(vs_field)} against the final four. " + update
    if not update and vs_field:
        update = (f"{names[key]} went {_record(vs_field)} against the semifinalists"
                  + (f" and {_record(others)} against the rest of the league." if others else "."))
    if not update and games:
        high = max(games, key=lambda g: g["points"])
        update = f"The regular-season high was {high['points']:.2f} in Week {high['week']} against {high['opponent']}."
    row.update(note=" · ".join(notes), question=update or "Full season results and draft holdings are unavailable.")
    return row
