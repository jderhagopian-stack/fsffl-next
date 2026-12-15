"""Shared order of regular-season tie groups, unchanged from Simulation."""
def _record_head_to_head_result(
    home_idx: int,
    away_idx: int,
    home_points: float,
    away_points: float,
    h2h_points: list[list[float]],
    h2h_games: list[list[int]],
) -> None:
    h2h_games[home_idx][away_idx] += 1
    h2h_games[away_idx][home_idx] += 1
    if home_points > away_points:
        h2h_points[home_idx][away_idx] += 1.0
    elif away_points > home_points:
        h2h_points[away_idx][home_idx] += 1.0
    else:
        h2h_points[home_idx][away_idx] += 0.5
        h2h_points[away_idx][home_idx] += 0.5


_DRAFT_H2H_TOPOLOGY_CACHE_MAX = 4096


def _draft_order_common_h2h_games(
    team_indexes,
    h2h_games,
    topology_cache=None,
) -> int:
    """Return common in-group H2H games when the governed tiebreak is resolvable."""

    if len(team_indexes) <= 1:
        return 0
    group_key = 0
    for index in team_indexes:
        group_key |= 1 << index
    if topology_cache is not None:
        cached = topology_cache.get(group_key)
        if cached is not None:
            return cached

    common_games = None
    for index in team_indexes:
        row = h2h_games[index]
        total = 0
        for other in team_indexes:
            if other != index:
                total += row[other]
        if total <= 0:
            result = 0
            break
        if common_games is None:
            common_games = total
        elif total != common_games:
            result = 0
            break
    else:
        result = int(common_games or 0)

    if (
        topology_cache is not None
        and len(topology_cache) < _DRAFT_H2H_TOPOLOGY_CACHE_MAX
    ):
        topology_cache[group_key] = result
    return result


def _regular_season_draft_order_groups(
    team_indexes,
    *,
    wins,
    points_for,
    games_by_team,
    h2h_points,
    h2h_games,
    h2h_topology_cache=None,
    uniform_games: bool = False,
) -> list[list[int]]:
    """Order earlier picks by record, resolvable H2H, then lower Points For.

    Exact ties remaining after the governed sequence are returned as one group so
    callers can spread probability evenly across the still-unresolved slots rather
    than inventing a hidden final tiebreak.
    """

    if uniform_games:
        ordered = sorted(
            team_indexes,
            key=lambda index: (wins[index], points_for[index]),
        )
        record_value = wins.__getitem__
    else:
        ordered = sorted(
            team_indexes,
            key=lambda index: (
                wins[index] / games_by_team[index],
                points_for[index],
            ),
        )

        def record_value(index):
            return wins[index] / games_by_team[index]

    output: list[list[int]] = []
    group_start = 0
    while group_start < len(ordered):
        first_record = record_value(ordered[group_start])
        group_end = group_start + 1
        while (
            group_end < len(ordered)
            and record_value(ordered[group_end]) == first_record
        ):
            group_end += 1
        record_group = ordered[group_start:group_end]

        if len(record_group) == 1:
            output.append(record_group)
            group_start = group_end
            continue

        if len(record_group) == 2:
            first, second = record_group
            first_games = h2h_games[first][second]
            second_games = h2h_games[second][first]
            h2h_resolvable = first_games > 0 and first_games == second_games
            first_h2h = h2h_points[first][second] if h2h_resolvable else 0.0
            second_h2h = h2h_points[second][first] if h2h_resolvable else 0.0
            first_key = (
                first_h2h if h2h_resolvable else 0.0,
                points_for[first],
            )
            second_key = (
                second_h2h if h2h_resolvable else 0.0,
                points_for[second],
            )
            if first_key < second_key:
                output.append([first])
                output.append([second])
            elif second_key < first_key:
                output.append([second])
                output.append([first])
            else:
                output.append(record_group)
            group_start = group_end
            continue

        common_h2h_games = _draft_order_common_h2h_games(
            record_group,
            h2h_games,
            h2h_topology_cache,
        )
        if common_h2h_games:
            # Every tied team has the same positive H2H denominator by the
            # governed resolvability rule. Point totals therefore have exactly
            # the same ordering/equality relation as the old H2H percentages.
            h2h_rows = []
            for index in record_group:
                row = h2h_points[index]
                total = 0.0
                for other in record_group:
                    if other != index:
                        total += row[other]
                h2h_rows.append((index, total))
            h2h_rows.sort(key=lambda item: (item[1], points_for[item[0]]))

            subgroup: list[int] = []
            subgroup_h2h = None
            subgroup_pf = None
            for index, h2h_total in h2h_rows:
                pf = points_for[index]
                if subgroup and (
                    h2h_total != subgroup_h2h or pf != subgroup_pf
                ):
                    output.append(subgroup)
                    subgroup = []
                if not subgroup:
                    subgroup_h2h = h2h_total
                    subgroup_pf = pf
                subgroup.append(index)
            if subgroup:
                output.append(subgroup)
        else:
            # record_group is already stable Points-For order.
            subgroup = []
            subgroup_pf = None
            for index in record_group:
                pf = points_for[index]
                if subgroup and pf != subgroup_pf:
                    output.append(subgroup)
                    subgroup = []
                if not subgroup:
                    subgroup_pf = pf
                subgroup.append(index)
            if subgroup:
                output.append(subgroup)

        group_start = group_end
    return output
