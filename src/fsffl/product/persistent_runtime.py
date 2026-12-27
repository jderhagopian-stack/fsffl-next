from __future__ import annotations

import logging
from collections import OrderedDict
from datetime import timedelta
from dataclasses import replace
from time import monotonic
from concurrent.futures import Future, ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from threading import RLock
from weakref import ReferenceType, ref

from fsffl.journey_telemetry import trace_restore_stage

from fsffl.persistence import PersistenceStore, persistence_store_from_env
from fsffl.persistence.session import (
    migrate_legacy_last_good_identity,
    persist_league_last_good_identity,
    persist_forecast_replay_decision,
    persist_runtime_identity,
    persist_runtime_snapshot,
    restore_forecast_replay_decision,
    restore_last_good_state_identity,
    restore_runtime_snapshot,
    restore_published_generation_identity,
    restore_published_state_bound_intelligence,
    restore_refresh_inputs,
    restore_state_bound_raw_forecast_evidence,
)
from fsffl.memory_attribution import log_object_graph, sample_rss_phase
from fsffl.persistence.runtime_cache import (
    FORECAST_ARTIFACT_KIND,
    SIMULATION_ARTIFACT_KIND,
    VALUE_ARTIFACT_KIND,
)
from fsffl.state.history import StateSnapshotStore

from .runtime import (
    PrivateBetaRuntimeStore,
    ServedIntelligenceSnapshot,
    UserRuntimeContext,
    raw_forecast_compatibility_reasons,
    raw_forecast_input_fingerprint,
    replay_live_forecast_evidence_for_state,
)

_logger = logging.getLogger("fsffl.product.persistence")
MAX_CHECKPOINTED_ARTIFACT_KEY_USERS = 128


class PersistentPrivateBetaRuntimeStore(PrivateBetaRuntimeStore):
    """Durability wrapper around the proven in-memory private-beta runtime.

    Postgres is a reusable state/artifact cache only. Any persistence failure fails open
    to the existing runtime so storage can never become a second model authority or a
    single point of failure for calculations already in memory.

    Hosted latency rule: persistence never sits on the user-request path. Canonical
    league State is checkpointed as soon as it is usable, and richer Forecast /
    Simulation / Value checkpoints follow in mutation order on one serialized worker.
    The same worker may also retain exact canonical State snapshots in the State-history
    store; that history is read-only persistence of State authority, never reconstruction.
    """

    def __init__(
        self,
        persistence_store: PersistenceStore | None = None,
        *,
        state_snapshot_store: StateSnapshotStore | None = None,
    ) -> None:
        super().__init__()
        self._persistence = persistence_store if persistence_store is not None else persistence_store_from_env()
        from fsffl.persistence.account_rules import AccountRuleSettingsStore
        self.account_rule_settings = AccountRuleSettingsStore(self._persistence)
        self._state_history = state_snapshot_store
        self._restore_attempted: set[str] = set()
        # Each active user owns one ordered checkpoint worker, but idle workers are
        # retired as soon as that user's latest queued checkpoint finishes. This
        # preserves strict per-user write order without retaining one thread forever
        # for every user that has ever touched the process.
        self._checkpoint_executor_registry_lock = RLock()
        self._checkpoint_executors: dict[str, ThreadPoolExecutor] = {}
        self._state_history_executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="fsffl-state-history",
        )
        self._checkpoint_futures: dict[str, Future[bool]] = {}
        self._checkpoint_state_ids: dict[str, str] = {}
        self._checkpoint_kinds: dict[str, str] = {}
        self._managed_team_checkpoint_futures: dict[
            str, tuple[str, str, Future[bool]]
        ] = {}
        self._last_good_guard_users: set[str] = set()
        self._forecast_replay_decisions: dict[str, dict[str, object]] = {}
        # Weak source references let same-State checkpoint stages reuse already
        # persisted immutable Forecast/Simulation keys without retaining payloads.
        self._checkpointed_artifact_keys: OrderedDict[
            str,
            tuple[str, dict[str, tuple[ReferenceType[object], object]]],
        ] = OrderedDict()

    def _record_forecast_replay_decision(
        self,
        user_id: str,
        *,
        league_state,
        decision: dict[str, object],
    ) -> None:
        payload = {
            **decision,
            "target_league_id": league_state.league.league_id,
            "target_state_id": league_state.state_id,
        }
        with self._lock:
            self._forecast_replay_decisions[user_id] = payload
        if self._persistence is not None:
            try:
                persist_forecast_replay_decision(
                    self._persistence,
                    user_id=user_id,
                    league_state=league_state,
                    decision=payload,
                )
            except Exception as exc:
                _logger.warning(
                    "FSFFL Forecast replay decision persistence failed user=%s league=%s state=%s error=%s",
                    user_id,
                    league_state.league.league_id,
                    league_state.state_id,
                    exc,
                )
        _logger.info(
            "FSFFL Forecast replay decision user=%s league=%s target_state=%s selection=%s raw_compatibility=%s reason=%s rejection_components=%s prior_state=%s",
            user_id,
            league_state.league.league_id,
            league_state.state_id,
            payload.get("selection"),
            payload.get("raw_compatibility"),
            payload.get("reason"),
            payload.get("rejection_components"),
            payload.get("prior_state_id"),
        )

    def forecast_replay_decision(self, user_id: str) -> dict[str, object] | None:
        current = super().get(user_id)
        if current.league_state is None:
            return None
        state_id = current.league_state.state_id
        with self._lock:
            cached = self._forecast_replay_decisions.get(user_id)
        if cached is not None and cached.get("target_state_id") == state_id:
            return dict(cached)
        if self._persistence is None:
            return None
        try:
            restored = restore_forecast_replay_decision(
                self._persistence,
                user_id=user_id,
                league_state=current.league_state,
            )
        except Exception as exc:
            _logger.warning(
                "FSFFL Forecast replay decision restore failed user=%s state=%s error=%s",
                user_id,
                state_id,
                exc,
            )
            return None

        # The persistence read is deliberately outside lifecycle mutation locks so
        # ordinary diagnostics stay nonblocking. Revalidate State before exposing it;
        # a concurrent team/league/State change must never surface a stale decision.
        after = super().get(user_id)
        if after.league_state is None or after.league_state.state_id != state_id:
            return None
        if restored is not None:
            with self._lock:
                self._forecast_replay_decisions[user_id] = restored
            return dict(restored)
        return None

    def forecast_replay_decision_cached(
        self,
        user_id: str,
    ) -> dict[str, object] | None:
        """Return only already-observed replay diagnostics without durable I/O.

        Foreground product-context/status reads use this path so a fresh league State
        cannot become unusable merely because persistence is busy. Reconciliation
        remains responsible for restoring/recording durable replay authority.
        """

        current = super().get(user_id)
        if current.league_state is None:
            return None
        state_id = current.league_state.state_id
        with self._lock:
            cached = self._forecast_replay_decisions.get(user_id)
        if cached is None or cached.get("target_state_id") != state_id:
            return None
        return dict(cached)

    @property
    def persistence_enabled(self) -> bool:
        return self._persistence is not None

    def _persist_state_history(self, league_state) -> None:
        if self._state_history is None:
            return
        try:
            from fsffl.state.account_rules import provider_rule_state
            # Shared factual replay must not learn a personal analysis rule.
            # The derived State remains durable in its private artifact scope.
            provider = provider_rule_state(league_state)
            if provider.linked_draft_finish or provider._closing_witness:
                provider = provider.model_copy(update={"linked_draft_finish": None})
                provider._closing_witness = None
            self._state_history.save(provider)
        except Exception as exc:  # history retention must also fail open
            _logger.warning("FSFFL State history checkpoint failed league=%s error=%s", league_state.league.league_id, exc)

    def _checkpoint_executor_for(self, user_id: str) -> ThreadPoolExecutor:
        with self._checkpoint_executor_registry_lock:
            executor = self._checkpoint_executors.get(user_id)
            if executor is None:
                executor = ThreadPoolExecutor(
                    max_workers=1,
                    thread_name_prefix=f"fsffl-persist-{user_id[:16]}",
                )
                self._checkpoint_executors[user_id] = executor
            return executor

    def _retire_checkpoint_executor(
        self,
        user_id: str,
        completed: Future[bool],
    ) -> None:
        executor = None
        with self.lifecycle_operation(user_id):
            if self._checkpoint_futures.get(user_id) is not completed:
                return
            with self._checkpoint_executor_registry_lock:
                executor = self._checkpoint_executors.pop(user_id, None)
        if executor is not None:
            executor.shutdown(wait=False)

    def _checkpoint_state_history_async(self, league_state) -> None:
        if self._state_history is None:
            return
        self._state_history_executor.submit(self._persist_state_history, league_state)

    @staticmethod
    def _checkpoint_sources(context):
        return {
            FORECAST_ARTIFACT_KIND: context.forecast_evidence,
            SIMULATION_ARTIFACT_KIND: context.simulation_analytics,
            VALUE_ARTIFACT_KIND: context.value_evidence,
        }

    def _reusable_keys(self, user_id, context):
        """The session writer rechecks State, Forecast dependency and RNG version."""
        sources = self._checkpoint_sources(context)
        reusable_keys = {}
        with self._lock:
            cached = self._checkpointed_artifact_keys.get(user_id)
            if cached is not None:
                self._checkpointed_artifact_keys.move_to_end(user_id)
        if cached is not None and cached[0] == context.league_state.state_id:
            for kind, source in sources.items():
                entry = cached[1].get(kind)
                if source is not None and entry is not None and entry[0]() is source:
                    reusable_keys[kind] = entry[1]
        return reusable_keys

    def _remember_keys(self, user_id, context, persisted_keys):
        sources = self._checkpoint_sources(context)
        next_entries: dict[str, tuple[ReferenceType[object], object]] = {}
        for kind, source in sources.items():
            key = persisted_keys.get(kind)
            if source is None or key is None:
                continue
            try:
                next_entries[kind] = (ref(source), key)
            except TypeError:
                # Non-weak-referenceable payloads remain correct; they
                # simply do not participate in this optimization.
                continue
        with self._lock:
            self._checkpointed_artifact_keys[user_id] = (
                context.league_state.state_id,
                next_entries,
            )
            self._checkpointed_artifact_keys.move_to_end(user_id)
            while len(self._checkpointed_artifact_keys) > MAX_CHECKPOINTED_ARTIFACT_KEY_USERS:
                self._checkpointed_artifact_keys.popitem(last=False)

    def _persist_context(self, user_id: str, context: UserRuntimeContext) -> bool:
        if context.league_state is None:
            return True
        started = monotonic()
        durable = True
        if self._persistence is not None:
            try:
                persisted_keys = persist_runtime_snapshot(
                    self._persistence,
                    user_id=user_id,
                    league_state=context.league_state,
                    selected_team_id=context.selected_team_id,
                    forecast_evidence=context.forecast_evidence,
                    simulation_analytics=context.simulation_analytics,
                    value_evidence=context.value_evidence,
                    publication_generation_id=context.publication_generation_id,
                    reusable_artifact_keys=self._reusable_keys(user_id, context),
                )
                self._remember_keys(user_id, context, persisted_keys)
            except Exception as exc:  # persistence must not break authoritative runtime
                durable = False
                _logger.warning("FSFFL persistence checkpoint failed user=%s error=%s", user_id, exc)
        self._persist_state_history(context.league_state)
        _logger.info(
            "FSFFL persistence checkpoint completed user=%s league=%s state=%s forecast=%s simulation=%s value=%s served_state=%s durable=%s elapsed=%.3fs",
            user_id,
            context.league_state.league.league_id,
            context.league_state.state_id,
            bool(context.forecast_evidence),
            bool(context.simulation_analytics),
            bool(context.value_evidence),
            (
                context.served_intelligence.league_state_id
                if context.served_intelligence is not None
                else None
            ),
            durable,
            max(0.0, monotonic() - started),
        )
        return durable

    def _checkpoint_async(
        self,
        user_id: str,
        context: UserRuntimeContext,
    ) -> Future[bool] | None:
        if context.league_state is None or (
            self._persistence is None and self._state_history is None
        ):
            return None
        # Each user owns a single-thread checkpoint queue. Within the same exact
        # State, a newer context subsumes an older queued checkpoint (State ->
        # Forecast -> Simulation -> Value), so cancel queued superseded work before
        # appending the latest snapshot. Running work and cross-State work are never
        # interrupted; different users use different queues.
        state_id = context.league_state.state_id
        with self.lifecycle_operation(user_id):
            previous = self._checkpoint_futures.get(user_id)
            previous_state_id = self._checkpoint_state_ids.get(user_id)
            previous_kind = self._checkpoint_kinds.get(user_id)
            # Publish the replacement future as the user's durability barrier before
            # canceling a superseded queued future. Future.cancel() runs callbacks
            # synchronously; canceling first can make that obsolete future look like
            # the latest barrier and retire the executor while an older checkpoint is
            # still running. That would let the replacement jump onto a new executor
            # and overtake the running write, breaking restart ordering.
            future = self._checkpoint_executor_for(user_id).submit(
                self._persist_context,
                user_id,
                context,
            )
            self._checkpoint_futures[user_id] = future
            self._checkpoint_state_ids[user_id] = state_id
            self._checkpoint_kinds[user_id] = "snapshot"
            future.add_done_callback(
                lambda completed, uid=user_id: self._retire_checkpoint_executor(
                    uid,
                    completed,
                )
            )

            if (
                previous is not None
                and previous_kind != "managed_team_identity"
                and previous_state_id == state_id
                and not previous.done()
                and previous.cancel()
            ):
                _logger.info(
                    "FSFFL persistence checkpoint coalesced user=%s state=%s",
                    user_id,
                    state_id,
                )
        return future

    def _persist_managed_team_identity(
        self,
        user_id: str,
        context: UserRuntimeContext,
        expected_generation: int,
    ) -> bool:
        if context.league_state is None:
            return False
        if self._persistence is None:
            return True
        started = monotonic()
        try:
            # Serialize the tiny pointer upsert with same-user lifecycle identity.
            # Reads remain memory-only and cross-user work remains independent. The
            # generation check prevents an older queued team write from regressing a
            # newer State/team publication after heavy checkpoint activity.
            with self.lifecycle_operation(user_id):
                current = super().get(user_id)
                if (
                    self.league_generation(user_id) != expected_generation
                    or current.league_state is None
                    or current.league_state.state_id != context.league_state.state_id
                    or current.selected_team_id != context.selected_team_id
                ):
                    _logger.info(
                        "FSFFL managed-team checkpoint skipped stale identity user=%s expected_generation=%s current_generation=%s",
                        user_id,
                        expected_generation,
                        self.league_generation(user_id),
                    )
                    return False
                persist_runtime_identity(
                    self._persistence,
                    user_id=user_id,
                    league_state=context.league_state,
                    selected_team_id=context.selected_team_id,
                )
        except Exception as exc:
            _logger.warning(
                "FSFFL managed-team checkpoint failed user=%s team=%s error=%s",
                user_id,
                context.selected_team_id,
                exc,
            )
            return False
        _logger.info(
            "FSFFL managed-team checkpoint completed user=%s league=%s state=%s team=%s elapsed=%.3fs",
            user_id,
            context.league_state.league.league_id,
            context.league_state.state_id,
            context.selected_team_id,
            max(0.0, monotonic() - started),
        )
        return True

    def _checkpoint_managed_team_async(
        self,
        user_id: str,
        context: UserRuntimeContext,
    ) -> Future[bool] | None:
        if context.league_state is None or context.selected_team_id is None:
            return None
        if self._persistence is None:
            return None
        state_id = context.league_state.state_id
        team_id = context.selected_team_id
        with self.lifecycle_operation(user_id):
            expected_generation = self.league_generation(user_id)
            previous = self._checkpoint_futures.get(user_id)
            previous_state_id = self._checkpoint_state_ids.get(user_id)
            previous_kind = self._checkpoint_kinds.get(user_id)

            # Identity-only work shares the same per-user executor as State/artifact
            # checkpoints. It therefore cannot overtake an older canonical-State
            # write, but it also does not replay large model artifacts merely to
            # persist a managed-team choice.
            future = self._checkpoint_executor_for(user_id).submit(
                self._persist_managed_team_identity,
                user_id,
                context,
                expected_generation,
            )
            self._checkpoint_futures[user_id] = future
            self._checkpoint_state_ids[user_id] = state_id
            self._checkpoint_kinds[user_id] = "managed_team_identity"
            self._managed_team_checkpoint_futures[user_id] = (
                state_id,
                team_id,
                future,
            )
            future.add_done_callback(
                lambda completed, uid=user_id: self._retire_checkpoint_executor(
                    uid,
                    completed,
                )
            )

            # Rapid A -> B team choices may coalesce, but never cancel the older
            # State/artifact checkpoint that makes the referenced State restorable.
            if (
                previous is not None
                and previous_kind == "managed_team_identity"
                and previous_state_id == state_id
                and not previous.done()
                and previous.cancel()
            ):
                _logger.info(
                    "FSFFL managed-team checkpoint coalesced user=%s state=%s team=%s",
                    user_id,
                    state_id,
                    team_id,
                )
        return future

    def wait_for_managed_team_checkpoint(
        self,
        user_id: str,
        *,
        team_id: str,
        state_id: str | None = None,
        timeout: float = 30.0,
    ) -> bool:
        """Wait for and verify the exact managed-team durability barrier."""

        if self._persistence is None:
            return True
        with self.lifecycle_operation(user_id):
            target = self._managed_team_checkpoint_futures.get(user_id)
        if target is None:
            return False
        target_state_id, target_team_id, future = target
        if target_team_id != team_id or (
            state_id is not None and target_state_id != state_id
        ):
            return False
        try:
            if not bool(future.result(timeout=timeout)):
                return False
        except FutureTimeoutError:
            _logger.warning(
                "FSFFL managed-team checkpoint timed out user=%s state=%s team=%s",
                user_id,
                target_state_id,
                target_team_id,
            )
            return False
        except Exception as exc:
            _logger.warning(
                "FSFFL managed-team checkpoint wait failed user=%s team=%s error=%s",
                user_id,
                target_team_id,
                exc,
            )
            return False

        durable = self._persistence.get_user_runtime_context(user_id=user_id)
        return bool(
            durable is not None
            and durable.state_hash == target_state_id
            and durable.selected_team_id == target_team_id
        )
    def wait_for_checkpoint(self, user_id: str, *, timeout: float = 30.0) -> bool:
        """Wait for the latest serialized checkpoint without moving persistence onto the request path."""

        with self.lifecycle_operation(user_id):
            future = self._checkpoint_futures.get(user_id)
        if future is None:
            return True
        try:
            return bool(future.result(timeout=timeout))
        except FutureTimeoutError:
            _logger.warning("FSFFL persistence checkpoint timed out user=%s", user_id)
            return False
        except Exception as exc:
            _logger.warning("FSFFL persistence checkpoint wait failed user=%s error=%s", user_id, exc)
            return False

    def _install_restored_snapshot_if_current(
        self,
        user_id: str,
        *,
        snapshot,
        captured_generation: int,
    ) -> UserRuntimeContext:
        """Install explicit durable restore only if no newer runtime identity won."""

        with self.lifecycle_operation(user_id):
            current = super().get(user_id)
            if (
                user_id in self._restore_attempted
                or current.league_state is not None
                or self.league_generation(user_id) != captured_generation
            ):
                _logger.info(
                    "FSFFL durable runtime restore skipped stale install user=%s captured_generation=%s current_generation=%s current_league=%s",
                    user_id,
                    captured_generation,
                    self.league_generation(user_id),
                    (
                        current.league_state.league.league_id
                        if current.league_state is not None
                        else None
                    ),
                )
                return current

            self._restore_attempted.add(user_id)
            if snapshot is None:
                return current

            try:
                resolved_state = self.prepare_account_league_state(user_id, snapshot.league_state)
            except Exception:
                self._restore_attempted.discard(user_id)
                raise
            if resolved_state.state_id != snapshot.league_state.state_id:
                # A crash can occur after the small settings commit but before
                # State activation. Never attach the old rule generation on restore.
                context = super().set_league_state(user_id, resolved_state)
                if snapshot.selected_team_id is not None:
                    context = super().select_team(user_id, snapshot.selected_team_id)
                self._checkpoint_async(user_id, context)
                return context
            super().set_league_state(user_id, resolved_state)
            if snapshot.forecast_evidence is not None:
                restored = super().set_intelligence_bundle(
                    user_id,
                    league_state=resolved_state,
                    forecast_evidence=snapshot.forecast_evidence,
                    simulation_analytics=snapshot.simulation_analytics,
                    value_evidence=snapshot.value_evidence,
                )
                self._contexts[user_id] = replace(
                    restored,
                    intelligence_reused=True,
                )
            elif snapshot.value_evidence is not None:
                restored = super().set_value_evidence(
                    user_id,
                    snapshot.value_evidence,
                )
                self._contexts[user_id] = replace(
                    restored,
                    intelligence_reused=True,
                )

            # Restore managed-team identity before attaching a team-specific served
            # publication generation. select_team intentionally clears any prior
            # team-specific presentation identity, so the inverse ordering would
            # discard the validated served generation we just restored.
            if snapshot.selected_team_id is not None:
                super().select_team(user_id, snapshot.selected_team_id)
            if (
                snapshot.served_league_id is not None
                and snapshot.served_league_state_id is not None
                and snapshot.served_as_of is not None
            ):
                super().set_served_intelligence(
                    user_id,
                    ServedIntelligenceSnapshot(
                        league_id=snapshot.served_league_id,
                        league_state_id=snapshot.served_league_state_id,
                        as_of=snapshot.served_as_of,
                        team_ids=snapshot.served_team_ids,
                        publication_generation_id=(
                            snapshot.served_publication_generation_id
                        ),
                    ),
                )
            if snapshot.publication_generation_id is not None:
                super().bind_publication_generation_id(
                    user_id,
                    snapshot.publication_generation_id,
                )
            if (
                snapshot.restored_from_last_good
                and snapshot.forecast_evidence is not None
                and snapshot.simulation_analytics is not None
                and snapshot.value_evidence is not None
            ):
                self._last_good_guard_users.add(user_id)
            else:
                self._last_good_guard_users.discard(user_id)

            installed = super().get(user_id)

        # Durable restore bookkeeping is continuity-only and runs after the in-memory
        # identity is committed. None of it is permission to use current State.
        self._checkpoint_state_history_async(snapshot.league_state)
        return installed

    @trace_restore_stage("durable_context_restore")
    def restore_user(self, user_id: str) -> UserRuntimeContext:
        """Explicitly restore durable continuity without gating fresh foreground reads.

        The persistence read occurs outside the per-user lifecycle lock. A fresh
        Connect/team activation may therefore proceed concurrently; the loaded snapshot
        is installed only when the captured runtime generation is still current.
        """

        if not user_id.strip():
            raise ValueError("user_id cannot be blank")
        current = super().get(user_id)
        if current.league_state is not None or self._persistence is None:
            return current

        with self.lifecycle_operation(user_id):
            if user_id in self._restore_attempted:
                return super().get(user_id)
            captured_generation = self.league_generation(user_id)
            captured = super().get(user_id)
            if captured.league_state is not None:
                return captured

        started = monotonic()
        try:
            snapshot = restore_runtime_snapshot(self._persistence, user_id=user_id)
        except Exception as exc:
            _logger.warning(
                "FSFFL persistence restore failed user=%s error=%s",
                user_id,
                exc,
            )
            with self.lifecycle_operation(user_id):
                if (
                    self.league_generation(user_id) == captured_generation
                    and super().get(user_id).league_state is None
                ):
                    self._restore_attempted.add(user_id)
                return super().get(user_id)

        # Stream a bounded legacy corroboration outside the lifecycle lock. The
        # same compare-and-install guard below rejects any superseded snapshot.
        if snapshot is not None:
            from fsffl.state.closing_draft_order import corroborate_saved_close
            try:
                verified = corroborate_saved_close(snapshot.league_state, self._state_history)
                if verified is not snapshot.league_state:
                    snapshot = replace(snapshot, league_state=verified)
            except Exception:
                _logger.warning("Unable to verify archived Max PF. Leaving draft slots unconfirmed.")
        installed = self._install_restored_snapshot_if_current(
            user_id,
            snapshot=snapshot,
            captured_generation=captured_generation,
        )
        if snapshot is None or installed.league_state is None:
            return installed

        _logger.info(
            "FSFFL durable runtime restore timing user=%s elapsed=%.3fs installed=%s complete_bundle=%s",
            user_id,
            max(0.0, monotonic() - started),
            installed.league_state.state_id == snapshot.league_state.state_id,
            (
                snapshot.forecast_evidence is not None
                and snapshot.simulation_analytics is not None
                and snapshot.value_evidence is not None
            ),
        )

        # Compatibility migrations operate only after a successful explicit install.
        # They cannot overwrite a newer runtime identity because they mutate durable
        # continuity pointers, not the in-memory published context.
        if installed.league_state.state_id == snapshot.league_state.state_id:
            try:
                if snapshot.served_league_id is not None:
                    migrate_legacy_last_good_identity(
                        self._persistence,
                        user_id=user_id,
                        league_id=snapshot.served_league_id,
                    )
                migrate_state = (
                    snapshot.league_state
                    if snapshot.forecast_evidence is not None
                    and snapshot.value_evidence is not None
                    and (
                        snapshot.simulation_analytics is not None
                        or not snapshot.forecast_evidence.uncertainty_ready
                    )
                    else None
                )
                if migrate_state is not None:
                    persist_league_last_good_identity(
                        self._persistence,
                        user_id=user_id,
                        league_state=migrate_state,
                        selected_team_id=snapshot.selected_team_id,
                    )
            except Exception as exc:
                _logger.warning(
                    "FSFFL persistence restore migration failed user=%s error=%s",
                    user_id,
                    exc,
                )
        return installed

    def get(self, user_id: str) -> UserRuntimeContext:
        """Return only the in-memory published runtime context."""

        return super().get(user_id)

    def reset_in_memory_for_acceptance_restore(self, user_id: str) -> None:
        """Acceptance-only: forget process-local runtime so durable restore runs again.

        This never deletes or mutates persistence. Callers must first await any
        outstanding checkpoint for the isolated acceptance identity.
        """

        if not user_id.strip():
            raise ValueError("user_id cannot be blank")
        with self.lifecycle_operation(user_id):
            super().clear(user_id)
            self._restore_attempted.discard(user_id)
            self._last_good_guard_users.discard(user_id)
            self._forecast_replay_decisions.pop(user_id, None)

    def prepare_fresh_connect(self, user_id: str) -> None:
        """Declare that fresh provider State supersedes any in-flight cold restore."""

        with self.lifecycle_operation(user_id):
            self._restore_attempted.add(user_id)

    def durable_restore_pending(self, user_id: str) -> bool:
        """Return whether restored-session reads still await explicit startup recovery."""

        if self._persistence is None:
            return False
        with self.lifecycle_operation(user_id):
            return (
                user_id not in self._restore_attempted
                and super().get(user_id).league_state is None
            )

    def activate_league_state_for_connect(self, user_id: str, league_state):
        """Expose valid canonical State immediately; defer persistence enrichment.

        Hosted first-connect/switch must not wait for durable State checkpointing or
        persisted intelligence lookup before the league becomes usable. Per-user
        checkpoint ordering still preserves restart authority: an older published
        league identity is queued first when needed, followed by the new State-only
        runtime checkpoint. Final intelligence publication keeps its stricter durable
        commit contract.
        """

        with self.lifecycle_operation(user_id):
            current = super().get(user_id)
            previous_league_id = (
                current.league_state.league.league_id
                if current.league_state is not None
                else None
            )
            next_league_id = league_state.league.league_id

            if (
                self._persistence is not None
                and previous_league_id is not None
                and previous_league_id != next_league_id
                and current.league_state is not None
                and current.forecast_evidence is not None
                and current.value_evidence is not None
                and (
                    current.simulation_analytics is not None
                    or not current.forecast_evidence.uncertainty_ready
                )
            ):
                previous_context = current

                def persist_previous_identity() -> bool:
                    try:
                        persist_league_last_good_identity(
                            self._persistence,
                            user_id=user_id,
                            league_state=previous_context.league_state,
                            selected_team_id=previous_context.selected_team_id,
                        )
                        return True
                    except Exception as exc:
                        _logger.warning(
                            "FSFFL deferred league last-good migration failed user=%s league=%s error=%s",
                            user_id,
                            previous_league_id,
                            exc,
                        )
                        return False

                # The same single-thread per-user checkpoint queue orders this before
                # the new State checkpoint without blocking the Connect response.
                self._checkpoint_executor_for(user_id).submit(
                    persist_previous_identity
                )

            context = super().set_league_state(user_id, league_state)
            if previous_league_id != next_league_id:
                self._last_good_guard_users.discard(user_id)
            self._restore_attempted.add(user_id)
            self._checkpoint_async(user_id, context)
            return context

    def set_league_state(self, user_id: str, league_state):
        with self.lifecycle_operation(user_id):
            return self._set_league_state_under_lifecycle(user_id, league_state)

    @trace_restore_stage("state_activation")
    def _set_league_state_under_lifecycle(self, user_id: str, league_state):
        current = super().get(user_id)
        previous_league_id = (
            current.league_state.league.league_id
            if current.league_state is not None
            else None
        )

        # Before a cross-league switch, checkpoint the current terminal identity.
        # Existing served-last-good identities are already durable and need no heavy
        # in-memory object graph to be rewritten.
        if (
            self._persistence is not None
            and previous_league_id is not None
            and previous_league_id != league_state.league.league_id
            and current.league_state is not None
            and current.forecast_evidence is not None
            and current.value_evidence is not None
            and (
                current.simulation_analytics is not None
                or not current.forecast_evidence.uncertainty_ready
            )
        ):
            try:
                persist_league_last_good_identity(
                    self._persistence,
                    user_id=user_id,
                    league_state=current.league_state,
                    selected_team_id=current.selected_team_id,
                )
            except Exception as exc:
                _logger.warning(
                    "FSFFL league last-good migration failed user=%s league=%s error=%s",
                    user_id,
                    previous_league_id,
                    exc,
                )

        context = super().set_league_state(user_id, league_state)
        if previous_league_id != league_state.league.league_id:
            self._last_good_guard_users.discard(user_id)
        self._restore_attempted.add(user_id)

        # A cold explicit activation can reach this path before restore_user(). The
        # durable target-State session owns the managed-team identity; recover it
        # before evaluating any team-specific published/served generation. This is
        # deliberately exact-State only so a stale session can never steer a newer
        # canonical target.
        if self._persistence is not None and context.selected_team_id is None:
            try:
                durable_context = self._persistence.get_user_runtime_context(
                    user_id=user_id
                )
                valid_team_ids = {team.team_id for team in league_state.teams}
                if (
                    durable_context is not None
                    and durable_context.league_id == league_state.league.league_id
                    and durable_context.season == league_state.league.season
                    and durable_context.state_hash == league_state.state_id
                    and durable_context.selected_team_id in valid_team_ids
                ):
                    context = super().select_team(
                        user_id,
                        durable_context.selected_team_id,
                    )
            except Exception as exc:
                _logger.warning(
                    "FSFFL durable managed-team restore failed user=%s league=%s state=%s error=%s",
                    user_id,
                    league_state.league.league_id,
                    league_state.state_id,
                    exc,
                )

        # Reuse exact-State persisted authority first. If it is absent, restore
        # same-league last-good as presentation-only stale context.
        if self._persistence is not None:
            try:
                forecast, simulation, values, publication_generation_id = (
                    restore_published_state_bound_intelligence(
                        self._persistence,
                        user_id=user_id,
                        league_state=league_state,
                    )
                )
                manifest_generation_id, manifest_team_id = (
                    restore_published_generation_identity(
                        self._persistence,
                        user_id=user_id,
                        league_state=league_state,
                    )
                )
                if manifest_generation_id != publication_generation_id:
                    manifest_team_id = None
                if forecast is not None:
                    context = super().set_intelligence_bundle(
                        user_id,
                        league_state=league_state,
                        forecast_evidence=forecast,
                        simulation_analytics=simulation,
                        value_evidence=values,
                    )
                    selected_team_id = context.selected_team_id or manifest_team_id
                    bound_generation_id = (
                        publication_generation_id
                        if selected_team_id == manifest_team_id
                        else None
                    )
                    self._contexts[user_id] = replace(
                        context,
                        selected_team_id=selected_team_id,
                        publication_generation_id=bound_generation_id,
                        intelligence_reused=True,
                    )
                elif values is not None:
                    context = super().set_value_evidence(user_id, values)
                    selected_team_id = context.selected_team_id or manifest_team_id
                    bound_generation_id = (
                        publication_generation_id
                        if selected_team_id == manifest_team_id
                        else None
                    )
                    self._contexts[user_id] = replace(
                        context,
                        selected_team_id=selected_team_id,
                        publication_generation_id=bound_generation_id,
                        intelligence_reused=True,
                    )
                else:
                    last_good = restore_last_good_state_identity(
                        self._persistence,
                        user_id=user_id,
                        league_id=league_state.league.league_id,
                    )
                    if (
                        last_good is not None
                        and last_good[0].state_id != league_state.state_id
                    ):
                        last_good_state = last_good[0]
                        served_generation_id, served_team_id = (
                            restore_published_generation_identity(
                                self._persistence,
                                user_id=user_id,
                                league_state=last_good_state,
                            )
                        )
                        if served_team_id != context.selected_team_id:
                            served_generation_id = None
                        context = super().set_served_intelligence(
                            user_id,
                            ServedIntelligenceSnapshot(
                                league_id=last_good_state.league.league_id,
                                league_state_id=last_good_state.state_id,
                                as_of=last_good_state.as_of,
                                team_ids=tuple(
                                    sorted(team.team_id for team in last_good_state.teams)
                                ),
                                publication_generation_id=served_generation_id,
                            ),
                        )
            except Exception as exc:
                _logger.warning(
                    "FSFFL league intelligence restore failed user=%s league=%s state=%s error=%s",
                    user_id,
                    league_state.league.league_id,
                    league_state.state_id,
                    exc,
                )

        context = self._contexts.get(user_id, context)
        self._checkpoint_async(user_id, context)
        return context

    def _discover_prior_raw_forecast(
        self,
        user_id: str,
        *,
        target_state,
        exact_raw,
    ):
        """Find the newest *compatible* governed raw Forecast evidence for this league.

        Discovery is compatibility-aware while scanning. A newer raw artifact with
        materially different season/player identity may not suppress an older governed
        artifact that exactly matches the target raw-input fingerprint.
        """

        if self._persistence is None:
            return None, None, None, ["persistence_unavailable"]

        target_raw_fingerprint = raw_forecast_input_fingerprint(target_state)
        discovery_rejections: list[str] = []
        first_incompatible = None

        def consider(candidate_state, candidate_raw, source: str):
            nonlocal first_incompatible
            reasons = list(
                raw_forecast_compatibility_reasons(candidate_state, target_state)
            )
            candidate_fingerprint = raw_forecast_input_fingerprint(candidate_state)
            if not reasons and candidate_fingerprint == target_raw_fingerprint:
                return candidate_state, candidate_raw, source, list(discovery_rejections)

            if not reasons:
                reasons = ["raw_forecast_material_inputs_changed"]
            discovery_rejections.extend(
                f"{source}:{reason}" for reason in reasons
            )
            if first_incompatible is None:
                first_incompatible = (
                    candidate_state,
                    candidate_raw,
                    source,
                    list(discovery_rejections),
                )
            return None

        if exact_raw is not None:
            return target_state, exact_raw, "exact_state_raw", []
        discovery_rejections.append("exact_state_raw_unavailable")

        seen_state_ids: set[str] = {target_state.state_id}
        last_good = restore_last_good_state_identity(
            self._persistence,
            user_id=user_id,
            league_id=target_state.league.league_id,
        )
        if last_good is not None and last_good[0].state_id != target_state.state_id:
            prior_state, _selected = last_good
            seen_state_ids.add(prior_state.state_id)
            prior_raw = restore_state_bound_raw_forecast_evidence(
                self._persistence,
                league_state=prior_state,
            )
            if prior_raw is not None:
                accepted = consider(prior_state, prior_raw, "league_last_good")
                if accepted is not None:
                    return accepted
            else:
                discovery_rejections.append(
                    "league_last_good_raw_forecast_unavailable"
                )
        elif last_good is None:
            discovery_rejections.append("league_last_good_state_unavailable")

        if self._state_history is None:
            discovery_rejections.append("state_history_unavailable")
            if first_incompatible is not None:
                return first_incompatible
            return None, None, None, discovery_rejections

        recent_iterator = getattr(
            self._state_history, "iter_recent_at_or_before", None
        )
        recent_reader = getattr(self._state_history, "recent_at_or_before", None)
        if callable(recent_iterator):
            try:
                candidates = recent_iterator(
                    target_state.league.league_id,
                    target_state.as_of,
                    limit=32,
                )
            except Exception as exc:
                _logger.warning(
                    "FSFFL raw Forecast history discovery failed user=%s league=%s target_state=%s error=%s",
                    user_id,
                    target_state.league.league_id,
                    target_state.state_id,
                    exc,
                )
                discovery_rejections.append("state_history_lookup_failed")
                if first_incompatible is not None:
                    return first_incompatible
                return None, None, None, discovery_rejections
        elif callable(recent_reader):
            try:
                candidates = recent_reader(
                    target_state.league.league_id,
                    target_state.as_of,
                    limit=32,
                )
            except Exception as exc:
                _logger.warning(
                    "FSFFL raw Forecast history discovery failed user=%s league=%s target_state=%s error=%s",
                    user_id,
                    target_state.league.league_id,
                    target_state.state_id,
                    exc,
                )
                discovery_rejections.append("state_history_lookup_failed")
                if first_incompatible is not None:
                    return first_incompatible
                return None, None, None, discovery_rejections
        else:
            candidates = []
            cutoff = target_state.as_of
            for _ in range(32):
                try:
                    candidate = self._state_history.latest_at_or_before(
                        target_state.league.league_id,
                        cutoff,
                    )
                except Exception as exc:
                    _logger.warning(
                        "FSFFL raw Forecast history discovery failed user=%s league=%s target_state=%s error=%s",
                        user_id,
                        target_state.league.league_id,
                        target_state.state_id,
                        exc,
                    )
                    discovery_rejections.append("state_history_lookup_failed")
                    if first_incompatible is not None:
                        return first_incompatible
                    return None, None, None, discovery_rejections
                if candidate is None:
                    break
                candidates.append(candidate)
                cutoff = candidate.as_of - timedelta(microseconds=1)

        try:
            for candidate in candidates:
                if candidate.state_id in seen_state_ids:
                    del candidate
                    continue
                seen_state_ids.add(candidate.state_id)

                # State compatibility is cheap to check and does not require
                # deserializing the large raw Forecast artifact. Keep only the
                # first available incompatible artifact as the existing replay
                # fallback; later incompatible States cannot improve that
                # fallback and are never candidates for exact-compatible reuse.
                candidate_reasons = raw_forecast_compatibility_reasons(
                    candidate, target_state
                )
                candidate_fingerprint = raw_forecast_input_fingerprint(candidate)
                candidate_compatible = (
                    not candidate_reasons
                    and candidate_fingerprint == target_raw_fingerprint
                )
                if not candidate_compatible and first_incompatible is not None:
                    del candidate
                    continue

                candidate_raw = restore_state_bound_raw_forecast_evidence(
                    self._persistence,
                    league_state=candidate,
                )
                if candidate_raw is None:
                    del candidate
                    continue
                accepted = consider(candidate, candidate_raw, "state_history")
                if accepted is not None:
                    return accepted
                # Incompatible fallback is retained deliberately by consider().
                # Release the scan-local decoded State before requesting the next
                # historical payload.
                del candidate
        except Exception as exc:
            _logger.warning(
                "FSFFL raw Forecast history discovery failed user=%s league=%s target_state=%s error=%s",
                user_id,
                target_state.league.league_id,
                target_state.state_id,
                exc,
            )
            discovery_rejections.append("state_history_lookup_failed")
            if first_incompatible is not None:
                return first_incompatible
            return None, None, None, discovery_rejections

        discovery_rejections.append("state_history_compatible_raw_forecast_unavailable")
        if first_incompatible is not None:
            return first_incompatible
        return None, None, None, discovery_rejections

    @trace_restore_stage("exact_state_intelligence_restore")
    def restore_exact_state_intelligence(self, user_id: str) -> UserRuntimeContext:
        """Reuse exact-State authority, then replay compatible raw Forecast truth."""

        with self.lifecycle_operation(user_id):
            return self._restore_exact_state_intelligence_under_lifecycle(user_id)

    def _restore_exact_state_intelligence_under_lifecycle(
        self,
        user_id: str,
    ) -> UserRuntimeContext:
        """Restore/replay while the caller owns this user's lifecycle identity."""

        require_working_generation = self.working_generation_active(user_id)
        current = self.working_context(user_id)
        if self._persistence is None or current.league_state is None:
            return current
        target_state = current.league_state

        with sample_rss_phase("forecast.restore_exact_state_artifacts"):
            forecast, simulation, values, exact_raw = restore_refresh_inputs(
                self._persistence,
                league_state=target_state,
            )
        if forecast is not None:
            restored = super().set_intelligence_bundle(
                user_id,
                league_state=target_state,
                forecast_evidence=forecast,
                simulation_analytics=simulation,
                value_evidence=values,
                require_working_generation=require_working_generation,
            )
            reused = replace(restored, intelligence_reused=True)
            self._store_mutation_context(user_id, reused)
            self._record_forecast_replay_decision(
                user_id,
                league_state=target_state,
                decision={
                    "selection": "exact_state_reuse",
                    "raw_compatibility": "exact_state",
                    "reason": "exact_state_forecast_artifact_available",
                    "rejection_components": [],
                    "prior_state_id": target_state.state_id,
                    "prior_evidence_model_version": forecast.model_version,
                    "prior_evidence_basis": forecast.evidence_basis,
                    "prior_successful_source_ids": list(forecast.successful_source_ids),
                    "prior_raw_observation_count": len(forecast.raw_forecasts),
                    "raw_prior_fingerprint": raw_forecast_input_fingerprint(target_state),
                    "raw_target_fingerprint": raw_forecast_input_fingerprint(target_state),
                    "downstream_rebuild_components": [],
                    "fresh_acquisition_required": False,
                    "served_last_good_available": bool(current.served_intelligence),
                },
            )
            return reused

        with sample_rss_phase("forecast.raw_replay_history_discovery"):
            (
                prior_state,
                prior_forecast,
                prior_state_identity_source,
                discovery_rejections,
            ) = self._discover_prior_raw_forecast(
                user_id,
                target_state=target_state,
                exact_raw=exact_raw,
            )
        if prior_state is None or prior_forecast is None:
            self._record_forecast_replay_decision(
                user_id,
                league_state=target_state,
                decision={
                    "selection": "fresh_acquisition",
                    "raw_compatibility": "not_evaluated",
                    "reason": "prior_governed_raw_forecast_artifact_unavailable",
                    "rejection_components": discovery_rejections,
                    "prior_state_id": None,
                    "prior_state_identity_source": None,
                    "downstream_rebuild_components": [
                        "league_scoring",
                        "fantasy_regular_season",
                        "state_supplements",
                        "simulation",
                        "value",
                    ],
                    "fresh_acquisition_required": True,
                    "served_last_good_available": bool(current.served_intelligence),
                },
            )
            return current

        log_object_graph(
            "forecast.raw_replay.prior_materializations",
            prior_state=prior_state,
            prior_forecast=prior_forecast,
            combined=(prior_state, prior_forecast),
        )

        with sample_rss_phase("forecast.raw_replay_compatibility"):
            rejection_components = list(
                raw_forecast_compatibility_reasons(prior_state, target_state)
            )
            prior_raw_fingerprint = raw_forecast_input_fingerprint(prior_state)
            target_raw_fingerprint = raw_forecast_input_fingerprint(target_state)
        if rejection_components or prior_raw_fingerprint != target_raw_fingerprint:
            if not rejection_components:
                rejection_components = ["raw_forecast_material_inputs_changed"]
            self._record_forecast_replay_decision(
                user_id,
                league_state=target_state,
                decision={
                    "selection": "fresh_acquisition",
                    "raw_compatibility": "incompatible",
                    "reason": "raw_forecast_material_inputs_changed",
                    "rejection_components": rejection_components,
                    "prior_state_id": prior_state.state_id,
                    "prior_state_identity_source": prior_state_identity_source,
                    "prior_evidence_model_version": prior_forecast.model_version,
                    "prior_evidence_basis": prior_forecast.evidence_basis,
                    "prior_successful_source_ids": list(prior_forecast.successful_source_ids),
                    "prior_raw_observation_count": len(prior_forecast.raw_forecasts),
                    "raw_prior_fingerprint": prior_raw_fingerprint,
                    "raw_target_fingerprint": target_raw_fingerprint,
                    "downstream_rebuild_components": [
                        "raw_provider_ensemble",
                        "league_scoring",
                        "fantasy_regular_season",
                        "state_supplements",
                        "simulation",
                        "value",
                    ],
                    "fresh_acquisition_required": True,
                    "served_last_good_available": bool(current.served_intelligence),
                },
            )
            return current

        try:
            with sample_rss_phase("forecast.raw_replay_scoring_and_supplement"):
                replayed = replay_live_forecast_evidence_for_state(
                    target_state,
                    prior_forecast,
                )
            log_object_graph(
                "forecast.raw_replay.completed_materializations",
                prior_state=prior_state,
                prior_forecast=prior_forecast,
                replayed=replayed,
                combined=(prior_state, prior_forecast, replayed),
            )
        except Exception as exc:
            self._record_forecast_replay_decision(
                user_id,
                league_state=target_state,
                decision={
                    "selection": "fresh_acquisition",
                    "raw_compatibility": "compatible",
                    "reason": f"downstream_replay_failed:{type(exc).__name__}",
                    "rejection_components": ["downstream_replay_runtime_failure"],
                    "prior_state_id": prior_state.state_id,
                    "prior_state_identity_source": prior_state_identity_source,
                    "prior_evidence_model_version": prior_forecast.model_version,
                    "prior_evidence_basis": prior_forecast.evidence_basis,
                    "prior_successful_source_ids": list(prior_forecast.successful_source_ids),
                    "prior_raw_observation_count": len(prior_forecast.raw_forecasts),
                    "raw_prior_fingerprint": prior_raw_fingerprint,
                    "raw_target_fingerprint": target_raw_fingerprint,
                    "downstream_rebuild_components": [
                        "league_scoring",
                        "fantasy_regular_season",
                        "state_supplements",
                        "simulation",
                        "value",
                    ],
                    "fresh_acquisition_required": True,
                    "served_last_good_available": bool(current.served_intelligence),
                    "error": str(exc),
                },
            )
            return current

        with sample_rss_phase("forecast.raw_replay_attach_to_working_generation"):
            restored = super().set_forecast_evidence(
                user_id,
                replayed,
                refreshed_league_state=target_state,
                require_working_generation=require_working_generation,
            )
        reused = replace(restored, intelligence_reused=True)
        self._store_mutation_context(user_id, reused)
        if not self.working_generation_active(user_id):
            self._checkpoint_async(user_id, reused)
        self._record_forecast_replay_decision(
            user_id,
            league_state=target_state,
            decision={
                "selection": "raw_replay",
                "raw_compatibility": "compatible",
                "reason": "governed_raw_provider_ensemble_replayed",
                "rejection_components": [],
                "prior_state_id": prior_state.state_id,
                "prior_state_identity_source": prior_state_identity_source,
                "prior_evidence_model_version": prior_forecast.model_version,
                "prior_evidence_basis": prior_forecast.evidence_basis,
                "prior_successful_source_ids": list(prior_forecast.successful_source_ids),
                "prior_raw_observation_count": len(prior_forecast.raw_forecasts),
                "raw_prior_fingerprint": prior_raw_fingerprint,
                "raw_target_fingerprint": target_raw_fingerprint,
                "downstream_rebuild_components": [
                    "league_scoring",
                    "fantasy_regular_season",
                    "state_supplements",
                    "simulation",
                    "value",
                ],
                "fresh_acquisition_required": False,
                "served_last_good_available": bool(current.served_intelligence),
                "replayed_successful_source_ids": list(replayed.successful_source_ids),
                "simulation_authority_blockers": list(
                    replayed.runtime_result.simulation_authority_blockers
                ),
            },
        )
        return reused

    def set_forecast_evidence(
        self,
        user_id: str,
        evidence,
        *,
        refreshed_league_state=None,
        require_working_generation: bool = False,
    ):
        with self.lifecycle_operation(user_id):
            context = super().set_forecast_evidence(
                user_id,
                evidence,
                refreshed_league_state=refreshed_league_state,
                require_working_generation=require_working_generation,
            )
            if not self.working_generation_active(user_id):
                self._checkpoint_async(user_id, context)
            return context

    def set_simulation_analytics(
        self,
        user_id: str,
        result,
        *,
        require_working_generation: bool = False,
    ):
        with self.lifecycle_operation(user_id):
            context = super().set_simulation_analytics(
                user_id,
                result,
                require_working_generation=require_working_generation,
            )
            if not self.working_generation_active(user_id):
                self._checkpoint_async(user_id, context)
            return context

    def set_value_evidence(
        self,
        user_id: str,
        result,
        *,
        require_working_generation: bool = False,
    ):
        with self.lifecycle_operation(user_id):
            context = super().set_value_evidence(
                user_id,
                result,
                require_working_generation=require_working_generation,
            )
            if (
                context.league_state is not None
                and context.league_state.state_id == result.league_state_id
                and all(
                    item is not None
                    for item in (
                        context.forecast_evidence,
                        context.simulation_analytics,
                        context.value_evidence,
                    )
                )
            ):
                self._last_good_guard_users.discard(user_id)
            if not self.working_generation_active(user_id):
                self._checkpoint_async(user_id, context)
            return context

    def set_intelligence_bundle(
        self,
        user_id: str,
        *,
        league_state,
        forecast_evidence,
        simulation_analytics,
        value_evidence,
        require_working_generation: bool = False,
    ):
        with self.lifecycle_operation(user_id):
            context = super().set_intelligence_bundle(
                user_id,
                league_state=league_state,
                forecast_evidence=forecast_evidence,
                simulation_analytics=simulation_analytics,
                value_evidence=value_evidence,
                require_working_generation=require_working_generation,
            )
            if (
                context.league_state is not None
                and context.league_state.state_id == league_state.state_id
                and all(
                    item is not None
                    for item in (
                        context.forecast_evidence,
                        context.simulation_analytics,
                        context.value_evidence,
                    )
                )
            ):
                self._last_good_guard_users.discard(user_id)
            if not self.working_generation_active(user_id):
                self._checkpoint_async(user_id, context)
            return context

    def checkpoint_working_generation(self, user_id: str) -> bool:
        """Durably checkpoint replacement artifacts without moving publication authority."""

        context = self.working_context(user_id)
        if context.league_state is None:
            return False
        if self._persistence is None:
            return True
        # Drain any older serialized checkpoint before writing working artifacts
        # synchronously, so an earlier State-only write cannot race after publication.
        if not self.wait_for_checkpoint(user_id, timeout=180.0):
            return False
        try:
            published = super().get(user_id)
            if (
                published.league_state is not None
                and published.forecast_evidence is not None
                and published.value_evidence is not None
                and (
                    published.simulation_analytics is not None
                    or not published.forecast_evidence.uncertainty_ready
                )
            ):
                # Upgrade/bootstrap guard: establish exact restart authority before
                # newer same-State working artifacts enter the reusable cache.
                #
                # Critical invariant: checkpointing a working generation must never
                # mutate the in-memory published league/team/generation identity that
                # seeded its atomic publication guard. A managed-team switch
                # intentionally clears publication_generation_id until team-specific
                # presentation is rebuilt. Rebinding a bootstrap generation here
                # would make this same reconciliation invalidate itself at final swap.
                durable_generation_id, durable_team_id = (
                    restore_published_generation_identity(
                        self._persistence,
                        user_id=user_id,
                        league_state=published.league_state,
                    )
                )
                team_specific_generation_valid = bool(
                    durable_generation_id
                    and durable_team_id == published.selected_team_id
                )
                team_specific_generation_stale = bool(
                    published.publication_generation_id is None
                    and durable_generation_id
                    and durable_team_id != published.selected_team_id
                )
                generation_id = (
                    published.publication_generation_id
                    or (
                        durable_generation_id
                        if team_specific_generation_valid
                        else f"bootstrap:{published.league_state.state_id}"
                    )
                )
                # A matching committed generation already has durable artifacts.
                # Protect its fallback State before replacing the shared snapshot
                # without republishing old Market, Simulation or presentation.
                pointer = None
                if (team_specific_generation_valid
                        and durable_generation_id == published.publication_generation_id):
                    pointer = self._persistence.get_user_runtime_context(user_id=user_id)
                if (pointer is not None and pointer.user_id == user_id
                        and pointer.league_id == published.league_state.league.league_id
                        and pointer.season == published.league_state.league.season
                        and pointer.state_hash == published.league_state.state_id
                        and pointer.selected_team_id == published.selected_team_id):
                    persist_league_last_good_identity(
                        self._persistence, user_id=user_id, league_state=published.league_state,
                        selected_team_id=published.selected_team_id,
                    )
                elif not team_specific_generation_stale:
                    persist_runtime_snapshot(
                        self._persistence,
                        user_id=user_id,
                        league_state=published.league_state,
                        selected_team_id=published.selected_team_id,
                        forecast_evidence=published.forecast_evidence,
                        simulation_analytics=published.simulation_analytics,
                        value_evidence=published.value_evidence,
                        publish_context=True,
                        publication_generation_id=generation_id,
                    )
                else:
                    _logger.info(
                        "FSFFL working checkpoint preserves prior team publication "
                        "user=%s state=%s selected_team=%s durable_team=%s "
                        "durable_generation=%s",
                        user_id,
                        published.league_state.state_id,
                        published.selected_team_id,
                        durable_team_id,
                        durable_generation_id,
                    )
            persisted_keys = persist_runtime_snapshot(
                self._persistence,
                user_id=user_id,
                league_state=context.league_state,
                selected_team_id=context.selected_team_id,
                forecast_evidence=context.forecast_evidence,
                simulation_analytics=context.simulation_analytics,
                value_evidence=context.value_evidence,
                publish_context=False,
            )
            self._remember_keys(user_id, context, persisted_keys)
            self._persist_state_history(context.league_state)
            _logger.info(
                "FSFFL working generation artifacts checkpointed user=%s state=%s",
                user_id,
                context.league_state.state_id,
            )
            return True
        except Exception as exc:
            _logger.warning(
                "FSFFL working generation checkpoint failed user=%s error=%s",
                user_id,
                exc,
            )
            return False

    def publish_working_generation(
        self,
        user_id: str,
        *,
        publication_generation_id: str,
    ):
        def durable_commit(working: UserRuntimeContext) -> None:
            if self._persistence is None:
                return
            # This callback executes inside the runtime publication lock after
            # league/team/generation identity validation and before the in-memory
            # swap. select_team/set_league_state therefore cannot advance identity
            # during the durable manifest+pointer commit.
            persist_runtime_snapshot(
                self._persistence,
                user_id=user_id,
                league_state=working.league_state,
                selected_team_id=working.selected_team_id,
                forecast_evidence=working.forecast_evidence,
                simulation_analytics=working.simulation_analytics,
                value_evidence=working.value_evidence,
                publish_context=True,
                publication_generation_id=publication_generation_id,
                reusable_artifact_keys=self._reusable_keys(user_id, working),
            )
            self._persist_state_history(working.league_state)

        context = super().publish_working_generation(
            user_id,
            publication_generation_id=publication_generation_id,
            durable_commit=durable_commit,
        )
        self._last_good_guard_users.discard(user_id)
        return context

    def bind_publication_generation_id(
        self,
        user_id: str,
        publication_generation_id: str,
    ):
        with self.lifecycle_operation(user_id):
            return self._bind_publication_generation_id_under_lifecycle(
                user_id,
                publication_generation_id,
            )

    def _bind_publication_generation_id_under_lifecycle(
        self,
        user_id: str,
        publication_generation_id: str,
    ):
        context = super().bind_publication_generation_id(
            user_id,
            publication_generation_id,
        )
        forecast = context.forecast_evidence
        values = context.value_evidence
        simulation = context.simulation_analytics
        if (
            self._persistence is not None
            and context.league_state is not None
            and forecast is not None
            and values is not None
            and (
                simulation is not None
                or not forecast.uncertainty_ready
            )
        ):
            persist_runtime_snapshot(
                self._persistence,
                user_id=user_id,
                league_state=context.league_state,
                selected_team_id=context.selected_team_id,
                forecast_evidence=forecast,
                simulation_analytics=simulation,
                value_evidence=values,
                publish_context=True,
                publication_generation_id=publication_generation_id,
            )
        return context

    def select_team(self, user_id: str, team_id: str):
        with self.lifecycle_operation(user_id):
            context = super().select_team(user_id, team_id)
            self._checkpoint_managed_team_async(user_id, context)
            return context
