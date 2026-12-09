"""`GET /api/v1/meta` — public application metadata (API_CONTRACT §3.1)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app import __version__
from app.core.clock import Clock, get_clock
from app.core.config import Settings
from app.core.features import DATA_NOTICE, IMPLEMENTED_ALGORITHMS, SUPPORTED_SCENARIO_TYPES
from app.schemas.common import MetaResponse

router = APIRouter(tags=["meta"])


@router.get("/meta", response_model=MetaResponse)
def meta(request: Request, clock: Annotated[Clock, Depends(get_clock)]) -> MetaResponse:
    settings: Settings = request.app.state.settings
    return MetaResponse(
        app_name="MediRelay Sentinel",
        version=__version__,
        demo_mode=settings.app_mode == "demo",
        app_mode=settings.app_mode,
        app_data_mode=settings.app_data_mode,
        demo_actions_enabled=settings.demo_actions_enabled,
        business_date=clock.today(),
        business_date_fixed=clock.is_fixed,
        ai_provider_status="available" if settings.ai_provider_configured else "not_configured",
        supported_scenario_types=list(SUPPORTED_SCENARIO_TYPES),
        algorithm_versions={name: str(version) for name, version in IMPLEMENTED_ALGORITHMS.items()},
        data_notice=DATA_NOTICE,
    )
