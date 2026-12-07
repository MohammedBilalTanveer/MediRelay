"""Settings, Clock and Policy (DOMAIN_RULES C4, §19; DECISIONS D-004)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.algorithms.types import Policy
from app.core.clock import FixedClock, SystemClock, build_clock
from app.core.config import Settings
from app.core.policy import DEFAULT_POLICY, policy_public_dict


def test_cors_origins_accept_comma_separated_string(make_settings: Callable[..., Settings]) -> None:
    settings = make_settings(cors_origins="http://localhost:5173, http://127.0.0.1:5173")
    assert settings.cors_origins == ["http://localhost:5173", "http://127.0.0.1:5173"]


def test_wildcard_cors_rejected(make_settings: Callable[..., Settings]) -> None:
    with pytest.raises(ValidationError):
        make_settings(cors_origins="*")


def test_empty_llm_key_means_not_configured(make_settings: Callable[..., Settings]) -> None:
    settings = make_settings(llm_provider="anthropic", llm_api_key="")
    assert settings.llm_api_key is None
    assert settings.ai_provider_configured is False


def test_fixed_clock_when_business_date_set(make_settings: Callable[..., Settings]) -> None:
    clock = build_clock(make_settings(app_business_date=date(2026, 12, 7)))
    assert isinstance(clock, FixedClock)
    assert clock.today() == date(2026, 12, 7)
    assert clock.is_fixed
    assert clock.now().tzinfo is not None


def test_system_clock_when_no_business_date(make_settings: Callable[..., Settings]) -> None:
    clock = build_clock(make_settings(app_business_date=None))
    assert isinstance(clock, SystemClock)
    assert not clock.is_fixed


def test_policy_defaults_match_domain_rules_section_19() -> None:
    p = DEFAULT_POLICY
    assert (p.adc_weight_30, p.adc_weight_7) == (Decimal("0.7"), Decimal("0.3"))
    assert (p.min_observed_days_7, p.min_observed_days_30, p.min_observed_days_90) == (5, 20, 60)
    assert p.sufficient_completeness_30 == Decimal("0.9")
    assert p.use_imputed_in_adc is False
    assert (p.safety_buffer_days, p.critical_window_days) == (7, 7)
    assert (p.forecast_horizon_days, p.unknown_lead_time_days, p.review_period_days) == (30, 30, 7)
    assert (p.receiving_buffer_days, p.dispatch_handling_days) == (7, 1)
    assert (p.expiry_high_risk_days, p.expiry_window_days) == (30, 90)
    assert (p.redistribution_horizon_days, p.lock_timeout_ms, p.max_scenario_events) == (
        30,
        5000,
        5,
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"adc_weight_30": Decimal("0.8")},  # weights no longer sum to 1
        {"adc_weight_30": Decimal("1.2"), "adc_weight_7": Decimal("-0.2")},
        {"min_observed_days_7": 8},
        {"safety_buffer_days": -1},
        {"sufficient_completeness_30": Decimal("1.5")},
    ],
)
def test_invalid_policy_rejected(overrides: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        Policy(**overrides)  # type: ignore[arg-type]


def test_policy_public_dict_is_json_friendly() -> None:
    public = policy_public_dict(DEFAULT_POLICY)
    assert public["adc_weight_30"] == 0.7
    assert public["receiving_buffer_days"] == 7
    assert all(isinstance(v, (int, float, str, bool)) for v in public.values())
