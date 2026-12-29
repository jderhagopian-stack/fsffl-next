#!/usr/bin/env python3
"""Sealed private-beta intake only; no downloads, model inference or deploy.

Use --validate-only with public/raw fixture files and normalized QA private
ledgers. Omit it only in the authorized private-beta application environment.
The operator command writes no roster, State, historical raw data or quotes.
The application background owner does the eventual model computation.
"""
from __future__ import annotations

import argparse
import csv
from datetime import UTC, datetime
import hashlib
from io import StringIO
from pathlib import Path
import json
import os
from uuid import UUID

from fsffl.forecast.nflverse_weekly_workload import parse_qualified_weekly_workload
from fsffl.product.qualified_y23_continuity import QualifiedY23Receipt, enabled
from fsffl.product.qualified_y23_provider import (
    PACKAGE_FINGERPRINT, AnnualAnchor, QualifiedIdentity, QualifiedProviderInputs,
    _rows_fingerprint, offense_scoring_policy, publish_prequalified_y23_input,
)

MAX_RECEIPT = 512 * 1024
MAX_LEDGER = 1024 * 1024
MAX_CSV_GZIP = 4 * 1024 * 1024

# These are model inputs rather than source approvals; the staged source record
# must explicitly authorize the proposed intended use of each exact payload.
_PURPOSES = ("completed_week_box_score_features", "independent_nfl_final_games",
             "canonical_player_identity", "fixed_annual_anchor_features")


def _load(path: Path, bound: int):
    with path.open("rb") as stream:
        data = stream.read(bound + 1)
    if not data or len(data) > bound:
        raise ValueError("missing or oversized qualified input")
    return data


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _ledger(data, fields):
    rows = csv.DictReader(StringIO(data.decode("utf-8"), newline=""))
    if rows.fieldnames is None or set(rows.fieldnames) != set(fields) or len(rows.fieldnames) != len(fields):
        raise ValueError("ledger has unexpected column labels")
    for row in rows:
        if None in row or any(row[k] is None for k in fields):
            raise ValueError("winning ledger row is malformed")
        yield row


def _number(value, target=float):
    return target(value) if value else None


def prepare_intake(raw_bytes, finals_bytes, identities_bytes, anchors_bytes, approval_bytes):
    approval = json.loads(approval_bytes)
    if (approval.get("private_beta_status") != "PRIVATE_BETA_ALLOWED"
            or approval.get("commercial_recheck_required") is not True
            or approval.get("owned_model_fingerprint") != PACKAGE_FINGERPRINT):
        raise ValueError("missing qualified private-beta intake decision")
    adjudications = approval.get("approved_inputs")
    if not isinstance(adjudications, dict) or set(adjudications) != set(_PURPOSES):
        raise ValueError("separate exact source-use receipts are required")
    files = (raw_bytes, finals_bytes, identities_bytes, anchors_bytes)
    for purpose, payload in zip(_PURPOSES, files, strict=True):
        record = adjudications[purpose]
        if (record.get("sha256") != _digest(payload) or not record.get("source_authority")
                or not record.get("intended_use_receipt")
                or not record.get("eligibility_decision")):
            raise ValueError("private-beta approval does not match these source bytes")

    finals = json.loads(finals_bytes)
    if (finals.get("source") != "NFL official public scoreboard"
            or finals.get("stats_source_sha256") != _digest(raw_bytes)):
        raise ValueError("verified NFL finals do not match the admitted weekly source")
    week_data = finals["weeks"]
    if (len(week_data) != finals["completed_week"]
            or {w["week"] for w in week_data} != set(range(1, 1 + finals["completed_week"]))):
        raise ValueError("finals receipt lacks a complete set of admitted weeks")
    game_ids = set()
    nfl_uuids = set()
    for week in week_data:
        for game_id, official in week["games"].items():
            if (official["state"] != "FINAL" or int(game_id[5:7]) != week["week"]
                    or game_id in game_ids):
                raise ValueError("unfinal, repeated or mis-dated NFL game")
            game_ids.add(game_id)
            uuid = UUID(official["provider_game_id"])
            if uuid in nfl_uuids:
                raise ValueError("non-unique NFL official identity in finals receipt")
            nfl_uuids.add(uuid)

    capture = parse_qualified_weekly_workload(
        raw_bytes, season=finals["season"], completed_week=finals["completed_week"],
        expected_sha256=finals["stats_source_sha256"],
        final_games_receipt_sha256=_digest(finals_bytes),
        expected_final_game_ids=frozenset(game_ids),
    )
    identities = tuple(QualifiedIdentity(**p) for p in _ledger(
        identities_bytes, ("gsis_id", "player_id", "position"),
    ))
    anchors = []
    for a in _ledger(anchors_bytes, ("gsis_id", "position", "year_index", "anchor_season",
                                      "rookie", "age", "pick", "core", "games",
                                      "usage", "p", "mu", "careerprod")):
        if a["rookie"] not in ("0", "1"):
            raise ValueError("annual anchor family must be explicitly 0 or 1")
        anchors.append(AnnualAnchor(
            gsis_id=a["gsis_id"], position=a["position"], year_index=int(a["year_index"]),
            anchor_season=int(a["anchor_season"]), rookie=a["rookie"] == "1",
            age=_number(a["age"]), pick=_number(a["pick"]), core=_number(a["core"]),
            games=_number(a["games"], int), usage=_number(a["usage"]),
            p=_number(a["p"]), mu=_number(a["mu"]), careerprod=_number(a["careerprod"], int),
        ))
    if not 1 <= len(identities) <= 2000 or not 1 <= len(anchors) <= 4000:
        raise ValueError("invalid number of approved identities/anchors")
    if len({i.player_id for i in identities}) != len(identities):
        raise ValueError("same Sleeper ID is listed more than once")
    anchor_set = {(a.gsis_id, a.position, a.year_index) for a in anchors}
    if len(anchor_set) != len(anchors):
        raise ValueError("duplicate GSIS/position/horizon annual anchor")
    if any((a.gsis_id, a.position, 5 - a.year_index) not in anchor_set for a in anchors):
        raise ValueError("approved annual anchors must be supplied in Y2/Y3 pairs")
    stamps = [
        datetime.fromisoformat(finals["observed_at"]),
        *(datetime.fromisoformat(adjudications[purpose]["captured_at"]) for purpose in _PURPOSES),
    ]
    if any(s.tzinfo is None or s.utcoffset() is None for s in stamps):
        raise ValueError("required source captures must have actual timezone-aware timestamps")
    anchor_cutoff = datetime.fromisoformat(adjudications["fixed_annual_anchor_features"]["feature_as_of"])
    if anchor_cutoff.tzinfo is None or anchor_cutoff.utcoffset() is None or not datetime(2026, 1, 1, tzinfo=UTC) <= anchor_cutoff < datetime(2026, 9, 9, tzinfo=UTC):
        raise ValueError("annual coordinate must be the 2026 preseason origin")
    return capture, identities, tuple(anchors), max(stamps)


def qualify_successor(intake, locator, observed, identities, anchors, observed_at, approval_bytes):
    """Reduce a fully approved ledger to the exact additions and weekly workload."""
    from fsffl.persistence.contracts import canonical_fingerprint
    from fsffl.product.qualified_y23_coverage_authority import LOCATOR_VERSION
    from fsffl.product.qualified_y23_coverage_seed import build_coverage_capsule, materialize_coverage_capsule
    from fsffl.product.qualified_y23_provider import decode_validated_intake

    approval = json.loads(approval_bytes)
    scope = approval["capsule_scope"]
    binding = intake["binding"]
    if (locator.get("coverage_locator") != LOCATOR_VERSION or locator["binding"] != binding
            or canonical_fingerprint(binding["user_id"]) != scope["owner_fingerprint"]
            or scope["league_id"] != binding["league_id"] or scope["season"] != binding["season"]
            or scope["league_id"] != approval.get("expected_league")
            or scope["state_id"] != approval.get("expected_state")):
        raise ValueError("Source decision does not match the prior owner and targeted State")
    parent = materialize_coverage_capsule(decode_validated_intake(intake), locator["coverage"])
    prior_ids = set(parent.identities)
    prior_anchors = set(parent.anchors)
    if (not prior_ids.issubset(identities) or not prior_anchors.issubset(anchors)
            or len(identities) != len(set(identities)) or len(anchors) != len(set(anchors))):
        raise ValueError("Full successor ledger must preserve every approved identity and anchor")
    return build_coverage_capsule(
        parent, observed, tuple(i for i in identities if i not in prior_ids),
        tuple(a for a in anchors if a not in prior_anchors),
        verified_observed_at=observed_at, authorized_scope=scope,
        source_decision_sha256=_digest(approval_bytes), later_archive=approval.get("later_archive"),
    )


def emit_transfer(directory, prefix, capsule, checksum):
    directory = directory.resolve(strict=True)
    if not directory.is_dir() or any((p / ".git").exists() for p in (directory, *directory.parents)):
        raise ValueError("refusing to emit secret capsules inside a repository")
    for extension, value in (("b64", capsule), ("sha256", checksum)):
        fd = os.open(directory / f"{prefix}.{extension}", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as stream:
            stream.write(value + "\n")
    print(f"Created private transfer of {len(capsule)} encoded bytes. No hosted change.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weekly", type=Path, required=True)
    parser.add_argument("--finals-receipt", type=Path, required=True)
    parser.add_argument("--identity-ledger", type=Path, required=True)
    parser.add_argument("--annual-anchor-ledger", type=Path, required=True)
    parser.add_argument("--source-decision", type=Path, required=True)
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--validate-only", action="store_true")
    output.add_argument("--emit-capsule-dir", type=Path,
                        help="Existing private non-repository directory, no hosted write")
    parser.add_argument("--expected-state", help="Mandatory for a database write")
    parser.add_argument("--successor-from", type=Path, nargs=2, metavar=("INTAKE", "LOCATOR"),
                        help="Private JSON payloads for the original intake and currently served expansion")
    a = parser.parse_args()
    if a.successor_from and not (a.validate_only or a.emit_capsule_dir):
        parser.error("successors require --validate-only or --emit-capsule-dir")
    approval_bytes = _load(a.source_decision, MAX_RECEIPT)
    data, ids, anchors, observed_at = prepare_intake(
        _load(a.weekly, MAX_CSV_GZIP), _load(a.finals_receipt, MAX_RECEIPT),
        _load(a.identity_ledger, MAX_LEDGER), _load(a.annual_anchor_ledger, MAX_LEDGER),
        approval_bytes,
    )
    print(f"Validated Week {data.completed_week}: {data.game_count} final games, "
          f"{data.player_week_rows} player-weeks, {len(ids)} identities, {len(anchors)} horizon anchors.")
    if a.successor_from:
        intake, locator = (json.loads(_load(path, MAX_LEDGER)) for path in a.successor_from)
        capsule, checksum = qualify_successor(intake, locator, data, ids, anchors, observed_at, approval_bytes)
        if a.emit_capsule_dir:
            emit_transfer(a.emit_capsule_dir, "y23-private-successor", capsule, checksum)
        else:
            print(f"Validated successor of {len(capsule)} encoded bytes. No hosted change.")
        return
    if a.validate_only:
        return
    approval = json.loads(approval_bytes)
    if a.emit_capsule_dir is not None:
        from fsffl.product.qualified_y23_seed_env import build_seed_capsule
        scope = approval["capsule_scope"]
        if scope["league_id"] != approval.get("expected_league"):
            raise ValueError("capsule league does not match approved source decision")
        evidence = QualifiedY23Receipt(
            data.asset_sha256, data.final_games_receipt_sha256,
            _rows_fingerprint(ids, lambda row: row.player_id),
            _rows_fingerprint(anchors, lambda row:(row.gsis_id,row.position,row.year_index)),
            scope["scoring_sha256"], PACKAGE_FINGERPRINT, observed_at,
        )
        capsule, checksum = build_seed_capsule(
            QualifiedProviderInputs(data, evidence, ids, anchors), authorized_scope=scope,
            source_decision_sha256=_digest(approval_bytes),
        )
        emit_transfer(a.emit_capsule_dir, "y23-private-seed", capsule, checksum)
        return
    owner = os.getenv("FSFFL_BETA_USERNAME", "")
    if (not a.expected_state or not enabled(owner)
            or approval.get("expected_state") != a.expected_state
            or approval.get("expected_league") is None):
        raise RuntimeError("refusing to write outside the approved exact private-beta State")
    from fsffl.product import persistent_webapp as live

    store = live._runtime_store
    if live._persistence_store is None:
        raise RuntimeError("private-beta persistence unavailable")
    with live._heavy_work_coordinator.claim(kind="presentation", key=f"{owner}:qualified-y23-intake"):
        with store.publication_sequence(owner):
            context = store.restore_user(owner)
            state = context.league_state
            if (state is None or state.state_id != a.expected_state
                    or state.league.league_id != approval["expected_league"]):
                raise RuntimeError("restored private-beta State does not match the approved origin")
            evidence = QualifiedY23Receipt(
                data.asset_sha256, data.final_games_receipt_sha256,
                _rows_fingerprint(ids, lambda row: row.player_id),
                _rows_fingerprint(anchors, lambda row:(row.gsis_id,row.position,row.year_index)),
                offense_scoring_policy(state.league.rules)[0],
                PACKAGE_FINGERPRINT, observed_at,
            )
            committed = publish_prequalified_y23_input(
                live._persistence_store, context, QualifiedProviderInputs(data, evidence, ids, anchors),
                owns_state=live._execution_state_scope_owned,
            )
            if not committed:
                raise RuntimeError("private-beta State no longer owns intake")
    print("Sealed private-beta intake stored. Model publication was not run.")


if __name__ == "__main__":
    main()
