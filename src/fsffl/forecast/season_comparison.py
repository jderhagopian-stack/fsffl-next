"""Shared governed season outlook preparation and read-only card comparison."""
from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta

from fsffl.providers.sleeper_weekly_stats import SleeperWeeklyStatsSource
from fsffl.state.models import Position, Provenance
from .in_season_orchestration import (
    build_governed_in_season_outlook, canonical_week_window,
    fill_current_ros_fumbles_lost_gaps,
    build_current_ros_fumbles_lost_supplement_observations,
)
from .in_season_runtime import build_in_season_forecasts
from .league_scoring import derive_league_scoring_result
from .models import ForecastDistribution, ForecastHorizon, ForecastMetric, ForecastObservation
from .projection_history import career_ros_projection_selector
from .season_rollforward import compose_completed_actuals_with_ros_per_player

SEASON_COMPARISON_VERSION = "season-comparison-v11:qb-omission"
_COMPLETE_SINGLE_SOURCE_ROS = "fsffl:single-source-ros-complete"
_SUPPLEMENTED_SINGLE_SOURCE_ROS = "fsffl:single-source-ros-with-first-party-fumbles"
POSITIONS = {Position.QB, Position.RB, Position.WR, Position.TE}


class StateBoundStats:
    """The completed-week boundary must agree with canonical State."""
    def __init__(self, state, source):
        self.state, self.source = state, source
        self.latest_actuals_capture = None
        from .participation import SparseProductionEvidence
        self.sparse_production = SparseProductionEvidence(state)

    def fetch_nfl_state(self):
        current = self.source.fetch_nfl_state()
        if (current.season != self.state.league.season
                or current.completed_through_week != self.state.completed_through_week):
            raise ValueError("season outlook requires the exact State completed-week boundary")
        return current

    def fetch_week(self, *, season, week):
        if season != self.state.league.season or not 1 <= week <= self.state.completed_through_week:
            raise ValueError("season comparison cannot acquire future or different-season actuals")
        lines = self.source.fetch_week(season=season, week=week)
        if week not in self.sparse_production.weeks:
            self.sparse_production.add_week(week, lines)
        captured = max((line.captured_at for line in lines), default=None)
        if captured is not None:
            self.latest_actuals_capture = max(
                captured, self.latest_actuals_capture or captured,
            )
        return lines

    def fetch_season(self, *, season):
        # The accepted fumbles model consumes prior-season factual production.
        if season >= self.state.league.season:
            raise ValueError("fumbles prior must precede the comparison season")
        return self.source.fetch_season(season=season)


def complete_comparison_ros(state, runtime, *, stats_source, completed, as_of):
    """Preserve the ensemble first, then complete permitted single-source gaps.

    This consumer explicitly labels one-source evidence. It does not lower the
    independent-source minimum of the shared ROS or full-season ensembles.
    """
    full, _ = fill_current_ros_fumbles_lost_gaps(
        state, current_runtime=runtime, stats_source=stats_source,
        completed_through_week=completed, as_of=as_of,
    )
    ready = {row.player_id: row for row in full}
    groups = defaultdict(list)
    for row in runtime.source_observations:
        groups[(row.player_id, row.source)].append(row)
    from .participation import single_source_completion_policy_version

    allow_complete = single_source_completion_policy_version(as_of) is not None
    candidates = {}
    for (pid, _source), rows in sorted(groups.items()):
        if pid in ready or (not allow_complete and pid in candidates):
            continue
        scored = derive_league_scoring_result(
            tuple(rows), rules=state.league.rules,
            source=_COMPLETE_SINGLE_SOURCE_ROS, model_version=SEASON_COMPARISON_VERSION,
        )
        if allow_complete and scored.authoritative_forecasts:
            ready[pid] = scored.authoritative_forecasts[0]
            candidates.pop(pid, None)
            continue
        if pid in candidates:
            continue
        if scored.authoritative_forecasts or any(
            tuple(sorted(item.omitted_rule_stats)) == ("fum_lost",)
            for item in scored.partial_forecasts
        ):
            candidates[pid] = tuple(rows)
    if candidates:
        try:
            supplement = build_current_ros_fumbles_lost_supplement_observations(
                state, current_runtime=runtime, stats_source=stats_source,
                completed_through_week=completed, as_of=as_of,
                eligible_player_ids=set(candidates),
            )
        except Exception:
            supplement = ()
        lost = {row.player_id: row for row in supplement}
        for pid, rows in candidates.items():
            if pid not in lost:
                continue  # Never call an incomplete single-source row complete.
            ordinary = tuple(row for row in rows if row.metric != ForecastMetric.FUMBLES_LOST)
            scored = derive_league_scoring_result(
                ordinary, rules=state.league.rules, supplemental_observations=(lost[pid],),
                source=_SUPPLEMENTED_SINGLE_SOURCE_ROS,
                model_version=SEASON_COMPARISON_VERSION,
            )
            if scored.authoritative_forecasts:
                ready[pid] = scored.authoritative_forecasts[0]
    return runtime.model_copy(update={
        "fantasy_point_forecasts": tuple(ready[pid] for pid in sorted(ready)),
        "partial_fantasy_point_forecasts": tuple(
            row for row in runtime.partial_fantasy_point_forecasts if row.player_id not in ready
        ),
    })


_QB_OMISSION_MINIMUM = 32
_QB_CORE_METRICS = frozenset({
    ForecastMetric.PASS_YARDS, ForecastMetric.PASS_TD, ForecastMetric.INTERCEPTIONS,
    ForecastMetric.RUSH_YARDS, ForecastMetric.RUSH_TD,
})


def _qb_omission_source(runtime, *, start, end, as_of):
    """One recent provider must independently cover 32 canonical QB identities."""
    if runtime is None:
        return None
    successful = set(getattr(runtime, "successful_source_ids", ()))
    players = defaultdict(set)
    old = as_of - timedelta(days=7)
    for row in runtime.source_observations:
        # Razzball currently stamps every position with the newest page time.
        # Its individual forecasts remain usable; that stamp cannot certify QB coverage.
        if (row.source == "razzball" or row.source not in successful
                or row.position != Position.QB
                or row.horizon != ForecastHorizon.REST_OF_SEASON
                or row.period_start != start or row.period_end != end
                or not old < row.provenance.effective_at <= as_of
                or not row.provenance.effective_at <= row.provenance.retrieved_at <= as_of):
            continue
        revision = (row.source, row.provenance.effective_at, row.provenance.retrieved_at, row.model_version)
        players[revision + (row.player_id,)].add(row.metric)
    counts = defaultdict(int)
    for (*revision, _pid), metrics in players.items():
        if _QB_CORE_METRICS <= metrics:
            counts[tuple(revision)] += 1
    return max((key for key, count in counts.items() if count >= _QB_OMISSION_MINIMUM),
               key=lambda key: (key[1], key[2], key[0], key[3]), default=None)


def apply_participation_exceptions(state, result, *, as_of, verified_roles=None, sparse_production=None):
    """Reuse Intrinsic's accepted eligibility, without importing product code."""
    from .participation import (
        recorded_status_based_zero_ros_evidence, recorded_ytd_only_year_one_evidence,
        recorded_ir_no_projection_year_one_evidence, injured_no_projection_receipts, _unsigned_ytd_override,
        PRACTICE_SQUAD_POLICY_VERSION, practice_squad_no_projection_receipt,
    )
    from fsffl.providers.nfl_status_evidence import recorded_nfl_role_receipts
    official = recorded_status_based_zero_ros_evidence(state, as_of=as_of)
    roles = recorded_nfl_role_receipts(state, as_of=as_of)
    roles.update({pid: row for pid, row in (verified_roles or {}).items() if row.captured_at <= as_of})
    ytd = recorded_ytd_only_year_one_evidence(state, as_of=as_of, verified_roles=roles)
    runtime = result.current_runtime
    available = tuple(runtime.source_observations) if runtime is not None else ()
    current_ids = {
        row.player_id for row in runtime.fantasy_point_forecasts
        if row.source not in {_COMPLETE_SINGLE_SOURCE_ROS, _SUPPLEMENTED_SINGLE_SOURCE_ROS}
    } if runtime else set()
    source_ready = bool(getattr(runtime, "successful_source_ids", ()))
    injured = injured_no_projection_receipts(
        state, as_of=as_of, available_projection_rows=available, source_ready=source_ready,
    )
    sparse = sparse_production.receipts(
        as_of=as_of, available_projection_rows=available,
        source_ready=source_ready,
    ) if sparse_production is not None else {}
    projected_ids = {row.player_id for row in available}
    forward = {row.player_id: row for row in result.forward_forecasts}
    explanations = {}
    start = canonical_week_window(state.league.season, result.completed_through_week + 1)[0]
    end = canonical_week_window(state.league.season, 18)[1]
    qb_coverage = _qb_omission_source(runtime, start=start, end=end, as_of=as_of)
    for player in state.players:
        if player.position not in POSITIONS:
            continue
        pid = player.player_id
        receipt = _unsigned_ytd_override(pid, roles=roles, receipts=ytd, as_of=as_of)
        unsigned = not player.nfl_team or player.nfl_team.upper() in {"FA", "N/A", "NONE"}
        if player.position == Position.QB and (pid in current_ids or pid in projected_ids):
            continue  # A supplied QB row is not an omission.
        if unsigned or receipt is not None:
            kind, message, assumption = "unsigned", "No additional production assumed while off an NFL roster.", True
            source = receipt.source if receipt else "canonical-state:no-nfl-team"
            version = receipt.source_version if receipt else SEASON_COMPARISON_VERSION
            observed = receipt.observed_at if receipt else state.as_of
        elif pid in current_ids:
            continue  # Keep complete current projections, as Intrinsic does.
        elif pid in official:
            receipt = official[pid]
            receipt.validate()
            kind, message, assumption = "verified_unavailable", "Recorded season unavailability: no remaining production expected.", False
            source, version, observed = receipt.source, receipt.source_version, receipt.observed_at
        elif player.position == Position.QB and (receipt := practice_squad_no_projection_receipt(
            pid, receipts=ytd, available_projection_rows=available, source_ready=source_ready,
        )) is not None:
            # Independently verified NFL status is not the feed-only omission rule.
            receipt.validate()
            kind, message, assumption = (
                "practice_squad_no_projection",
                "Verified practice squad with no projection: actuals only; no additional production assumed.",
                True,
            )
            source, version, observed = receipt.source, receipt.source_version, receipt.observed_at
        elif player.position == Position.QB:
            if qb_coverage is None:
                continue  # An incomplete QB feed cannot authorize the QB fallback.
            provider, observed, _retrieved, source_version = qb_coverage
            kind, message, assumption = (
                "qb_feed_omission",
                "No rest-of-season projection in a feed covering at least 32 quarterbacks. Actuals only.",
                True,
            )
            source, version = provider, f"{SEASON_COMPARISON_VERSION}:{source_version}"
        else:
            if pid in projected_ids:
                continue  # IR/role assumptions cannot override available source rows.
            receipt = ytd.get(pid)
            if receipt is not None and receipt.source_version.startswith(PRACTICE_SQUAD_POLICY_VERSION):
                receipt = practice_squad_no_projection_receipt(pid, receipts=ytd,
                    available_projection_rows=available,
                    source_ready=source_ready)
            receipt = receipt or recorded_ir_no_projection_year_one_evidence(
                state, player_id=pid, as_of=as_of, available_projection_rows=available,
            )
            receipt = receipt or injured.get(pid) or sparse.get(pid)
            if receipt is None:
                continue
            receipt.validate()
            kind = "ir_no_projection" if receipt.source in {"fsffl:exact-state-ir-no-projection", "fsffl:exact-state-nfl-ir-no-projection"} else "approved_role"
            if receipt.source_version.startswith(PRACTICE_SQUAD_POLICY_VERSION):
                kind = "practice_squad_no_projection"
            if receipt.source == "fsffl:injured-no-ros":
                kind = "injured_no_projection"
            if receipt.source == "fsffl:completed-week-sparse-production-no-projection":
                kind = "sparse_production"
            message = ("Injured with no rest-of-season projection. Expect 0 more points this season."
                       if kind == "injured_no_projection" else
                       "Verified practice squad with no projection: actuals only; no additional production assumed."
                       if kind == "practice_squad_no_projection" else
                       "Little or no production and no projection: actuals only; no additional production assumed."
                       if kind == "sparse_production" else
                       "IR with no projection: actuals only; no additional production assumed."
                       if kind == "ir_no_projection" else
                       "Approved roster-status fallback: actuals only; no additional production assumed.")
            assumption = True
            source, version, observed = receipt.source, receipt.source_version, receipt.observed_at
        forward[pid] = ForecastObservation(
            player_id=pid, position=player.position, horizon=ForecastHorizon.REST_OF_SEASON,
            metric=ForecastMetric.FANTASY_POINTS, period_start=start, period_end=end,
            as_of=as_of, distribution=ForecastDistribution(mean=0, stddev=0, p10=0, p50=0, p90=0),
            source="fsffl:no-nfl-team-no-ros" if kind == "unsigned" else f"fsffl:participation-zero-ros:{kind}",
            model_version=version,
            provenance=Provenance(source=source, retrieved_at=observed, effective_at=observed, source_version=version),
        )
        explanations[pid] = {"participation_basis": kind, "participation_reason": message,
            "participation_assumption": assumption, "participation_source": source,
            "participation_source_version": version, "participation_observed_at": observed.isoformat()}
    result.forward_forecasts = tuple(forward[pid] for pid in sorted(forward))
    return explanations


def build_participation_adjusted_outlook(state, *, preseason_forecasts,
                                        stats_source=None, history_store=None,
                                        clock=None, fallback_forecasts=None,
                                        refresh_sources=False, include_omission_evidence=False):
    """One Forecast preparation path for cards and Current lineup consumers.

    Return typed governed observations, explanatory participation metadata and
    evaluation time. No display rows, persistence cache or new acquisition owner.
    """
    live_clock = clock or (lambda: datetime.now(UTC))
    now = live_clock()
    stats = StateBoundStats(state, stats_source or SleeperWeeklyStatsSource())

    def evaluation_clock():
        # Actuals are acquired before the ROS runtime. Its evaluation cutoff
        # must include those observed facts; original provider timestamps stay
        # in provenance. Never freeze the cutoff before network acquisition.
        return max(live_clock(), now, stats.latest_actuals_capture or now)

    def ros_builder(league_state, **kwargs):
        evaluation_cutoff = kwargs["clock"]()
        history_reader = getattr(history_store, "latest_revisions", None)
        if callable(history_reader):
            kwargs["source_revisions"] = history_reader(
                career_ros_projection_selector(
                    season=state.league.season, completed_through_week=state.completed_through_week,
                    as_of=evaluation_cutoff,
                )
            )
            kwargs["supplement_missing_sources"] = True
        if refresh_sources:
            kwargs["refresh_sources"] = True
        kwargs["allow_undercovered_sources"] = True
        runtime = build_in_season_forecasts(league_state, **kwargs)
        if not runtime.source_observations:
            raise ValueError("no current ROS source evidence; use the labeled preserved prior")
        return complete_comparison_ros(
            state, runtime, stats_source=stats, completed=state.completed_through_week,
            as_of=max(evaluation_cutoff, runtime.evaluation_as_of),
        )

    result = build_governed_in_season_outlook(
        state, preseason_season_forecasts=tuple(
            fallback_forecasts if fallback_forecasts is not None else preseason_forecasts),
        stats_source=stats, clock=evaluation_clock, runtime_builder=ros_builder,
        history_writer=history_store,
    )
    participation = {}
    if result.completed_through_week < 18:
        players_by_id = {player.player_id: player for player in state.players}
        participation_cutoff = max(evaluation_clock(), result.current_runtime.evaluation_as_of
                                   if result.current_runtime is not None else now)
        forward_before_roles = result.forward_forecasts
        participation = apply_participation_exceptions(
            state, result, as_of=participation_cutoff, sparse_production=stats.sparse_production,
        )
        # Spend the four-page allowance on gaps left after existing rules have
        # handled IR and sparse production. Recheck known roles for promotions too.
        if stats_source is None and clock is None:
            from fsffl.providers.nfl_status_evidence import acquire_official_reserve_role_receipts
            rostered = {r.player_id for t in state.team_states for r in t.roster}
            covered = {r.player_id for r in result.forward_forecasts}
            healthy = bool(getattr(result.current_runtime, "successful_source_ids", ()))
            verified_roles = acquire_official_reserve_role_receipts(
                state, evaluation_cutoff=participation_cutoff, allow_current_capture=True,
                missing_projection_ids=rostered - covered if healthy else (),
            )
            if verified_roles:
                participation_cutoff = max(participation_cutoff, *(r.captured_at for r in verified_roles.values()))
                # A promotion may revoke an assumption from the first pass.
                result.forward_forecasts = forward_before_roles
                participation = apply_participation_exceptions(
                    state, result, as_of=participation_cutoff, verified_roles=verified_roles,
                    sparse_production=stats.sparse_production,
                )
        if include_omission_evidence:
            from .omission import omission_paces
            result.omission_paces = omission_paces(
                state, result, stats=stats.sparse_production, as_of=participation_cutoff,
            )
        result.season_outlook, result.season_outlook_failures = compose_completed_actuals_with_ros_per_player(
            completed_actuals=result.completed_actuals, ros_forecasts=result.forward_forecasts,
            season_start=canonical_week_window(state.league.season, 1)[0],
            expected_roster_positions={
                entry.player_id: players_by_id[entry.player_id].position
                for team in state.team_states for entry in team.roster
                if entry.player_id in players_by_id and players_by_id[entry.player_id].position in POSITIONS
            },
        )
    return result, participation, now


def outlook_evidence_labels(ros, evidence_basis, participation=None):
    """Explain an accepted input without changing its quantitative authority."""
    labels = participation or {}
    basis = ros.source if ros is not None else evidence_basis
    return {**labels, "ros_basis": basis,
            "low_confidence": bool(labels.get("participation_assumption"))
            or "single-source" in basis or "prior" in basis or "no-nfl-team" in basis}


def build_season_comparison(state, *, preseason_forecasts, preseason_as_of=None,
                            stats_source=None, history_store=None, clock=None,
                            fallback_forecasts=None, preseason_basis="original_published_preseason",
                            refresh_sources=False):
    """Build small player rows; keep actuals and remaining uncertainty separate."""
    result, participation, now = build_participation_adjusted_outlook(
        state, preseason_forecasts=preseason_forecasts, stats_source=stats_source,
        history_store=history_store, clock=clock, fallback_forecasts=fallback_forecasts,
        refresh_sources=refresh_sources, include_omission_evidence=True,
    )
    baseline = {row.player_id: row for row in preseason_forecasts
                if row.horizon == ForecastHorizon.SEASON and row.metric == ForecastMetric.FANTASY_POINTS}
    forward = {row.player_id: row for row in result.forward_forecasts}
    outlook = {row.player_id: row for row in result.season_outlook}
    actuals = defaultdict(list)
    season_start, _ = canonical_week_window(state.league.season, 1)
    for row in result.completed_actuals:
        actuals[row.player_id].append(row)
    players = {}
    for player in state.players:
        if player.position not in POSITIONS:
            continue
        pid = player.player_id
        records = sorted(actuals[pid], key=lambda row: row.period_start)
        earned = sum(row.actual for row in records) if records else (0.0 if result.completed_through_week == 0 else None)
        prior, ros, total = baseline.get(pid), forward.get(pid), outlook.get(pid)
        prior_points = prior.distribution.mean if prior is not None else None
        ros_points = ros.distribution.mean if ros is not None else (0.0 if result.completed_through_week == 18 else None)
        total_points = total.distribution.mean if total is not None else None
        weekly = []
        cumulative = 0.0
        points_by_week = {(row.period_start - season_start).days // 7 + 1: row.actual for row in records}
        if records:
            for week in range(1, result.completed_through_week + 1):
                cumulative += points_by_week.get(week, 0.0)
                weekly.append({"week": week, "points": cumulative})
        players[pid] = {
            **outlook_evidence_labels(ros, result.evidence_basis, participation.get(pid)),
            "status": "ready" if total_points is not None else "partial",
            "preseason_points": prior_points, "actual_points": earned,
            "ros_points": ros_points, "outlook_points": total_points,
            "change_from_preseason": total_points - prior_points if total_points is not None and prior_points is not None else None,
            "preseason_as_of": preseason_as_of or (prior.as_of.isoformat() if prior is not None else None),
            "preseason_basis": preseason_basis,
            "completed_through_week": result.completed_through_week,
            "weekly_actuals": weekly,
            "ros_p10": ros.distribution.p10 if ros is not None else None,
            "ros_p90": ros.distribution.p90 if ros is not None else None,
            "reason": result.season_outlook_failures.get(pid),
        }
    measured_as_of = max([now] + [row.finalized_at for row in result.completed_actuals]
                          + [row.as_of for row in result.forward_forecasts])
    paces = getattr(result, "omission_paces", ())
    if paces:
        measured_as_of = max(measured_as_of, paces[0].as_of)
    return {"version": SEASON_COMPARISON_VERSION, "league_state_id": state.state_id,
            **({"omission_paces": [p.model_dump(mode="json") for p in paces]} if paces else {}),
            "season": state.league.season, "as_of": measured_as_of.isoformat(),
            "completed_through_week": result.completed_through_week, "players": players,
            "forward_forecasts": [row.model_dump(mode="json") for row in result.forward_forecasts],
            "evidence_basis": result.evidence_basis,
            "season_outlook": [row.model_dump(mode="json") for row in result.season_outlook],
            "season_outlook_failures": dict(result.season_outlook_failures)}
