"""ORM models. Importing this package registers every table on `Base.metadata`.

Schema: docs/ARCHITECTURE.md §3. The `forecasts` cache table is deferred to P1 (D-025).
"""

from app.db.base import Base
from app.models.inventory import (
    ConsumptionRecord,
    IncomingShipment,
    InventoryBatch,
    InventoryMovement,
)
from app.models.reference import (
    Facility,
    Medicine,
    RoleRecord,
    Supplier,
    SupplierLeadTime,
    TransportRoute,
    User,
)
from app.models.workflow import (
    AuditLog,
    ProcurementProposal,
    ScenarioRun,
    StockReservation,
    TransferItem,
    TransferProposal,
)

__all__ = [
    "AuditLog",
    "Base",
    "ConsumptionRecord",
    "Facility",
    "IncomingShipment",
    "InventoryBatch",
    "InventoryMovement",
    "Medicine",
    "ProcurementProposal",
    "RoleRecord",
    "ScenarioRun",
    "StockReservation",
    "Supplier",
    "SupplierLeadTime",
    "TransferItem",
    "TransferProposal",
    "TransportRoute",
    "User",
]
