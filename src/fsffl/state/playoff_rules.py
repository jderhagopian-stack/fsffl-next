"""Exact or settings-derived playoff shape shared by State and Simulation."""
from .models import LeaguePlayoffRules, LeagueState


def resolved_playoff_rules_from_league_state(
    league_state: LeagueState,
) -> LeaguePlayoffRules | None:
    """Return exact or defensibly settings-derived canonical postseason rules."""

    league_rules = league_state.league.rules
    playoff_team_count = league_rules.playoff_team_count
    playoff_rules = league_rules.playoff_rules
    if (
        playoff_team_count is not None
        and playoff_team_count >= 2
        and playoff_rules is None
        and league_rules.playoff_start_week is not None
    ):
        playoff_rules = _settings_derived_playoff_rules(
            playoff_team_count, league_rules.playoff_start_week
        )
    return playoff_rules


def _settings_derived_playoff_rules(
    playoff_team_count: int, playoff_start_week: int
) -> LeaguePlayoffRules | None:
    """Build the standard fixed seeded bracket from basic canonical settings.

    Sleeper exposes the playoff team count and start week for ordinary leagues.
    Those facts support the top-N qualification assumption and, for the standard
    2/4/6/8-team formats, a derived bracket. Other sizes retain qualification
    odds while the title structure remains unavailable absent exact evidence.
    """
    if playoff_team_count in (2,):
        round_count, bye_seeds = 1, ()
    elif playoff_team_count == 4:
        round_count, bye_seeds = 2, ()
    elif playoff_team_count == 6:
        round_count, bye_seeds = 3, (1, 2)
    elif playoff_team_count == 8:
        round_count, bye_seeds = 3, ()
    else:
        # Round count/byes are retained as an explicit unsupported standard
        # shape. Qualification is still derived from finish rank.
        round_count, bye_seeds = 1, ()
    round_weeks = tuple(range(playoff_start_week, playoff_start_week + round_count))
    if round_weeks[-1] > 22:
        return None
    return LeaguePlayoffRules(
        playoff_team_count=playoff_team_count,
        playoff_start_week=playoff_start_week,
        round_count=round_count,
        round_weeks=round_weeks,
        bye_count=len(bye_seeds),
        bye_seeds=bye_seeds,
        seeding_policy="overall_standings",
        standings_tiebreak_policy="wins_then_points_for_then_team_id_v1",
        reseeding_policy="fixed_bracket",
        bracket_authority="settings_derived_standard",
        bracket_derivation_policy="seeded_standard_fixed_v1",
        championship_round_number=round_count,
        championship_week=round_weeks[-1],
        championship_matchup_id="championship",
        playoff_scoring_policy="same_as_league_regular_season",
        matchup_tiebreak_policy="higher_original_seed",
    )
