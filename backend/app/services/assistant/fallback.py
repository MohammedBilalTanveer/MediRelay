"""Deterministic fallback (D-056 §4): keyword intent mapping, tool calls, templated answers.

Answers are populated only from tool output fields; no number is computed here.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from app.services.assistant.tools import ToolResult

ToolRunner = Callable[[str, dict[str, Any]], ToolResult]

SUGGESTED_PROMPTS: tuple[str, ...] = (
    "Give me a network summary.",
    "Which medicines are at critical stockout risk?",
    "Which batches are at risk of expiring unused?",
    "Show redistribution options for the highest-risk item.",
    "What should we procure first?",
    "What if demand doubles for the highest-risk item?",
)

READ_ONLY_NOTE = (
    "This assistant is read-only: it cannot create, approve, reject, dispatch, receive or "
    "cancel anything. Use the Transfers or Procurement pages to act on a proposal."
)
CAVEAT = (
    "Figures are deterministic estimates from synthetic demo data; review them in the linked "
    "page before acting."
)

_ACTION = re.compile(
    r"\b(approve|reject|dispatch|cancel|receive|execute|delete|drop|update|modify|"
    r"create (?:a )?(?:transfer|order|proposal)|place (?:an )?order)\b",
    re.IGNORECASE,
)
_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "scenario",
        re.compile(r"what[- ]?if|scenario|simulat|surge|outage|double|triple|spike", re.IGNORECASE),
    ),
    (
        "redistribution",
        re.compile(r"redistribut|transfer|donor|donat|rebalanc|move stock|surplus", re.IGNORECASE),
    ),
    ("procurement", re.compile(r"procure|reorder|re-order|supplier|purchase|order", re.IGNORECASE)),
    ("expiry", re.compile(r"expir|shelf|wastage|waste|residual", re.IGNORECASE)),
    ("explain", re.compile(r"explain|why|reason|recommend", re.IGNORECASE)),
    (
        "stockout",
        re.compile(
            r"stock-?out|run out|shortage|low stock|days of cover|critical|risk", re.IGNORECASE
        ),
    ),
    ("network_summary", re.compile(r"summary|overview|network|status|how are we", re.IGNORECASE)),
)


def classify_intent(message: str) -> str:
    if _ACTION.search(message):
        return "action_not_supported"
    for intent, pattern in _PATTERNS:
        if pattern.search(message):
            return intent
    return "help"


def _multiplier(message: str) -> float:
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:x|times)\b", message, re.IGNORECASE)
    if m:
        return min(5.0, max(1.1, float(m.group(1))))
    if re.search(r"triple", message, re.IGNORECASE):
        return 3.0
    return 2.0


@dataclass(frozen=True, slots=True)
class FallbackResult:
    intent: str
    answer: str


def _line_risk(i: dict[str, Any]) -> str:
    base = (
        f"{i['medicine']} at {i['facility']}: {i['risk_level']} risk, "
        f"{i['usable_available_quantity']} {i['unit']} usable and available"
    )
    if i.get("projected_stockout_date"):
        base += (
            f", projected stockout {i['projected_stockout_date']} ({i['days_until_stockout']} days)"
        )
    return base + "."


def _bullets(lines: Iterable[str]) -> str:
    return "\n".join(f"• {line}" for line in lines)


def _failed(result: ToolResult) -> str:
    return f"I could not retrieve that data: {result.output.get('error', 'unknown error')}"


def _resolve_pair(
    run: ToolRunner, facility_id: uuid.UUID | None, medicine_id: uuid.UUID | None
) -> tuple[str, str, str] | ToolResult:
    """(facility_id, medicine_id, note); falls back to the highest-risk pair in scope."""
    if facility_id and medicine_id:
        return str(facility_id), str(medicine_id), ""
    args: dict[str, Any] = {"limit": 1}
    if facility_id:
        args["facility_id"] = str(facility_id)
    if medicine_id:
        args["medicine_id"] = str(medicine_id)
    res = run("get_stockout_risks", args)
    if res.is_error or not res.output["items"]:
        return res
    top = res.output["items"][0]
    note = (
        f"No complete facility and medicine selection was given, so I used the highest-risk "
        f"pair in scope: {top['medicine']} at {top['facility']}. "
    )
    return top["facility_id"], top["medicine_id"], note


def _summary(run: ToolRunner, fid: uuid.UUID | None) -> str:
    res = run("get_network_summary", {"facility_id": str(fid)} if fid else {})
    if res.is_error:
        return _failed(res)
    o = res.output
    c = o["stockout_risk_counts"]
    text = (
        f"As of {o['as_of']}, {o['pairs_evaluated']} facility-medicine pairs were evaluated. "
        f"Stockout risk: {c['critical']} critical, {c['high']} high, {c['medium']} medium, "
        f"{c['low']} low, {c['unknown']} unknown. "
        f"{o['expiry_at_risk_batches']} batches are at high or medium expiry risk."
    )
    if o["top_risks"]:
        text += "\n\nMost urgent:\n" + _bullets(_line_risk(i) for i in o["top_risks"][:2])
    return text


def _stockout(run: ToolRunner, fid: uuid.UUID | None, mid: uuid.UUID | None) -> str:
    args: dict[str, Any] = {"limit": 3}
    if fid:
        args["facility_id"] = str(fid)
    if mid:
        args["medicine_id"] = str(mid)
    res = run("get_stockout_risks", args)
    if res.is_error:
        return _failed(res)
    o = res.output
    c = o["stockout_risk_counts"]
    text = (
        f"As of {o['as_of']}: {c['critical']} critical, {c['high']} high, {c['medium']} medium, "
        f"{c['low']} low and {c['unknown']} unknown stockout-risk pairs in scope."
    )
    if o["items"]:
        text += "\n\nHighest risk:\n" + _bullets(_line_risk(i) for i in o["items"])
    else:
        text += " No pairs matched."
    return text


def _expiry(run: ToolRunner, fid: uuid.UUID | None, mid: uuid.UUID | None) -> str:
    args: dict[str, Any] = {"limit": 3}
    if fid:
        args["facility_id"] = str(fid)
    if mid:
        args["medicine_id"] = str(mid)
    res = run("get_expiry_risks", args)
    if res.is_error:
        return _failed(res)
    o = res.output
    text = (
        f"As of {o['as_of']}: {o['total']} batches fall in the {o['window_days']}-day "
        "expiry window."
    )
    for i in o["items"]:
        residual = i["projected_residual_at_expiry"]
        part = (
            f"\n• Batch {i['batch_number']} of {i['medicine']} at {i['facility']} expires on "
            f"{i['expires_on']} ({i['days_to_expiry']} days)"
        )
        if residual is not None:
            part += f", projected residual {residual} {i['unit']}"
        text += part + f", risk {i['risk_level'] or i['assessment_status']}."
    return text


def _redistribution(run: ToolRunner, fid: uuid.UUID | None, mid: uuid.UUID | None) -> str:
    pair = _resolve_pair(run, fid, mid)
    if isinstance(pair, ToolResult):
        return _failed(pair) if pair.is_error else "No facility-medicine pairs were found."
    f, m, note = pair
    res = run("find_redistribution_options", {"recipient_facility_id": f, "medicine_id": m})
    if res.is_error:
        return _failed(res)
    o = res.output
    text = (
        f"{note}As of {o['as_of']}, {o['recipient']} has "
        f"{o['recipient_usable_available_quantity']} "
        f"{o['unit']} of {o['medicine']} usable and available with a gap of {o['recipient_gap']} "
        f"{o['unit']} over {o['horizon_days']} days. {o['feasible_candidates']} of "
        f"{o['candidates_total']} donor candidates are feasible."
    )
    feasible = [c for c in o["candidates"] if c["status"] == "feasible"]
    if feasible:
        c = feasible[0]
        text += (
            f" Top option: {c['donor']} could send {c['transfer_quantity']} {o['unit']}, "
            f"arriving {c['estimated_arrival_date']}."
        )
    else:
        text += " No donor can safely transfer stock right now."
    return text


def _procurement(run: ToolRunner, fid: uuid.UUID | None, mid: uuid.UUID | None) -> str:
    args: dict[str, Any] = {"limit": 3}
    if fid:
        args["facility_id"] = str(fid)
    if mid:
        args["medicine_id"] = str(mid)
    res = run("get_procurement_plan", args)
    if res.is_error:
        return _failed(res)
    o = res.output
    text = f"As of {o['as_of']}: {o['total']} pairs assessed for procurement."
    for i in o["items"]:
        part = f"\n• {i['medicine']} at {i['facility']}: {i['recommendation_status']}"
        if i["suggested_order_quantity"] is not None:
            part += f", suggested order {i['suggested_order_quantity']} {i['unit']}"
            if i["supplier"]:
                part += f" from {i['supplier']}"
            if i["estimated_arrival_date"]:
                part += f", estimated arrival {i['estimated_arrival_date']}"
        text += part + "."
    return text


def _explain(run: ToolRunner, fid: uuid.UUID | None, mid: uuid.UUID | None) -> str:
    pair = _resolve_pair(run, fid, mid)
    if isinstance(pair, ToolResult):
        return _failed(pair) if pair.is_error else "No facility-medicine pairs were found."
    f, m, note = pair
    res = run("explain_recommendation", {"facility_id": f, "medicine_id": m})
    if res.is_error:
        return _failed(res)
    o = res.output
    text = f"{note}{o['explanation']}"
    if o["top_redistribution"]:
        t = o["top_redistribution"]
        text += (
            f" Top redistribution candidate: {t['donor']}, {t['transfer_quantity']} {o['unit']}, "
            f"arriving {t['estimated_arrival_date']}."
        )
    if o["procurement"] and o["procurement"]["suggested_order_quantity"] is not None:
        p = o["procurement"]
        text += f" Procurement suggestion: {p['suggested_order_quantity']} {o['unit']}."
    return text


def _scenario(run: ToolRunner, message: str, fid: uuid.UUID | None, mid: uuid.UUID | None) -> str:
    if re.search(r"outage|closed|closure|shut", message, re.IGNORECASE) and fid:
        args: dict[str, Any] = {"scenario_type": "facility_outage", "facility_id": str(fid)}
        note = ""
    else:
        pair = _resolve_pair(run, fid, mid)
        if isinstance(pair, ToolResult):
            return _failed(pair) if pair.is_error else "No facility-medicine pairs were found."
        f, m, note = pair
        args = {
            "scenario_type": "demand_surge",
            "facility_id": f,
            "medicine_id": m,
            "multiplier": _multiplier(message),
        }
    res = run("run_scenario_simulation", args)
    if res.is_error:
        return _failed(res)
    o = res.output
    b, s = o["risk_counts_baseline"], o["risk_counts_scenario"]
    return (
        f"{note}Simulation only, nothing was saved or changed. Event: {o['event_summary']}. "
        f"{o['changed_pairs']} of {o['pairs_evaluated']} pairs change risk and "
        f"{o['newly_critical_or_high']} become newly critical or high. Critical pairs: "
        f"{b['critical']} baseline vs {s['critical']} scenario; high: {b['high']} vs {s['high']}."
    )


def run_fallback(
    run: ToolRunner, message: str, facility_id: uuid.UUID | None, medicine_id: uuid.UUID | None
) -> FallbackResult:
    intent = classify_intent(message)
    body: str
    if intent == "action_not_supported":
        body = READ_ONLY_NOTE
    elif intent == "network_summary":
        body = _summary(run, facility_id)
    elif intent == "stockout":
        body = _stockout(run, facility_id, medicine_id)
    elif intent == "expiry":
        body = _expiry(run, facility_id, medicine_id)
    elif intent == "redistribution":
        body = _redistribution(run, facility_id, medicine_id)
    elif intent == "procurement":
        body = _procurement(run, facility_id, medicine_id)
    elif intent == "explain":
        body = _explain(run, facility_id, medicine_id)
    elif intent == "scenario":
        body = _scenario(run, message, facility_id, medicine_id)
    else:
        body = (
            "I can summarise stockout and expiry risk, list redistribution and procurement "
            "options, explain a recommendation and run read-only what-if simulations. "
            "Try one of the suggested prompts."
        )
    if intent not in ("help", "action_not_supported"):
        body = f"{body}\n\n{CAVEAT}"
    return FallbackResult(intent, body)
