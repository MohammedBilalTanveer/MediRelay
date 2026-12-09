from __future__ import annotations

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import cast
from unittest.mock import Mock

import pytest

from app.core.actors import ActorContext, require_independent_reviewer
from app.core.errors import ConflictError, NotFoundError
from app.core.permissions import ROLE_PERMISSIONS
from app.models import ScenarioRun
from app.services.audit import write_audit
from app.services.simulations.queries import get_run


def test_organization_admin_has_scoped_user_management_not_operational_mutations() -> None:
    permissions = set(ROLE_PERMISSIONS["organization_admin"])

    assert {
        "user.read",
        "user.approve",
        "user.role.assign",
        "user.membership.assign",
    }.issubset(permissions)
    assert not {
        "facility.manage",
        "inventory.adjust",
        "transfer.proposal.approve",
        "procurement.order",
        "simulation.run",
        "demo.reset",
    }.intersection(permissions)


def test_logistics_role_can_fulfill_but_not_approve_workflows() -> None:
    permissions = set(ROLE_PERMISSIONS["logistics_officer"])

    assert {"transfer.dispatch", "transfer.receive", "procurement.receive"}.issubset(permissions)
    assert not {
        "transfer.proposal.approve",
        "procurement.proposal.approve",
        "procurement.order",
    }.intersection(permissions)


def test_separation_of_duties_rejects_creator_and_missing_creator() -> None:
    creator_id = uuid.uuid4()
    actor = ActorContext(
        user_id=creator_id,
        display_name="Operator",
        role_code="approver",
        organization_ids=frozenset(),
        facility_ids=frozenset(),
    )

    for creator in (None, creator_id):
        with pytest.raises(ConflictError) as error:
            require_independent_reviewer(creator, actor, "transfer")
        assert error.value.code == "SEPARATION_OF_DUTIES"


def test_separation_of_duties_accepts_a_different_reviewer() -> None:
    actor = ActorContext(
        user_id=uuid.uuid4(),
        display_name="Reviewer",
        role_code="approver",
        organization_ids=frozenset(),
        facility_ids=frozenset(),
    )

    require_independent_reviewer(uuid.uuid4(), actor, "transfer")


def test_audit_record_captures_authenticated_actor_and_scope() -> None:
    actor_id = uuid.uuid4()
    organization_id = uuid.uuid4()
    facility_id = uuid.uuid4()
    actor = ActorContext(
        user_id=actor_id,
        display_name="Operator\nInjected",
        role_code="logistics_officer",
        organization_ids=frozenset({organization_id}),
        facility_ids=frozenset({facility_id}),
    )
    session = Mock()
    session.info = {}
    clock = Mock()
    clock.now.return_value = datetime(2026, 12, 7, tzinfo=UTC)

    write_audit(
        session,
        clock,
        action="TEST",
        entity_type="test",
        entity_id=uuid.uuid4(),
        before=None,
        after=None,
        actor=actor,
    )

    audit = session.add.call_args.args[0]
    assert audit.actor_user_id == actor_id
    assert audit.actor_role_code == "logistics_officer"
    assert audit.scope_organization_ids == [str(organization_id)]
    assert audit.scope_facility_ids == [str(facility_id)]
    assert "\n" not in audit.actor_label


def test_non_admin_cannot_read_scenario_snapshot_after_scope_is_revoked() -> None:
    user_id = uuid.uuid4()
    facility_id = uuid.uuid4()
    scenario_id = uuid.uuid4()
    actor = ActorContext(
        user_id=user_id,
        display_name="Facility Operator",
        role_code="viewer",
        organization_ids=frozenset(),
        facility_ids=frozenset(),
    )
    run = cast(
        ScenarioRun,
        SimpleNamespace(
            id=scenario_id,
            created_by_user_id=user_id,
            input_parameters={"scope_facility_ids": [str(facility_id)]},
        ),
    )
    session = Mock()
    session.get.return_value = run

    with pytest.raises(NotFoundError):
        get_run(session, scenario_id, actor, facility_ids=frozenset())


def test_scenario_owner_can_read_while_saved_facilities_remain_in_scope() -> None:
    user_id = uuid.uuid4()
    facility_id = uuid.uuid4()
    scenario_id = uuid.uuid4()
    actor = ActorContext(
        user_id=user_id,
        display_name="Facility Operator",
        role_code="viewer",
        organization_ids=frozenset(),
        facility_ids=frozenset({facility_id}),
    )
    run = cast(
        ScenarioRun,
        SimpleNamespace(
            id=scenario_id,
            created_by_user_id=user_id,
            input_parameters={"scope_facility_ids": [str(facility_id)]},
        ),
    )
    session = Mock()
    session.get.return_value = run

    assert get_run(session, scenario_id, actor, facility_ids=actor.facility_ids) is run
