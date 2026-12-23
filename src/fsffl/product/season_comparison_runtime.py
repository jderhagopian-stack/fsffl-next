"""One bounded, State-scoped comparison artifact; player requests only read it."""
from __future__ import annotations

from collections import OrderedDict
from contextlib import contextmanager, nullcontext
from datetime import UTC, datetime
from threading import Lock, RLock

from fsffl.forecast.season_comparison import SEASON_COMPARISON_VERSION, build_season_comparison
from fsffl.persistence.contracts import ArtifactKey, ReusableArtifactRecord, canonical_fingerprint
from fsffl.memory_attribution import sample_rss_phase


class SeasonComparisonService:
    def __init__(self, *, persistence_store=None, baseline_loader=None,
                 history_store=None, heavy_work=None, ownership_validator=None,
                 builder=build_season_comparison, max_entries=2, frozen_baseline_loader=None, published_depth_loader=None):
        self.store, self.baseline_loader = persistence_store, baseline_loader
        self.history_store, self.heavy_work = history_store, heavy_work
        self.owned, self.builder = ownership_validator, builder
        self.frozen_baseline_loader = frozen_baseline_loader
        self.published_depth_loader = published_depth_loader
        self._cache, self._lock = OrderedDict(), RLock()
        self._build_lock = Lock()
        if not 1 <= max_entries <= 4:
            raise ValueError("season comparison cache must retain between one and four States")
        self._max_entries = max_entries
        self._active_state = None
        self._verified_cohort = None
        self._published_scope = None
        self._legacy_depth_match = None

    @contextmanager
    def _preparing(self, state):
        with self._lock:
            self._active_state = state.state_id
        try:
            yield
        finally:
            with self._lock:
                self._active_state = None

    @staticmethod
    def key(state):
        return ArtifactKey(
            artifact_kind="season_comparison", scope_kind="league_state",
            scope_id=state.state_id,
            input_fingerprint=canonical_fingerprint(state.state_id, SEASON_COMPARISON_VERSION),
            model_version=SEASON_COMPARISON_VERSION,
        )

    def _remember(self, key, payload):
        self._verified_cohort = None
        self._cache[key] = {**payload, "season_observations": {
            row["player_id"]: row for row in payload.get("season_outlook", ())
        }}
        self._cache.move_to_end(key)
        while len(self._cache) > self._max_entries:
            self._cache.popitem(last=False)

    def _read(self, state):
        key = self.key(state)
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        record = self.store.get_reusable_artifact(key) if self.store is not None else None
        if record is None or not record.reusable:
            return None
        payload = {**record.payload, "prepared_at": record.computed_at.isoformat()}
        if (payload.get("version") != SEASON_COMPARISON_VERSION
                or payload.get("league_state_id") != state.state_id
                or payload.get("season") != state.league.season):
            return None
        self._remember(key, payload)
        return self._cache[key]

    def prepare(self, context, *, force=False, already_admitted=False, previous_publication=None):
        """Called only by the existing owned refresh, never a player GET/startup."""
        state = context.league_state
        if state is None or (self.owned is not None and not self.owned(context)):
            return
        # All producers acquire heavy admission before the build lock. The
        # owned refresh already holds admission; reverse ordering can deadlock
        # it against a standalone preparation waiting for the same admission.
        with self._lock:
            if not force and self._read(state) is not None:
                return
        claim = (self.heavy_work.claim(kind="forecast", key=f"season-comparison:{state.state_id}")
                 if self.heavy_work is not None and not already_admitted else nullcontext())
        with claim, self._build_lock:
            if self.owned is not None and not self.owned(context):
                return
            with self._lock:
                if not force and self._read(state) is not None:
                    return
            with self._preparing(state), sample_rss_phase("forecast.season_comparison"):
                fallback_forecasts = ()
                if self.baseline_loader is not None:
                    try:
                        baseline = self.baseline_loader(state)
                        # Only the scored rows are consumed by the outlook builder.
                        # Drop the raw, scoring and uncertainty graph before the
                        # other preseason reader and ROS builder allocate theirs.
                        fallback_forecasts = tuple(baseline.league_scored_forecasts) if baseline else ()
                        del baseline
                    except ValueError:
                        pass  # An uncaptured preseason is unavailable, not invented.
                frozen = (self.frozen_baseline_loader(state) if self.frozen_baseline_loader
                          else {"forecasts": (), "as_of": None, "basis": "not_captured"})
                payload = self.builder(
                    state,
                    preseason_forecasts=frozen["forecasts"],
                    preseason_as_of=frozen["as_of"], preseason_basis=frozen["basis"],
                    fallback_forecasts=fallback_forecasts,
                    history_store=self.history_store,
                    refresh_sources=True,
                )
                if self.owned is not None and not self.owned(context):
                    return
                if payload.get("league_state_id") != state.state_id:
                    raise ValueError("comparison producer returned a different State")
                # Abort before either cache changes. The owned reconciliation will
                # discard its working generation and keep the prior publication dated.
                previous = getattr(previous_publication, "forecast_evidence", None)
                previous_basis = getattr(previous, "simulation_basis", None) or ""
                if (previous_basis.startswith("current_rest_of_season")
                        and previous_publication.simulation_analytics is not None
                        and previous_publication.league_state is not None
                        and previous_publication.league_state.league.league_id == state.league.league_id
                        and previous_publication.league_state.league.season == state.league.season
                        and payload.get("evidence_basis") == "preseason_remaining_prior"):
                    raise ValueError("Current projection feeds unavailable. Last published intelligence retained.")
                computed_at = datetime.now(UTC)
                payload = {**payload, "prepared_at": computed_at.isoformat()}
                if self.store is not None:
                    self.store.put_artifact(ReusableArtifactRecord(
                        key=self.key(state), payload=payload, computed_at=computed_at,
                    ))
                with self._lock:
                    self._remember(self.key(state), payload)

    def _matches_cohort(self, state, payload, evidence):
        from fsffl.forecast.models import ForecastObservation
        bound = getattr(evidence, "simulation_forward_forecasts", None)
        if bound is None:
            return True
        if (not payload or not payload.get("as_of")
                or datetime.fromisoformat(payload["as_of"]) != evidence.simulation_evaluation_as_of
                or evidence.simulation_source_state_id != state.state_id):
            return False
        # Both objects are immutable after preparation. Validate once per hot cohort.
        verified = self._verified_cohort
        if verified and verified[0] is payload and verified[1] is bound:
            return True
        rows = payload.get("forward_forecasts", ())
        if len(rows) != len(bound) or any(ForecastObservation.model_validate(raw) != row
                                         for raw, row in zip(rows, bound, strict=True)):
            return False
        self._verified_cohort = (payload, bound)
        return True

    def published_comparison(self, context, *, preparing=False):
        """One read for the full player universe at the active publication coordinate."""
        state = context.league_state
        evidence = getattr(context, "forecast_evidence", None)
        if not state or not (context.publication_generation_id or preparing):
            return None
        with self._lock:
            payload = self._read(state)
            bound = getattr(evidence, "simulation_forward_forecasts", None)
            aligned = bound is not None and self._matches_cohort(state, payload, evidence)
            if preparing or self.published_depth_loader is None:
                return payload if aligned else None
            key = (context.user_id, state.state_id, context.publication_generation_id)
            if self._published_scope is None or self._published_scope[0] != key:
                scoped = self._read_published_depth(context)
                if scoped is None:
                    return None
                self._published_scope = key, scoped
            revision, rostered = self._published_scope[1]
            if revision:
                if payload and revision == payload.get("prepared_at") and (bound is None or aligned):
                    return payload
            elif aligned:
                # A pre-receipt generation must also agree with the roster totals
                # actually frozen in its surface, even during a same-State refresh.
                vintage = (key, payload["prepared_at"])
                if not self._legacy_depth_match or self._legacy_depth_match[0] != vintage:
                    published = rostered["players"]
                    prepared = payload.get("players", {})
                    matches = any(r["outlook_points"] is not None for r in published.values()) and all(
                        r["outlook_points"] == prepared.get(pid, {}).get("outlook_points")
                        and r["completed_through_week"] == payload.get("completed_through_week")
                        for pid, r in published.items()
                    )
                    self._legacy_depth_match = vintage, matches
                if self._legacy_depth_match[1]:
                    return payload
            return rostered

    def _read_published_depth(self, context):
        state = context.league_state
        surface = self.published_depth_loader(context) or {}
        depth = surface.get("current_position_depth") or {}
        generation = context.publication_generation_id
        if (surface.get("publication_generation_id") != generation
                or depth.get("publication_generation_id", generation) != generation
                or surface.get("league_state_id") != state.state_id
                or depth.get("league_state_id") != state.state_id
                or depth.get("league_id") != state.league.league_id):
            return None
        week = depth.get("completed_through_week")
        return surface.get("season_comparison_prepared_at"), {"version": depth.get("model_version") or "published_position_depth",
                "league_state_id": state.state_id, "season": state.league.season,
                "as_of": depth.get("forecast_as_of"), "evidence_basis": depth.get("evidence_basis"),
                "players": {p["player_id"]: {
                    "status": "ready" if p.get("season_outlook_points") is not None else "unavailable",
                    "outlook_points": p.get("season_outlook_points"), "completed_through_week": week,
                    "ros_basis": p.get("ros_basis") or depth.get("evidence_basis"),
                    "participation_assumption": p.get("participation_assumption"),
                    "participation_reason": p.get("participation_reason"), "low_confidence": p.get("low_confidence"),
                    "actual_points": p.get("season_outlook_points") if week == 18 else None,
                    "ros_points": 0 if week == 18 or p.get("participation_assumption") else None,
                } for p in depth.get("players", ())}}

    def current_position_depth(self, state, evidence=None):
        """Reuse the same governed outlook prepared for this State, if available."""
        from fsffl.forecast.models import ForecastObservation
        from .current_position_depth import build_current_position_depth_from_outlook, unavailable_current_position_depth
        with self._lock:
            payload = self._read(state)
            if not self._matches_cohort(state, payload, evidence):
                return unavailable_current_position_depth(state,
                    reason="Current outlook does not match the published Simulation cohort; Refresh Intelligence")
            if payload is None or "season_outlook" not in payload:
                return None
            outlook = tuple(ForecastObservation.model_validate(row) for row in payload["season_outlook"])
            metadata = {pid: {key: value for key, value in row.items()
                if key.startswith("participation_") or key in ("ros_basis", "low_confidence")}
                for pid, row in payload.get("players", {}).items()}
            for row in payload.get("forward_forecasts", ()):
                metadata.setdefault(row["player_id"], {}).update({
                    "ros_model_version": row["model_version"], "ros_as_of": row["as_of"]})
            basis, completed = payload["evidence_basis"], payload["completed_through_week"]
            failures = dict(payload.get("season_outlook_failures", {}))
        return build_current_position_depth_from_outlook(state, season_outlook=outlook,
            evidence_basis=basis, completed_through_week=completed,
            season_outlook_failures=failures, player_outlook_evidence=metadata)

    def simulation_evidence(self, context, evidence):
        """Read the existing producer; no acquisition from Simulation or player GETs."""
        from dataclasses import replace
        from fsffl.forecast.models import ForecastHorizon, ForecastMetric, ForecastObservation
        state = context.league_state
        with self._lock:
            payload = self._read(state)
            if payload is None or payload.get("completed_through_week") != state.completed_through_week:
                raise ValueError("Current participation-adjusted ROS evidence requires Refresh Intelligence")
            rows = tuple(ForecastObservation.model_validate(row) for row in payload.get("forward_forecasts", ()))
            cutoff = datetime.fromisoformat(payload["as_of"])
            if state.completed_through_week == 18:
                return replace(evidence, uncertainty_ready=False,
                    simulation_forward_forecasts=(), simulation_evaluation_as_of=cutoff,
                    simulation_source_state_id=state.state_id, simulation_basis="completed_actuals_only",
                    simulation_missing_player_ids=(), simulation_bench_checks=())
            from fsffl.team_utility import resolved_playoff_rules_from_league_state
            playoff_rules = resolved_playoff_rules_from_league_state(state)
            from fsffl.state.postseason import verified_path
            if (not verified_path(state, playoff_rules) and playoff_rules is not None and playoff_rules.round_weeks
                    and min(playoff_rules.round_weeks) <= (state.completed_through_week or 0)):
                # Official championship path is missing or contradicts final scores.
                # Withhold Simulation instead of resampling a completed round or
                # failing the whole Forecast/Value/Intrinsic publication.
                return replace(evidence, uncertainty_ready=False,
                    simulation_forward_forecasts=rows, simulation_evaluation_as_of=cutoff,
                    simulation_source_state_id=state.state_id,
                    simulation_basis="completed_postseason_requires_factual_bracket",
                    simulation_missing_player_ids=(), simulation_bench_checks=())
            if cutoff.tzinfo is None or cutoff < state.as_of:
                raise ValueError("Current participation-adjusted ROS evidence is unavailable")
            if any(row.horizon != ForecastHorizon.REST_OF_SEASON
                   or row.metric != ForecastMetric.FANTASY_POINTS or row.as_of > cutoff for row in rows):
                raise ValueError("Invalid Simulation forward evidence coordinates")
            from .simulation_forecasts import missing_active_ids, postseason_bench_exemptions
            missing = tuple(sorted(missing_active_ids(state, {r.player_id for r in rows})))
            basis = payload.get("evidence_basis", "governed_ros")
            remaining = set(missing)
            if remaining and basis == "current_rest_of_season":
                remaining.difference_update(postseason_bench_exemptions(state, missing))
            covered = not remaining
            checks = ()
            if (remaining and basis == "current_rest_of_season"
                    and evidence.uncertainty_ready and payload.get("omission_paces")):
                from fsffl.forecast.omission import OmissionPace
                from .bench_coverage import checked_bench_teams
                try:
                    candidates = tuple(OmissionPace.model_validate(p) for p in payload["omission_paces"]
                                       if isinstance(p, dict) and p.get("player_id") in remaining)
                except (TypeError, ValueError):
                    candidates = ()  # Unusable diagnostics never suppress other forecasts.
                if checked_bench_teams(state, missing, candidates, rows, cutoff):
                    checks, covered = candidates, True
            return replace(evidence,
                           simulation_bench_checks=checks,
                           uncertainty_ready=(evidence.uncertainty_ready and covered
                                              and basis != "preseason_remaining_prior"),
                           simulation_missing_player_ids=missing,
                           simulation_forward_forecasts=rows,
                           simulation_evaluation_as_of=cutoff,
                           simulation_source_state_id=state.state_id,
                           simulation_basis=basis)

    def player(self, context, player_id):
        state = context.league_state
        if state is None:
            return {"status": "unavailable"}
        with self._lock:
            payload = self.published_comparison(context)
            if payload is None:
                return {"status": "preparing" if self._active_state == state.state_id else "needs_refresh", "season": state.league.season,
                        "message": "Refresh Intelligence to prepare the season comparison."}
            row = payload.get("players", {}).get(player_id)
            observation = payload.get("season_observations", {}).get(player_id, {})
            return {**(row or {"status": "unavailable"}),
                    "outlook_distribution": observation.get("distribution"),
                    "outlook_model_version": observation.get("model_version"),
                    "season": payload["season"], "as_of": payload["as_of"],
                    "league_state_id": state.state_id,
                    "publication_generation_id": context.publication_generation_id,
                    "scoring_basis": "current_league_rules"}
