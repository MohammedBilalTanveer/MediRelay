"""Shared request dependencies: DB session, clock and policy. There is no authentication (D-044)."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.algorithms.types import Policy
from app.core.clock import Clock, get_clock
from app.core.demo import require_demo_actions
from app.core.policy import get_policy
from app.db.session import get_db

DbSession = Annotated[Session, Depends(get_db)]
ClockDep = Annotated[Clock, Depends(get_clock)]
PolicyDep = Annotated[Policy, Depends(get_policy)]
# Add to every state-changing route: 403 DEMO_ACTIONS_DISABLED unless APP_MODE=demo.
DemoActions = Depends(require_demo_actions)
