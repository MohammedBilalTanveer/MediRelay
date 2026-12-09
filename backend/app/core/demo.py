"""No-login demo boundary (IMPLEMENTATION_PLAN §13, DECISIONS D-044).

There are no accounts. State-changing demo actions (simulated approvals, dispatch, receipt,
demo reset) run only when `APP_MODE=demo`, against the seeded synthetic dataset, and are
attributed to a static label, never to a verified person.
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
    """Dependency for every state-changing endpoint: 403 DEMO_ACTIONS_DISABLED unless demo."""
    settings: Settings = request.app.state.settings
    if settings.app_data_mode != "synthetic":
        raise DemoActionsDisabledError(
            "Demo actions are disabled: synthetic demo data mode is not active."
        )
    if not settings.demo_actions_enabled:
        raise DemoActionsDisabledError(
            "Demo actions are disabled: the server is not running with APP_MODE=demo."
        )
