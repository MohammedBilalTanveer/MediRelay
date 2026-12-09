"""M9 scenario simulator API (API_CONTRACT 3.14, DOMAIN_RULES 16): isolation, events, SC7."""

# ruff: noqa: F811, F401
from __future__ import annotations

import uuid
from typing import Any

from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.db.session import Database
from app.models import IncomingShipment, TransportRoute
from tests.integration.conftest import CREATOR_LABEL, authenticated_test_client
from tests.integration.workflow_support import (
    batch_ids,
    client,
    fid,
    make_settings,
    mid,
    seeded,
)

RISK_RANK = {"critical": 0, "high": 1, "medium": 2, "unknown": 3, "low": 4}
Json = dict[str, Any]


def run(client: TestClient, events: list[Json], name: str = "Test scenario", **kw: Any) -> Any:
    return client.post("/api/v1/simulations/run", json={"name": name, "events": events, **kw})


def comparison(client: TestClient, scenario_id: str) -> Json:
    response = client.get(f"/api/v1/simulations/{scenario_id}/comparison")
    assert response.status_code == 200, response.text
    body: Json = response.json()
    return body


def live_fingerprint(db: Database) -> tuple[Any, ...]:
    with db.session() as session:
        counts = tuple(
            session.scalar(text("SELECT count(*) FROM " + t))  # noqa: S608
            for t in (
                "inventory_batches",
                "inventory_movements",
                "transfer_proposals",
                "stock_reservations",
                "incoming_shipments",
                "procurement_proposals",
            )
        )
        sums = session.execute(
            text(
                "SELECT COALESCE(SUM(on_hand_quantity),0), COALESCE(SUM(reserved_quantity),0) "
                "FROM inventory_batches"
            )
        ).one()
        shipments = session.execute(
            text(
                "SELECT md5(string_agg(id::text || expected_arrival_date::text || status, ',' "
                "ORDER BY id)) FROM incoming_shipments"
            )
        ).scalar()
        batches = session.execute(
            text(
                "SELECT md5(string_agg(id::text || status || on_hand_quantity::text, ',' "
                "ORDER BY id)) FROM inventory_batches"
            )
        ).scalar()
        routes = session.execute(
            text(
                "SELECT md5(string_agg(id::text || status || transit_days::text, ',' ORDER BY id)) "
                "FROM transport_routes"
            )
        ).scalar()
        return (*counts, tuple(sums), shipments, batches, routes)


def surge(fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID], m: float = 2.0) -> Json:
    return {
        "type": "demand_surge",
        "facility_id": str(fid["NV-CHC04"]),
        "medicine_id": str(mid["AMX-500-CAP"]),
        "multiplier": m,
    }


def pair_row(cmp: Json, facility: str, medicine: str) -> Json | None:
    for row in cmp["changed_pairs"]:
        if row["facility"]["code"] == facility and row["medicine"]["code"] == medicine:
            found: Json = row
            return found
    return None


def test_demand_surge_never_lowers_risk_and_keeps_live_data(
    client: TestClient, seeded: Database, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    before = live_fingerprint(seeded)
    response = run(client, [surge(fid, mid, 1.5)], horizon_days=14)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["algorithm_version"] == "scenario-1.0.0"
    assert body["live_inventory_unchanged"] is True
    assert body["simulation_label"] == "SIMULATION ONLY — live inventory unchanged"
    assert len(body["snapshot_sha256"]) == 64 and body["horizon_days"] == 14
    assert body["event_types"] == ["demand_surge"]

    cmp = comparison(client, body["id"])
    assert cmp["meta"]["algorithm_version"] == "scenario-1.0.0"
    base, scen = cmp["risk_counts"]["baseline"], cmp["risk_counts"]["scenario"]
    assert sum(base.values()) == sum(scen.values()) == cmp["summary"]["pairs_evaluated"]
    assert scen["critical"] >= base["critical"]  # a surge can only worsen risk
    for row in cmp["changed_pairs"]:
        assert RISK_RANK[row["scenario_risk"]] <= RISK_RANK[row["baseline_risk"]]
    amx = next(m for m in cmp["per_medicine"] if m["medicine"]["code"] == "AMX-500-CAP")
    assert amx["scenario_unmet_units"] >= amx["baseline_unmet_units"] > 0
    assert live_fingerprint(seeded) == before


def test_supplier_delay_shifts_inbound_only_in_the_scenario(
    client: TestClient, seeded: Database
) -> None:
    with seeded.session() as session:
        shipment = session.scalars(
            select(IncomingShipment).where(IncomingShipment.reference_code == "SHP-2026-0001")
        ).one()
        shipment_id = str(shipment.id)
    before = live_fingerprint(seeded)
    response = run(
        client, [{"type": "supplier_delay", "shipment_id": shipment_id, "delay_days": 60}]
    )
    assert response.status_code == 201, response.text
    cmp = comparison(client, response.json()["id"])
    met = next(m for m in cmp["per_medicine"] if m["medicine"]["code"] == "MET-500-TAB")
    assert met["scenario_unmet_units"] >= met["baseline_unmet_units"]
    for row in cmp["changed_pairs"]:
        assert RISK_RANK[row["scenario_risk"]] <= RISK_RANK[row["baseline_risk"]]
    assert live_fingerprint(seeded) == before


def test_facility_outage_removes_facility_as_donor(
    client: TestClient, seeded: Database, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    live = client.get(
        "/api/v1/redistribution/options",
        params={
            "recipient_facility_id": str(fid["NV-CHC04"]),
            "medicine_id": str(mid["AMX-500-CAP"]),
        },
    ).json()
    donor = next(c for c in live["candidates"] if c["status"] == "feasible")["donor"]
    before = live_fingerprint(seeded)
    response = run(client, [{"type": "facility_outage", "facility_id": donor["id"]}])
    assert response.status_code == 201, response.text
    cmp = comparison(client, response.json()["id"])
    row = pair_row(cmp, "NV-CHC04", "AMX-500-CAP")
    assert row is not None
    assert row["baseline_recommended_action"]["donor"]["id"] == donor["id"]
    scen_donor = row["recommended_action"]["donor"]
    assert scen_donor is None or scen_donor["id"] != donor["id"]
    for r in cmp["changed_pairs"]:
        d = r["recommended_action"]["donor"]
        assert d is None or d["id"] != donor["id"]
    assert live_fingerprint(seeded) == before


def test_batch_recall_makes_batch_unusable_in_scenario_only(
    client: TestClient, seeded: Database, mid: dict[str, uuid.UUID]
) -> None:
    batch = batch_ids(seeded, "NV-CHC04", "AMX-500-CAP")[0]
    before = live_fingerprint(seeded)
    response = run(client, [{"type": "batch_recall", "batch_id": str(batch)}])
    assert response.status_code == 201, response.text
    cmp = comparison(client, response.json()["id"])
    row = pair_row(cmp, "NV-CHC04", "AMX-500-CAP")
    assert row is not None
    assert row["baseline_days_of_cover"] and row["baseline_days_of_cover"] > 0
    assert row["scenario_days_of_cover"] == 0
    assert row["scenario_risk"] == "critical"
    assert row["scenario_unmet_units"] > row["baseline_unmet_units"]
    assert live_fingerprint(seeded) == before
    live = client.get(f"/api/v1/inventory/batches/{batch}")
    assert live.status_code in (200, 404)  # route optional; fingerprint above is authoritative


def test_route_disruption_unavailable_and_delay(
    client: TestClient, seeded: Database, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    live = client.get(
        "/api/v1/redistribution/options",
        params={
            "recipient_facility_id": str(fid["NV-CHC04"]),
            "medicine_id": str(mid["AMX-500-CAP"]),
        },
    ).json()
    top = next(c for c in live["candidates"] if c["status"] == "feasible")
    route_id = top["route_id"]
    before = live_fingerprint(seeded)
    response = run(
        client, [{"type": "route_disruption", "route_id": route_id, "mode": "unavailable"}]
    )
    assert response.status_code == 201, response.text
    cmp = comparison(client, response.json()["id"])
    row = pair_row(cmp, "NV-CHC04", "AMX-500-CAP")
    assert row is not None
    assert row["baseline_recommended_action"]["donor"]["id"] == top["donor"]["id"]
    scen_donor = row["recommended_action"]["donor"]
    assert scen_donor is None or scen_donor["id"] != top["donor"]["id"]

    delayed = run(
        client,
        [{"type": "route_disruption", "route_id": route_id, "mode": "delay", "extra_days": 30}],
    )
    assert delayed.status_code == 201, delayed.text
    assert live_fingerprint(seeded) == before
    with seeded.session() as session:
        route = session.get(TransportRoute, uuid.UUID(route_id))
        assert route is not None and route.status == "available"


def test_same_input_is_hash_stable(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    first = run(client, [surge(fid, mid)]).json()
    second = run(client, [surge(fid, mid)], name="Another name").json()
    assert first["id"] != second["id"]
    assert first["snapshot_sha256"] == second["snapshot_sha256"]
    assert first["results_sha256"] == second["results_sha256"]
    assert (
        comparison(client, first["id"])["changed_pairs"]
        == comparison(client, second["id"])["changed_pairs"]
    )


def test_list_detail_and_errors(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    assert client.get("/api/v1/simulations").json()["total"] == 0
    a = run(client, [surge(fid, mid)], name="First run").json()
    b = run(client, [{"type": "facility_outage", "facility_id": str(fid["NV-DH02"])}]).json()
    listing = client.get("/api/v1/simulations", params={"page_size": 1}).json()
    assert listing["total"] == 2 and listing["page_size"] == 1
    assert listing["items"][0]["id"] == b["id"]  # newest first
    detail = client.get(f"/api/v1/simulations/{a['id']}")
    assert detail.status_code == 200
    assert detail.json()["events"][0]["type"] == "demand_surge"
    assert detail.json()["created_source"] == "demo_ui"
    audit = client.get("/api/v1/audit-logs", params={"action": "SCENARIO_RUN_CREATED"}).json()
    assert audit["total"] == 2
    assert audit["items"][0]["actor_label"] == CREATOR_LABEL
    missing = str(uuid.uuid4())
    assert client.get(f"/api/v1/simulations/{missing}").status_code == 404
    assert client.get(f"/api/v1/simulations/{missing}/comparison").status_code == 404


def test_validation_and_unknown_ids(
    client: TestClient, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    ok = surge(fid, mid)
    assert run(client, []).status_code == 422
    assert run(client, [ok] * 6).status_code == 422
    assert run(client, [surge(fid, mid, 9.0)]).status_code == 422
    assert run(client, [ok], name="ab").status_code == 422
    assert run(client, [ok], horizon_days=3).status_code == 422
    assert run(client, [ok, ok]).status_code == 422  # duplicate target
    route = {"type": "route_disruption", "route_id": str(uuid.uuid4()), "mode": "delay"}
    assert run(client, [route]).status_code == 404  # unknown id
    bad = {"type": "facility_outage", "facility_id": str(uuid.uuid4())}
    unknown = run(client, [bad])
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "NOT_FOUND"
    assert run(client, [{"type": "nope"}]).status_code == 422


def test_route_delay_requires_extra_days(client: TestClient, seeded: Database) -> None:
    with seeded.session() as session:
        route_id = str(session.scalars(select(TransportRoute)).first().id)  # type: ignore[union-attr]
    response = run(client, [{"type": "route_disruption", "route_id": route_id, "mode": "delay"}])
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_readonly_mode_blocks_runs_and_proposals_but_allows_reads(
    seeded: Database,
    test_database_url: str,
    client: TestClient,
    fid: dict[str, uuid.UUID],
    mid: dict[str, uuid.UUID],
) -> None:
    from app.main import create_app

    created = run(client, [surge(fid, mid)]).json()
    readonly = authenticated_test_client(
        TestClient(
            create_app(make_settings(test_database_url, mode="readonly"), database=seeded),
            raise_server_exceptions=False,
        )
    )
    denied = run(readonly, [surge(fid, mid)])
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "DEMO_ACTIONS_DISABLED"
    proposal = readonly.post(
        f"/api/v1/simulations/{created['id']}/proposals",
        json={
            "recipient_facility_id": str(fid["NV-CHC04"]),
            "medicine_id": str(mid["AMX-500-CAP"]),
            "donor_facility_id": str(fid["NV-DH02"]),
        },
    )
    assert proposal.status_code == 403
    assert readonly.get("/api/v1/simulations").status_code == 200
    assert readonly.get(f"/api/v1/simulations/{created['id']}").status_code == 200
    assert readonly.get(f"/api/v1/simulations/{created['id']}/comparison").status_code == 200


def test_proposal_from_scenario_revalidates_on_live_data(
    client: TestClient, seeded: Database, fid: dict[str, uuid.UUID], mid: dict[str, uuid.UUID]
) -> None:
    scenario = run(client, [surge(fid, mid)]).json()
    live = client.get(
        "/api/v1/redistribution/options",
        params={
            "recipient_facility_id": str(fid["NV-CHC04"]),
            "medicine_id": str(mid["AMX-500-CAP"]),
        },
    ).json()
    donor = next(c for c in live["candidates"] if c["status"] == "feasible")
    body = {
        "recipient_facility_id": str(fid["NV-CHC04"]),
        "medicine_id": str(mid["AMX-500-CAP"]),
        "donor_facility_id": donor["donor"]["id"],
    }
    created = client.post(f"/api/v1/simulations/{scenario['id']}/proposals", json=body)
    assert created.status_code == status.HTTP_201_CREATED, created.text
    detail = created.json()
    assert detail["status"] == "proposed"
    # Quantity comes from the live engine, not from the scenario result.
    assert detail["proposed_quantity"] == donor["transfer_quantity"]

    # A donor that is infeasible on live data is refused with 422.
    rejected = next(c for c in live["candidates"] if c["status"] == "rejected")
    bad = client.post(
        f"/api/v1/simulations/{scenario['id']}/proposals",
        json={**body, "donor_facility_id": rejected["donor"]["id"]},
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "PROPOSAL_VALIDATION_FAILED"
    missing = client.post(f"/api/v1/simulations/{uuid.uuid4()}/proposals", json=body)
    assert missing.status_code == 404
