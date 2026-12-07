"""What is actually implemented, so `/api/v1/meta` never advertises unbuilt capabilities.

Lead-owned. Update when a milestone's engine/endpoints are integrated and tested.
"""

from __future__ import annotations

from app.algorithms.enums import AlgorithmVersion, ScenarioEventType

# name -> version, only for engines that are wired to an API and tested.
IMPLEMENTED_ALGORITHMS: dict[str, AlgorithmVersion] = {
    "projection": AlgorithmVersion.PROJECTION,  # M4
    "stockout_forecast": AlgorithmVersion.FORECAST,  # M4
    "expiry": AlgorithmVersion.EXPIRY,  # M5
    "redistribution": AlgorithmVersion.REDISTRIBUTION,  # M6
    "procurement": AlgorithmVersion.PROCUREMENT,  # M6
    "anomaly": AlgorithmVersion.ANOMALY,  # wave 6 (D-052)
    "backtest": AlgorithmVersion.BACKTEST,  # wave 6 (D-052)
    "equity": AlgorithmVersion.EQUITY,  # wave 6 (D-052)
    "strategy": AlgorithmVersion.STRATEGY,  # wave 6 (D-053)
    "scenario": AlgorithmVersion.SCENARIO,  # M9 (D-054)
    "assistant": AlgorithmVersion.ASSISTANT,  # M10 (D-056)
    "consumption_trend": AlgorithmVersion.CONSUMPTION_TREND,  # D-058
}

# Scenario types are advertised only once the simulator (M9) is live.
SUPPORTED_SCENARIO_TYPES: tuple[ScenarioEventType, ...] = tuple(ScenarioEventType)

DATA_NOTICE = (
    "All facilities, medicines, routes, suppliers and records are synthetic. "
    "Dispatch, receipt and ordering are simulated. No clinical advice is given."
)
