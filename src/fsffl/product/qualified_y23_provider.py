"""Owned Y2/Y3 provider. All acquisition and dated qualification run upstream.

A provider callback may be installed only in the admitted private background
publisher. Callers attest exact source, identities and preseason historical
anchors outside this module; this module verifies the digest and semantics of
their normalized payloads. No URLs, bundle paths or archives are read here.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from math import isfinite
import re
from collections.abc import Mapping
from types import MappingProxyType

from fsffl.forecast._qualified_y23_owned_2026 import (
    FIT_SHA256, NODES_SHA256, PACKAGE_VERSION, load_qualified_parameters,
)
from fsffl.forecast.future_contract import (
    CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE as POINTS,
    ForecastUncertaintyKind, FutureForecastContract, FuturePlayerHorizonForecast,
)
from fsffl.forecast.league_scoring import (
    _RARE_EVENT_PRIORS, classify_scoring_coverage,
)
from fsffl.forecast.native_y23_distribution import (
    NativeY23Distribution, build_native_y23_distribution,
)
from fsffl.forecast.nflverse_weekly_workload import GSIS, WorkloadCapture
from fsffl.forecast.qualified_y23_inference import infer_from_package
from fsffl.persistence.contracts import canonical_fingerprint
from fsffl.state.models import Position

from .qualified_y23_continuity import ARTIFACT, VERSION, QualifiedY23Receipt, _binding, _validate, enabled


_SCORING_POLICY = "y23-exact-core-v1:four-existing-rare-priors-provisional"
_CORE = {
    "pass_yd": .04, "pass_td": 4, "pass_int": -1, "rush_yd": .1,
    "rush_td": 6, "rec": .5, "rec_yd": .1, "rec_td": 6, "fum_lost": -1,
    "pass_2pt": 2, "rush_2pt": 2, "rec_2pt": 2, "st_td": 6,
}
_RARE_WEIGHTS = {"fum_rec": 2, "fum_rec_td": 6, "st_ff": 1, "st_fum_rec": 1}
_SUPPORTED = frozenset((Position.QB, Position.RB, Position.WR, Position.TE))
_SID = re.compile(r"sleeper:player:[0-9]{1,12}")
PACKAGE_FINGERPRINT = canonical_fingerprint(PACKAGE_VERSION, FIT_SHA256, NODES_SHA256)


@dataclass(frozen=True)
class QualifiedIdentity:
    gsis_id: str
    player_id: str
    position: str

    def __post_init__(self):
        if not GSIS.fullmatch(self.gsis_id) or not _SID.fullmatch(self.player_id):
            raise ValueError("unqualified GSIS/Sleeper identity coordinate")
        if Position(self.position) not in _SUPPORTED:
            raise ValueError("unsupported qualified identity position")


@dataclass(frozen=True)
class AnnualAnchor:
    gsis_id: str
    position: str
    year_index: int
    anchor_season: int
    rookie: bool
    age: float | None
    pick: float | None = None
    core: float | None = None
    games: int | None = None
    usage: float | None = None
    p: float | None = None
    mu: float | None = None
    careerprod: int | None = None

    def __post_init__(self):
        if not GSIS.fullmatch(self.gsis_id) or Position(self.position) not in _SUPPORTED:
            raise ValueError("invalid annual anchor identity")
        if type(self.year_index) is not int or self.year_index not in (2, 3):
            raise ValueError("unsupported annual anchor horizon")
        if self.anchor_season != 2025 or type(self.rookie) is not bool:
            raise ValueError("ineligible annual anchor season or family")
        if self.age is not None and not (isfinite(self.age) and 16 <= self.age <= 80):
            raise ValueError("invalid anchor age")
        prior = (self.core, self.games, self.usage, self.p, self.mu)
        if self.rookie:
            if any(x is not None for x in (*prior, self.careerprod)):
                raise ValueError("rookie anchor must not contain prior-career inputs")
            if self.pick is not None and not (isfinite(self.pick) and 1 <= self.pick <= 300):
                raise ValueError("invalid draft coordinate")
        elif (self.pick is not None or any(x is None or not isfinite(x) for x in prior)
              or type(self.games) is not int or not 1 <= self.games <= 18
              or (self.position != 'QB' and (type(self.careerprod) is not int
                                            or not 0 <= self.careerprod < 40))
              or self.usage < 0 or not 0 < self.p < 1 or self.mu <= 0):
            raise ValueError("invalid prior-history anchor")


@dataclass(frozen=True)
class QualifiedProviderInputs:
    workload: WorkloadCapture
    receipt: QualifiedY23Receipt
    identities: tuple[QualifiedIdentity, ...]
    anchors: tuple[AnnualAnchor, ...]


def offense_scoring_policy(rules) -> tuple[str, dict[Position, float]]:
    """Exact scored core aliases; same four tiny residual priors, provisional."""
    seen = {}
    for rule in rules.scoring:
        if rule.stat in seen:
            raise ValueError("duplicate league scoring alias")
        seen[rule.stat] = rule.points
    if any(seen.get(k) != v for k, v in _CORE.items()):
        raise ValueError("league differs from the audited Y2/Y3 offense coordinate")
    if any(seen.get(k, 0) not in (0, v) for k, v in _RARE_WEIGHTS.items()):
        raise ValueError("unsupported variation of a bounded rare-event rule")
    coverage = classify_scoring_coverage(rules)
    if coverage.blocks_full_downstream_authority:
        raise ValueError("league contains unsupported offense scoring")
    extras = set(coverage.supported_rule_stats + coverage.provisional_residual_rule_stats)
    if extras.difference(set(_CORE) | set(_RARE_WEIGHTS)):
        raise ValueError("league contains a non-audited offense scoring alias")
    residuals = {}
    for pos in _SUPPORTED:
        residuals[pos] = sum(
            seen.get(key, 0) * prior.mean_events for key in _RARE_WEIGHTS
            if (prior := _RARE_EVENT_PRIORS[key]).eligible_positions is None
            or pos in prior.eligible_positions
        )
    scope = canonical_fingerprint(_SCORING_POLICY, tuple(sorted(seen.items())))
    return scope, residuals


def _rows_fingerprint(records, key):
    return canonical_fingerprint(tuple(asdict(row) for row in sorted(records, key=key)))


def _support_quantiles(probabilities, means, nodes, residual):
    out_prob = max(0., 1. - sum(probabilities))
    results = []
    points = sorted(
        (residual + m * n, p / len(group))
        for p, m, group in zip(probabilities, means, nodes, strict=True) for n in group
    )
    idx = 0
    for q in (.10, .25, .50, .75, .90):
        while out_prob < q and idx < len(points):
            out_prob += points[idx][1]
            idx += 1
        results.append(points[idx - 1][0] if idx else 0.)
    return results


def _score_qualified(state, material, *, include_native=False):
    """Single frozen inference path; the existing publisher skips native support."""
    capture, receipt = material.workload, material.receipt
    if (receipt.captured_at > state.as_of or not receipt.matches(capture)
            or capture.season != state.league.season
            or capture.completed_week != state.completed_through_week):
        raise ValueError("withdrawn, wrong-week, or future-dated Y2/Y3 input evidence")
    if len(material.identities) > 2000 or len(material.anchors) > 4000:
        raise ValueError("Y2/Y3 input package exceeds the admitted population")
    rule_digest, residual = offense_scoring_policy(state.league.rules)
    expected_universe = _rows_fingerprint(material.identities, lambda r: r.player_id)
    expected_anchors = _rows_fingerprint(
        material.anchors, lambda r: (r.gsis_id, r.position, r.year_index))
    if (receipt.identity_sha256 != expected_universe
            or receipt.annual_anchor_sha256 != expected_anchors
            or receipt.scoring_sha256 != rule_digest
            or receipt.owned_package_sha256 != PACKAGE_FINGERPRINT):
        raise ValueError("Y2/Y3 qualifier artifact digest mismatch")

    by_id = {row.player_id: row for row in material.identities}
    identity_keys = {(row.gsis_id, row.position) for row in material.identities}
    basis = {(a.gsis_id, a.position, a.year_index): a for a in material.anchors}
    if (len(by_id) != len(material.identities) or len(identity_keys) != len(by_id)
            or len(basis) != len(material.anchors)):
        raise ValueError("duplicate admitted Y2/Y3 identity or annual anchor")
    weekly = {(row.gsis_id, row.position): row for row in capture.players}
    if len(weekly) != len(capture.players):
        raise ValueError("duplicate weekly Y2/Y3 features")
    fits, node_table = load_qualified_parameters(capture.season)
    players = {p.player_id: p.position for p in state.players if p.position in _SUPPORTED}
    rows = {}
    supports = {}
    for player, pos in players.items():
        key = by_id.get(player)
        if key is None or key.position != pos.value:
            continue
        features = weekly.get((key.gsis_id, pos.value))
        matching = tuple(basis.get((key.gsis_id, pos.value, year)) for year in (2, 3))
        if not features or not all(matching):
            continue
        current = (
            features.core_hundredths / 100.,
            features.opportunities, features.recorded_weeks,
        )
        new_rows = []
        for anchor in matching:
            year = anchor.year_index
            expected, p, probs, means, quantiles = infer_from_package(
                asdict(anchor), current, fits, node_table,
                year_index=year, cut=capture.completed_week,
            )
            if include_native or residual[pos]:
                family = "rookie" if anchor.rookie else "prior_history"
                shape_table = fits["fits"][f"{family}|{year}|2026"]["shapes"]
                nodes = [node_table[str(float(shape[pos.value]))] for shape in shape_table]
            if residual[pos]:
                quantiles = _support_quantiles(probs, means, nodes, residual[pos])
                expected += p * residual[pos]
            if include_native:
                supports[player, year] = build_native_y23_distribution(
                    role_probabilities=probs, conditional_means=means, ratio_nodes=nodes,
                    positive_residual=residual[pos], expected_points=expected,
                )
            new_rows.append(FuturePlayerHorizonForecast(
                player_id=player, position=pos, evaluation_season=capture.season,
                year_index=year, target_season=capture.season + year - 1,
                central_expectation=expected, scoring_coordinate=POINTS,
                model_version=VERSION, source=_SCORING_POLICY,
                uncertainty_kind=ForecastUncertaintyKind.QUANTILES,
                p10=quantiles[0], p25=quantiles[1], p50=quantiles[2],
                p75=quantiles[3], p90=quantiles[4],
                evidence_path="verified-Hybrid:Y2/Y3:weekly+annual:residual-provisional",
            ))
        rows.update({(player, row.year_index): row for row in new_rows})
    return players, rows, supports, residual


class QualifiedY23Provider:
    """Model-owned transformation of a qualified private active State bundle."""

    def __init__(self, qualified_loader, incumbent_builder):
        self._load = qualified_loader
        self._incumbent = incumbent_builder

    def __call__(self, runtime):
        if not enabled(runtime.user_id) or runtime.league_state is None:
            return None
        state = runtime.league_state
        evidence = runtime.forecast_evidence
        if evidence is None or state.league.season != 2026:
            return None
        material = self._load(runtime)
        if material is None:
            return None
        capture, receipt = material.workload, material.receipt
        players, rows, _, residual = _score_qualified(state, material)
        missing = 0
        generated = len(rows)
        if not generated:
            return None
        incumbent = self._incumbent(runtime)
        if (incumbent is not None and (incumbent.evaluation_season != capture.season
                                     or incumbent.scoring_coordinate != POINTS)):
            raise ValueError("incumbent forecasts are outside the new output coordinate")
        incumbent_by_player = {}
        if incumbent is not None:
            for row in incumbent.forecasts:
                if row.year_index in (2, 3) and players.get(row.player_id) == row.position:
                    incumbent_by_player.setdefault(row.player_id, {})[row.year_index] = row
        roster_ids = {entry.player_id for team in state.team_states for entry in team.roster}
        for player in players:
            if (player, 2) in rows:
                continue
            prior = incumbent_by_player.get(player, {})
            if set(prior) == {2, 3}:
                rows.update({(player, y): item.model_copy(update={
                    "evidence_path": "y23:retained-incumbent:" + (item.evidence_path or "no-path"),
                }) for y, item in prior.items()})
            elif player in roster_ids:
                missing += 1
        result = FutureForecastContract(
            evaluation_season=capture.season, scoring_coordinate=POINTS,
            forecast_model_version=VERSION, forecast_source=_SCORING_POLICY,
            forecasts=tuple(rows[k] for k in sorted(rows)),
            provenance={
                "candidate_rows": generated,
                "completed_week": capture.completed_week,
                "workload_observed_at": receipt.captured_at.isoformat(),
                "retained_incumbent_rows": len(rows) - generated,
                "rostered_missing_both_years": missing,
                "rare_scoring_residual_provisional": any(residual.values()),
            },
        )
        return capture, receipt, result


_INPUT_KIND = "fsffl_qualified_y23_input"
_INPUT_VERSION = "fsffl-y23-ready-input-v1"


def _intake_key(runtime):
    from fsffl.persistence.contracts import ArtifactKey
    from .qualified_y23_continuity import _binding

    binding = _binding(runtime)
    if binding is None:
        return None
    values, _ = binding
    key = ArtifactKey(
        _INPUT_KIND, "user_league_state", values["league_state_id"],
        canonical_fingerprint(values), _INPUT_VERSION,
    )
    return values, key


def publish_prequalified_y23_input(persistence, runtime, material, *, owns_state) -> bool:
    """Write approved Stage-1 compact inputs; there is deliberately no HTTP writer.

    Source qualification, licence/intended-use review, anchor eligibility and
    GSIS→Sleeper provenance are established by the authorized acquisition/QA
    owner before calling. The storage is limited to the exact private State.
    """
    from fsffl.persistence.contracts import ReusableArtifactRecord, utc_now

    if persistence is None or not enabled(runtime.user_id):
        return False
    bound = _intake_key(runtime)
    if bound is None or not owns_state(runtime):
        return False
    values, key = bound
    capture, receipt = material.workload, material.receipt
    if (capture.season != values["season"] or capture.completed_week != values["completed_week"]
            or len(capture.players) > 2000 or len(material.identities) > 2000
            or len(material.anchors) > 4000 or len(capture.players) < 1
            or not receipt.matches(capture) or receipt.captured_at > runtime.league_state.as_of):
        raise ValueError("inadmissible private Y2/Y3 input material")
    if (receipt.identity_sha256 != _rows_fingerprint(material.identities, lambda r: r.player_id)
            or receipt.annual_anchor_sha256 != _rows_fingerprint(
                material.anchors, lambda r: (r.gsis_id, r.position, r.year_index))
            or receipt.scoring_sha256 != offense_scoring_policy(runtime.league_state.league.rules)[0]
            or receipt.owned_package_sha256 != PACKAGE_FINGERPRINT):
        raise ValueError("private Y2/Y3 input material failed digest verification")
    capture_dict = {**asdict(capture), "players": [asdict(row) for row in capture.players]}
    content = {
        "capture": capture_dict, "receipt": receipt.dump(),
        "identities": [asdict(row) for row in material.identities],
        "anchors": [asdict(row) for row in material.anchors],
    }
    payload = {
        "binding": values, "validated_content": content,
        "content_fingerprint": canonical_fingerprint(content),
    }
    before = persistence.get_reusable_artifact(key)
    if before is not None:
        if before.payload != payload:
            raise ValueError("private Y2/Y3 input is immutable for the exact State")
        return True
    if not owns_state(runtime):
        return False
    persistence.put_artifact(ReusableArtifactRecord(
        key=key, payload=payload, computed_at=utc_now(),
    ))
    return True


def load_prequalified_y23_input(persistence, runtime) -> QualifiedProviderInputs | None:
    """Only the admitted writer may call this; foreground GETs read scored rows."""
    if persistence is None or not enabled(runtime.user_id):
        return None
    b = _intake_key(runtime)
    if b is None:
        return None
    values, _ = b
    return _read_intake(persistence, values)


def _read_intake(persistence, values):
    from fsffl.persistence.contracts import ArtifactKey

    key = ArtifactKey(_INPUT_KIND, "user_league_state", values["league_state_id"],
                      canonical_fingerprint(values), _INPUT_VERSION)
    record = persistence.get_reusable_artifact(key)
    if not record or record.key != key or not record.reusable or record.payload.get("binding") != values:
        return None
    return decode_validated_intake(record.payload)


def decode_validated_intake(payload):
    """Decode compact inputs for both authenticated restore and offline qualification."""
    from fsffl.forecast.nflverse_weekly_workload import Workload

    saved = payload.get("validated_content")
    if (not isinstance(saved, dict)
            or payload.get("content_fingerprint") != canonical_fingerprint(saved)):
        raise ValueError("saved Y2/Y3 package content changed")
    data = saved["capture"]
    if (len(data["players"]) > 2000 or len(saved["identities"]) > 2000
            or len(saved["anchors"]) > 4000):
        raise ValueError("saved Y2/Y3 intake exceeds the bounded population")
    return QualifiedProviderInputs(
        workload=WorkloadCapture(**{**data, "players": tuple(Workload(**w) for w in data["players"])}),
        receipt=QualifiedY23Receipt.from_payload(saved["receipt"]),
        identities=tuple(QualifiedIdentity(**i) for i in saved["identities"]),
        anchors=tuple(AnnualAnchor(**i) for i in saved["anchors"]),
    )


@dataclass(frozen=True)
class QualifiedNativeY23Support:
    """Persisted scores and reconstructed native support, not new authority."""

    contract: FutureForecastContract
    by_player_year: Mapping[tuple[str, int], NativeY23Distribution]
    retained_incumbent: tuple[FuturePlayerHorizonForecast, ...]
    exact_source_identity: str
    source_binding: Mapping[str, object]


def rehydrate_owned_y23_native_support(
    persistence, runtime, *, require_complete_if_present: bool = False, source_binding=None,
) -> QualifiedNativeY23Support | None:
    """Owned background/replay only; read exact existing evidence without writes.

    Missing sidecar or compact input cannot be recovered from quantiles. Replay
    only the qualified rows, never the incumbent builder: saved incumbent rows
    are explicit fallbacks and carry no hybrid support.
    """
    # The locator caller has already proven the prior publication. Only a
    # fresh admission depends on the preview flag; a verified replay still
    # has to pass the exact same owner, league, scoring and receipt checks.
    if persistence is None or (source_binding is None and not enabled(runtime.user_id)):
        return None
    binding = _binding(runtime)
    if binding is None:
        return None
    values, key = binding
    if source_binding is not None:
        from fsffl.persistence.contracts import ArtifactKey

        stable_fields = ("user_id", "league_id", "season", "rules_fingerprint")
        if (set(source_binding) != set(values)
                or any(source_binding[k] != values[k] for k in stable_fields)
                or not 1 <= source_binding["completed_week"] <= values["completed_week"]
                or datetime.fromisoformat(source_binding["evaluation_as_of"])
                > runtime.league_state.as_of):
            raise ValueError("Prior canonical annual Forecast is outside this league scoring scope")
        values = dict(source_binding)
        key = ArtifactKey(ARTIFACT, "user_league_state", values["league_state_id"],
                          canonical_fingerprint(values), VERSION)
    saved = persistence.get_reusable_artifact(key)
    if saved is None:
        return None
    if saved.key != key or not saved.reusable or saved.payload.get("binding") != values:
        if require_complete_if_present:
            raise ValueError("Saved annual Forecast is outside its exact ownership binding")
        return None
    material = _read_intake(persistence, values)
    if material is None:
        if require_complete_if_present:
            raise ValueError("Saved annual Forecast cannot establish exact valuation support")
        return None
    if saved.payload.get("receipt") != material.receipt.dump():
        raise ValueError("native Y2/Y3 input and scored artifact receipts differ")
    contract = FutureForecastContract.model_validate(saved.payload["contract"])
    source_runtime = runtime
    if source_binding is not None:
        from types import SimpleNamespace

        # The authenticated, immutable scored record fixes the original output
        # universe. The new roster is not an input to historical inference.
        # Rules equality was checked above; never change the original cutoff.
        row_players = {row.player_id: row.position for row in contract.forecasts}
        original_state = SimpleNamespace(
            league=runtime.league_state.league,
            as_of=runtime.league_state.as_of,
            completed_through_week=values["completed_week"],
            players=tuple(SimpleNamespace(player_id=p, position=pos)
                          for p, pos in row_players.items()),
        )
        source_runtime = SimpleNamespace(league_state=original_state)
    _validate(source_runtime, contract)
    if contract.forecast_source != _SCORING_POLICY:
        raise ValueError("unexpected native Y2/Y3 scorer authority")
    _, rows, supports, _ = _score_qualified(source_runtime.league_state, material, include_native=True)
    saved_qualified = {}
    fallbacks = []
    for row in contract.forecasts:
        if row.model_version == VERSION:
            saved_qualified[row.player_id, row.year_index] = row
        elif (row.evidence_path or "").startswith("y23:retained-incumbent:"):
            fallbacks.append(row)
        else:
            raise ValueError("unlabeled Y2/Y3 retained fallback")
    if not rows or saved_qualified != rows or set(supports) != set(rows):
        raise ValueError("native Y2/Y3 replay differs from its persisted forecast rows")
    if {r.player_id for r in fallbacks} & {p for p, _ in supports}:
        raise ValueError("mixed qualified and incumbent source for one player")
    source_identity = canonical_fingerprint(
        "owned-annual-forecast-source-v1",
        key.input_fingerprint,
        saved.payload["receipt"],
        _SCORING_POLICY,
    )
    return QualifiedNativeY23Support(
        contract, MappingProxyType(supports), tuple(fallbacks), source_identity, MappingProxyType(values),
    )
