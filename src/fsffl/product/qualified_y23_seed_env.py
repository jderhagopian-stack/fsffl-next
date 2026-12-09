"""One-shot private-beta intake over an existing secret environment channel.

No request enters this path. The admitted working-generation owner loads a
small, already qualified normalized bundle, seals it to the actual canonical
State and retains the ordinary incumbent if the capsule cannot be used.
"""
from __future__ import annotations

import base64
from dataclasses import asdict
from datetime import datetime, timedelta
import gzip
import hashlib
import hmac
from io import BytesIO
import json
import os

from fsffl.forecast.nflverse_weekly_workload import HEX64, Workload, WorkloadCapture
from fsffl.persistence.contracts import ArtifactKey, ReusableArtifactRecord, canonical_fingerprint, utc_now

from .qualified_y23_continuity import QualifiedY23Receipt, enabled
from .qualified_y23_provider import (
    AnnualAnchor, QualifiedIdentity, QualifiedProviderInputs, offense_scoring_policy,
    publish_prequalified_y23_input,
)

CAPSULE_ENV = "FSFFL_Y23_SEED_ENVELOPE_B64"
CAPSULE_SHA_ENV = "FSFFL_Y23_SEED_ENVELOPE_SHA256"
CAPSULE_VERSION = "fsffl-y23-normalized-private-seed-v1"
_MAX_ENCODED = 48 * 1024
_MAX_RAW = 384 * 1024


def roster_fingerprint(state) -> str:
    """Exact current roster membership, intentionally excluding lineup/bench slot."""
    ownership = tuple(sorted((t.team_id, tuple(sorted(e.player_id for e in t.roster)))
                             for t in state.team_states))
    return canonical_fingerprint(ownership)


def build_seed_capsule(
    material: QualifiedProviderInputs, *, authorized_scope: dict, source_decision_sha256: str,
) -> tuple[str, str]:
    """Return secret envelope and SHA for a fully prequalified private operator."""
    expected = {"owner_fingerprint", "league_id", "expected_state_id", "binding_policy",
                "roster_fingerprint", "scoring_sha256", "expires_at"}
    if set(authorized_scope) != expected or not HEX64.fullmatch(source_decision_sha256):
        raise ValueError("private capsule lacks an exact approved scope")
    if any(not HEX64.fullmatch(authorized_scope[key]) for key in
           ("owner_fingerprint", "roster_fingerprint", "scoring_sha256")):
        raise ValueError("invalid private capsule scope fingerprint")
    if not authorized_scope["league_id"] or any(
        len(authorized_scope[key]) > 160 for key in ("league_id", "expected_state_id")
        if authorized_scope[key] is not None
    ):
        raise ValueError("invalid private capsule League/State scope")
    policy, exact = authorized_scope["binding_policy"], authorized_scope["expected_state_id"]
    if not ((policy == "exact_state" and isinstance(exact, str) and bool(exact))
            or (policy == "first_compatible_owned_state" and exact is None)):
        raise ValueError("private capsule must explicitly bind exact or first compatible State")
    expires = datetime.fromisoformat(authorized_scope["expires_at"])
    if expires.tzinfo is None or not utc_now() < expires <= utc_now() + timedelta(days=2):
        raise ValueError("expired or oversized private capsule time window")
    capture = material.workload
    # Strip weekly observations for identities for which this capsule supplies
    # no admitted anchors. Game/count receipts refer to the original QA span.
    keys = {(i.gsis_id, i.position) for i in material.anchors}
    payload = {
        "version": CAPSULE_VERSION, "scope": authorized_scope,
        "source_decision_sha256": source_decision_sha256,
        "receipt": material.receipt.dump(),
        "workload": {**asdict(capture), "players": [
            asdict(x) for x in capture.players if (x.gsis_id, x.position) in keys
        ]},
        "identities": [asdict(row) for row in material.identities],
        "anchors": [asdict(row) for row in material.anchors],
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    zipped = gzip.compress(raw, mtime=0)
    b64 = base64.b64encode(zipped).decode("ascii")
    if len(raw) > _MAX_RAW or len(b64) > _MAX_ENCODED:
        raise ValueError("private capsule exceeds transport limits")
    return b64, hashlib.sha256(zipped).hexdigest()


def _open_capsule(value: str, checksum: str) -> dict:
    if len(value) > _MAX_ENCODED or not HEX64.fullmatch(checksum):
        raise ValueError("private capsule is oversized or has no exact SHA")
    try:
        compressed = base64.b64decode(value, validate=True)
        if not hmac.compare_digest(hashlib.sha256(compressed).hexdigest(), checksum):
            raise ValueError("private capsule SHA mismatch")
        with gzip.GzipFile(fileobj=BytesIO(compressed)) as stream:
            raw = stream.read(_MAX_RAW + 1)
    except (OSError, EOFError) as exc:
        raise ValueError("invalid private capsule compression") from exc
    if len(raw) > _MAX_RAW:
        raise ValueError("private capsule exceeds bounded normalized payload")
    return json.loads(raw)


def _eligible_capsule(user_id, state):
    """Read only the bounded secret capsule and verify its exact candidate scope."""
    if not enabled(user_id):
        return None
    if state is None:
        return None
    value, checksum = os.getenv(CAPSULE_ENV), os.getenv(CAPSULE_SHA_ENV)
    if not value or not checksum:
        return None
    payload = _open_capsule(value, checksum)
    if payload.get("version") != CAPSULE_VERSION or not HEX64.fullmatch(payload["source_decision_sha256"]):
        raise ValueError("unqualified private capsule version or source decision")
    scope = payload["scope"]
    binding_policy = scope.get("binding_policy")
    expected = scope.get("expected_state_id")
    if not ((binding_policy == "exact_state" and expected == state.state_id)
            or (binding_policy == "first_compatible_owned_state" and expected is None)):
        return None
    rules_sha, _ = offense_scoring_policy(state.league.rules)
    expires = datetime.fromisoformat(scope["expires_at"])
    if (expires.tzinfo is None or not utc_now() < expires <= utc_now() + timedelta(days=2)
            or scope["owner_fingerprint"] != canonical_fingerprint(user_id)
            or scope["league_id"] != state.league.league_id
            or scope["roster_fingerprint"] != roster_fingerprint(state)
            or scope["scoring_sha256"] != rules_sha):
        return None
    receipt = QualifiedY23Receipt.from_payload(payload["receipt"])
    raw = payload["workload"]
    if (receipt.captured_at > state.as_of or len(raw["players"]) > 2000
            or len(payload["identities"]) > 2000 or len(payload["anchors"]) > 4000
            or raw["season"] != state.league.season
            or raw["completed_week"] != state.completed_through_week
            or rules_sha != receipt.scoring_sha256):
        return None
    return payload, receipt, checksum


def _seed_marker(user_id, state, checksum):
    return ArtifactKey(
        "fsffl_y23_private_seed_redemption", "user_league",
        canonical_fingerprint(user_id, state.league.league_id),
        checksum, CAPSULE_VERSION,
    )


def compatible_seed_pending(persistence, runtime, state) -> bool:
    """Explicit-refresh preflight. Never stages, infers, or writes."""
    if persistence is None:
        return False
    try:
        eligible = _eligible_capsule(runtime.user_id, state)
        if eligible is None:
            return False
        _, _, checksum = eligible
        marker = persistence.get_reusable_artifact(_seed_marker(runtime.user_id, state, checksum))
        if marker is not None and marker.payload.get("league_state_id") != state.state_id:
            return False
        if runtime.league_state is not None and runtime.league_state.state_id == state.state_id:
            from .qualified_y23_continuity import read_exact_owned_y23
            if read_exact_owned_y23(persistence, runtime) is not None:
                return False
        return True
    except Exception:
        # Invalid credentials, evidence, or temporary persistence errors may
        # not force an otherwise unnecessary rebuild or affect incumbent use.
        return False


def stage_seed_capsule_from_env(persistence, runtime, *, owns_state) -> QualifiedProviderInputs | None:
    """Consume only from the admitted working-generation owner, never request reads."""
    if persistence is None or not enabled(runtime.user_id) or not owns_state(runtime):
        return None
    state = runtime.league_state
    eligible = _eligible_capsule(runtime.user_id, state)
    if eligible is None:
        return None
    payload, receipt, checksum = eligible
    raw = payload["workload"]
    marker = _seed_marker(runtime.user_id, state, checksum)
    used = persistence.get_reusable_artifact(marker)
    if used is not None and used.payload.get("league_state_id") != state.state_id:
        return None
    material = QualifiedProviderInputs(
        workload=WorkloadCapture(**{**raw, "players": tuple(Workload(**w) for w in raw["players"])}),
        receipt=receipt,
        identities=tuple(QualifiedIdentity(**r) for r in payload["identities"]),
        anchors=tuple(AnnualAnchor(**r) for r in payload["anchors"]),
    )
    committed = publish_prequalified_y23_input(persistence, runtime, material, owns_state=owns_state)
    if not committed:
        return None
    if used is None:
        persistence.put_artifact(ReusableArtifactRecord(
            key=marker, computed_at=utc_now(), payload={
                "league_state_id": state.state_id,
                "source_decision_sha256": payload["source_decision_sha256"],
            },
        ))
    return material
