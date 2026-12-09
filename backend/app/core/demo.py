"""Synthetic demo mutation boundary (IMPLEMENTATION_PLAN §13, DECISIONS D-044/D-070).

Synthetic demo actions run only when `APP_DATA_MODE=synthetic` and `APP_MODE=demo`. They use
static attribution; API authentication and permission checks are handled separately.
"""

from __future__ import annotations

from starlette.requests import Request

from app.core.config import Settings
from app.core.errors import ForbiddenError

DEMO_OPERATOR_LABEL = "Demo Operator — simulated"
SEED_ACTOR_LABEL = "Seed history — simulated"
SYSTEM_ACTOR_LABEL = "System"


class DemoActionsDisabledError(ForbiddenError):
    default_code = "DEMO_ACTIONS_DISABLED"


def require_demo_actions(request: Request) -> None:
    """Allow simulated mutations only for synthetic data running in demo mode."""
    settings: Settings = request.app.state.settings
    if settings.app_data_mode != "synthetic":
        raise DemoActionsDisabledError(
            "Demo actions are disabled: synthetic demo data mode is not active."
        )
    if not settings.demo_actions_enabled:
        raise DemoActionsDisabledError(
            "Demo actions are disabled: the server is not running with APP_MODE=demo."
        )
