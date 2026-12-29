"""Owner-bound transport for a qualified annual Forecast successor.

No player rows travel in source control. Send only new identities and anchors.
A later week requires the full normalized workload. Read the earlier approved
inputs through their existing publication locator. Retain receipts privately.
"""
from dataclasses import asdict, replace
from datetime import datetime, timedelta
import base64
import gzip
import hashlib
import hmac
from io import BytesIO
import json
import os

from fsffl.forecast.nflverse_weekly_workload import HEX64, Workload, WorkloadCapture
from fsffl.persistence.contracts import canonical_fingerprint, utc_now

from .qualified_y23_continuity import enabled
from .qualified_y23_expansion import prepare_qualified_coverage_expansion, prepare_qualified_weekly_successor
from .qualified_y23_provider import AnnualAnchor, QualifiedIdentity, offense_scoring_policy

DELTA_ENV = "FSFFL_Y23_COVERAGE_DELTA_B64"
DELTA_SHA_ENV = "FSFFL_Y23_COVERAGE_DELTA_SHA256"
VERSION = "fsffl-y23-additive-coverage-delta-v1"
WEEK_VERSION = "fsffl-y23-completed-week-v1"
_MAX_ENCODED = 48 * 1024
_MAX_RAW = 384 * 1024
_SCOPE_FIELDS = frozenset(("owner_fingerprint", "league_id", "state_id",
                            "season", "completed_week", "scoring_sha256",
                            "prior_forecast_fingerprint", "expires_at"))
_BODY_FIELDS = frozenset(("version", "scope", "source_decision_sha256", "parent_receipt",
                           "capture", "identities", "anchors", "observed_at", "later_archive"))
_ARCHIVE_FIELDS = frozenset(("legacy_generation", "surface_hash", "storage", "dependency", "input", "runtime_key"))
_CAPTURE_FIELDS = frozenset(("season", "completed_week", "asset_sha256",
                              "final_games_receipt_sha256", "game_count",
                              "player_week_rows", "players"))


def _validate_scope(scope):
    if set(scope) != _SCOPE_FIELDS:
        raise ValueError("Coverage capsule must declare exact owner, State and publication scope")
    for name in ("owner_fingerprint", "scoring_sha256", "prior_forecast_fingerprint"):
        if not isinstance(scope[name], str) or not HEX64.fullmatch(scope[name]):
            raise ValueError("Coverage scope requires exact fingerprint bindings")
    for name in ("league_id", "state_id"):
        if not isinstance(scope[name], str) or not scope[name].strip() or len(scope[name]) > 160:
            raise ValueError("Invalid coverage league or State")
    if (type(scope["season"]) is not int or scope["season"] != 2026
            or type(scope["completed_week"]) is not int
            or not 1 <= scope["completed_week"] <= 18):
        raise ValueError("Invalid coverage season or completed week")
    until = datetime.fromisoformat(scope["expires_at"])
    if until.tzinfo is None or until.utcoffset() is None:
        raise ValueError("Coverage capsule expiry must have a timezone")
    return until


def _validate_archive(archive):
    if archive is not None and (
        not isinstance(archive, dict) or set(archive) != _ARCHIVE_FIELDS
        or any(not isinstance(value, str) or not HEX64.fullmatch(value)
               for value in archive.values())
    ):
        raise ValueError("Coverage archive requires exact prior publication proofs")


def build_coverage_capsule(
    parent, observed: WorkloadCapture, new_identities, new_anchors, *,
    verified_observed_at, authorized_scope, source_decision_sha256, later_archive=None,
):
    """Operator only: validate the whole qualified capture before trimming it."""
    _validate_archive(later_archive)
    until = _validate_scope(authorized_scope)
    now = utc_now()
    if not now < until <= now + timedelta(days=2):
        raise ValueError("Coverage capsule expiry is outside its bounded window")
    if not HEX64.fullmatch(source_decision_sha256):
        raise ValueError("Coverage data is missing its verified source decision")
    if ((authorized_scope["season"], authorized_scope["completed_week"],
         authorized_scope["scoring_sha256"]) !=
            (observed.season, observed.completed_week, parent.receipt.scoring_sha256)):
        raise ValueError("Coverage capsule scope and football coordinate disagree")
    if verified_observed_at > now:
        raise ValueError("Future-dated coverage observation")
    advance = observed.completed_week != parent.workload.completed_week
    prepare = prepare_qualified_weekly_successor if advance else prepare_qualified_coverage_expansion
    verified = prepare(
        parent, observed, new_identities, new_anchors, verified_observed_at=verified_observed_at,
    )
    content = _relative_body(parent, verified, {
        "scope": authorized_scope, "source_decision_sha256": source_decision_sha256,
        "observed_at": verified_observed_at.isoformat(), "later_archive": later_archive,
    })
    return _encode(content)


def _encode(content):
    raw = json.dumps(content, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    compressed = gzip.compress(raw, mtime=0)
    envelope = base64.b64encode(compressed).decode("ascii")
    if len(raw) > _MAX_RAW or len(envelope) > _MAX_ENCODED:
        raise ValueError("Coverage capsule exceeds bounded transport")
    return envelope, hashlib.sha256(compressed).hexdigest()


def _relative_body(base, material, metadata):
    """Store each locator relative to the original intake, never a recursive chain."""
    known = {i.gsis_id for i in base.identities}
    advance = material.workload.completed_week > base.workload.completed_week
    capture = material.workload
    if not advance:
        capture = replace(capture, players=tuple(w for w in capture.players if w.gsis_id not in known))
    return {
        **metadata, "version": WEEK_VERSION if advance else VERSION,
        "parent_receipt": canonical_fingerprint(base.receipt.dump()),
        "capture": {**asdict(capture), "players": [asdict(w) for w in capture.players]},
        "identities": [asdict(i) for i in material.identities if i.gsis_id not in known],
        "anchors": [asdict(a) for a in material.anchors if a.gsis_id not in known],
    }


def _decode(value, checksum):
    if len(value) > _MAX_ENCODED or not HEX64.fullmatch(checksum):
        raise ValueError("Invalid coverage transport digest or size")
    try:
        compressed = base64.b64decode(value, validate=True)
        if not hmac.compare_digest(hashlib.sha256(compressed).hexdigest(), checksum):
            raise ValueError("Coverage capsule digest mismatch")
        with gzip.GzipFile(fileobj=BytesIO(compressed)) as stream:
            raw = stream.read(_MAX_RAW + 1)
    except (OSError, EOFError) as exc:
        raise ValueError("Invalid coverage transport compression") from exc
    if len(raw) > _MAX_RAW:
        raise ValueError("Coverage capsule exceeds bounded decoded size")
    body = json.loads(raw)
    if (not isinstance(body, dict) or set(body) not in (_BODY_FIELDS, _BODY_FIELDS | {"value_inputs"})
            or body["version"] not in (VERSION, WEEK_VERSION)
            or not HEX64.fullmatch(body["source_decision_sha256"])
            or not HEX64.fullmatch(body["parent_receipt"])):
        raise ValueError("Unqualified coverage capsule")
    _validate_scope(body["scope"])
    _validate_archive(body["later_archive"])
    if "value_inputs" in body:
        from .qualified_y23_value_inputs import validate_handoff

        validate_handoff(body)
    if (set(body["capture"]) != _CAPTURE_FIELDS
            or not all(isinstance(x, list) for x in (
                body["capture"]["players"], body["identities"], body["anchors"],
            ))
            or len(body["identities"]) > 2000
            or not 1 <= len(body["capture"]["players"]) <= 2000
            or (body["version"] == VERSION and len(body["capture"]["players"]) != len(body["identities"]))
            or len(body["anchors"]) != len(body["identities"]) * 2):
        raise ValueError("Invalid coverage delta population")
    return body


def read_coverage_capsule(runtime, prior_published_fingerprint):
    """Initial admission only. Durable replay never requires the launch secrets."""
    if runtime.league_state is None or not prior_published_fingerprint or not enabled(runtime.user_id):
        return None
    value, sha = os.getenv(DELTA_ENV), os.getenv(DELTA_SHA_ENV)
    if not value or not sha:
        return None
    body = _decode(value, sha)
    return body if capsule_matches_issue(runtime, prior_published_fingerprint, body, utc_now()) else None


def capsule_matches_issue(runtime, prior_published_fingerprint, body, as_of):
    """Shared by operator qualification and admission. Never expire an admitted locator."""
    state = runtime.league_state
    scope = body["scope"]
    until = _validate_scope(scope)
    observed_at = datetime.fromisoformat(body["observed_at"])
    return (
        as_of < until <= as_of + timedelta(days=2)
        and observed_at.tzinfo is not None and observed_at <= as_of
        and scope["owner_fingerprint"] == canonical_fingerprint(runtime.user_id)
        and scope["league_id"] == state.league.league_id
        and scope["state_id"] == state.state_id
        and scope["season"] == state.league.season
        and scope["completed_week"] == state.completed_through_week
        and scope["prior_forecast_fingerprint"] == prior_published_fingerprint
        and scope["scoring_sha256"] == offense_scoring_policy(state.league.rules)[0]
    )


def materialize_coverage_capsule(parent, body):
    """Rebuild a validated source from the exactly bound predecessor."""
    if (body["parent_receipt"] != canonical_fingerprint(parent.receipt.dump())
            or body["scope"]["scoring_sha256"] != parent.receipt.scoring_sha256):
        raise ValueError("Coverage delta is not based on this immutable parent intake")
    raw = body["capture"]
    if (raw["season"], raw["completed_week"]) != (body["scope"]["season"], body["scope"]["completed_week"]):
        raise ValueError("Coverage receipt and completed week disagree")
    additions = tuple(Workload(**w) for w in raw["players"])
    identities = tuple(QualifiedIdentity(**x) for x in body["identities"])
    anchors = tuple(AnnualAnchor(**x) for x in body["anchors"])
    if body["version"] == WEEK_VERSION:
        if len(additions) != len(parent.identities) + len(identities):
            raise ValueError("A new week requires exactly the full admitted population")
        return prepare_qualified_weekly_successor(
            parent, WorkloadCapture(**{**raw, "players": additions}), identities, anchors,
            verified_observed_at=datetime.fromisoformat(body["observed_at"]),
        )
    if body["version"] != VERSION:
        raise ValueError("Unknown coverage version")
    approved = {(i.gsis_id, i.position) for i in parent.identities}
    if any((w.gsis_id, w.position) in approved for w in additions):
        raise ValueError("Coverage delta cannot replace an approved workload row")
    # A directly seeded parent may also hold unmatched raw workloads. They were
    # not part of the approved model population; newly qualified evidence wins.
    prior = tuple(w for w in parent.workload.players if (w.gsis_id, w.position) in approved)
    combined = WorkloadCapture(**{**raw, "players": (*prior, *additions)})
    return prepare_qualified_coverage_expansion(
        parent, combined, identities, anchors,
        verified_observed_at=datetime.fromisoformat(body["observed_at"]),
    )
