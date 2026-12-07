"""Configured domain policy (DOMAIN_RULES §19).

The `Policy` dataclass lives in `app.algorithms.types` so pure algorithms can accept it
without importing application code. This module provides the configured instance and its
public serialisation for `meta.policy` in analytics responses.
"""

from __future__ import annotations

from dataclasses import fields
from decimal import Decimal

from starlette.requests import Request

from app.algorithms.types import Policy

DEFAULT_POLICY = Policy()

PolicyValue = float | int | str | bool


def policy_public_dict(policy: Policy) -> dict[str, PolicyValue]:
    """Serialise every policy value; Decimals become JSON numbers."""
    result: dict[str, PolicyValue] = {}
    for item in fields(policy):
        value = getattr(policy, item.name)
        result[item.name] = float(value) if isinstance(value, Decimal) else value
    return result


def get_policy(request: Request) -> Policy:
    policy: Policy = request.app.state.policy
    return policy
