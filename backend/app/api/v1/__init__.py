"""Version 1 API router. routers are thin: validate, delegate, serialise."""

from fastapi import APIRouter, Depends

from app.api.deps import require_session_cookie
from app.api.v1 import (
    admin_users,
    anomalies,
    assistant,
    audit,
    consumption,
    dashboard,
    demo,
    expiry,
    facilities,
    forecasts,
    inventory,
    medicines,
    network,
    procurement,
    redistribution,
    simulations,
    transfers,
)

api_router = APIRouter(dependencies=[Depends(require_session_cookie)])
api_router.include_router(admin_users.router)
api_router.include_router(facilities.router)
api_router.include_router(medicines.router)
api_router.include_router(inventory.router)
api_router.include_router(forecasts.router)
api_router.include_router(expiry.router)
api_router.include_router(dashboard.router)
api_router.include_router(consumption.router)
api_router.include_router(redistribution.router)
api_router.include_router(procurement.router)
api_router.include_router(network.router)
api_router.include_router(anomalies.router)
api_router.include_router(transfers.router)
api_router.include_router(audit.router)
api_router.include_router(demo.router)
api_router.include_router(simulations.router)
api_router.include_router(assistant.router)
