from __future__ import annotations

from typing import Callable
import logging

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import JSONResponse

from fsffl.value.shapley_intrinsic_contract import (
    SHAPLEY_INTRINSIC_ENDPOINT_PATH,
    ShapleyIntrinsicContract,
    build_unavailable_shapley_intrinsic_contract,
)

from .intrinsic_background import (
    IntrinsicBuildStatus,
    ShapleyIntrinsicBackgroundCoordinator,
    intrinsic_failure_payload,
    intrinsic_loading_payload,
)
from .runtime import PrivateBetaRuntimeStore, UserRuntimeContext
from .webapp import require_beta_user


ShapleyIntrinsicContractLoader = Callable[[UserRuntimeContext], ShapleyIntrinsicContract | None]
_logger = logging.getLogger("uvicorn.error")


def install_shapley_intrinsic_routes(
    app: FastAPI,
    *,
    runtime_store: PrivateBetaRuntimeStore,
    contract_loader: ShapleyIntrinsicContractLoader | None = None,
    background_coordinator: ShapleyIntrinsicBackgroundCoordinator | None = None,
    current_record_loader: Callable | None = None,
) -> None:
    """Expose the versioned Shapley-native Intrinsic contract.

    This route does not reinterpret `/api/value/intrinsic-v1` and does not feed
    Team Utility, Decision, Search, or presentation. Until authoritative
    completed-source I1 facts are attached, it returns an explicit unavailable
    contract instead of inventing provider facts or reusing legacy surplus fields.
    """

    @app.get(SHAPLEY_INTRINSIC_ENDPOINT_PATH)
    def intrinsic_shapley_v1(user_id: str = Depends(require_beta_user)):
        context = runtime_store.get(user_id)
        state = context.league_state
        if state is None:
            raise HTTPException(status_code=409, detail="Connect a league before requesting Shapley Intrinsic Value")

        if background_coordinator is not None:
            # Explicit refresh owns computation. Reads may resolve an already
            # completed, weakly released contract through the guarded owner.
            record = (current_record_loader(context) if current_record_loader is not None
                      else background_coordinator.current(context))
            if record is None:
                return JSONResponse(status_code=503, content={
                    "status": "refresh_required",
                    "capability": "current_intrinsic",
                    "league_state_id": state.state_id,
                    "publication_generation_id": context.publication_generation_id,
                    "reason": "Refresh league intelligence to prepare governed Shapley Intrinsic.",
                })
            if record.status in {
                IntrinsicBuildStatus.QUEUED,
                IntrinsicBuildStatus.RUNNING,
            }:
                return JSONResponse(
                    status_code=202,
                    content=intrinsic_loading_payload(record),
                )
            if record.status == IntrinsicBuildStatus.FAILED:
                return JSONResponse(
                    status_code=503,
                    content=intrinsic_failure_payload(record),
                )
            if record.contract is None and record.contract_ref is not None:
                # A completed contract may have been weakly released while
                # Career uses the shared heavy-work lane. Keep this read
                # retryable instead of presenting temporary memory pressure as
                # permanent evidence unavailability.
                return JSONResponse(
                    status_code=202,
                    content=intrinsic_loading_payload(record),
                )
            contract = record.contract
        elif contract_loader is not None:
            # A synchronous loader is not a read contract: it may acquire and
            # compute. Keep the installation argument for compatibility, but
            # require the lifecycle owner to prepare evidence before serving it.
            return JSONResponse(status_code=503, content={
                "status": "refresh_required",
                "capability": "current_intrinsic",
                "reason": "Governed Shapley Intrinsic must be prepared by the intelligence lifecycle.",
            })
        else:
            contract = None

        if contract is None:
            contract = build_unavailable_shapley_intrinsic_contract(
                evaluation_season=state.league.season,
                reason=(
                    "Authoritative completed-source I1 canonical facts are not attached to the product runtime. "
                    "The Shapley-native API contract is active but fail-closed until governed evidence is supplied."
                ),
                missing_required_fact_families=("completed_source_i1_facts",),
            )
        _logger.info(
            "FSFFL Intrinsic endpoint served state=%s status=%s estimates=%s forecast=%s",
            getattr(state, "state_id", "unknown"),
            contract.status.value,
            len(contract.estimates),
            contract.forecast_model_version,
        )
        return contract.model_dump(mode="json")
