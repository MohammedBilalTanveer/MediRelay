"""Scenario-specific seed state (docs/SEED_DATA_SPEC.md §3).

Scenario pairs use constant daily consumption so the expected outcomes can be hand-checked.
Worked numbers (business date D, Policy defaults, SUP-A lead 14 d, SUP-C lead 10 d):

S1  CHC04 x AMX: 150 usable, ADC 60 -> stockout D+2 (critical). Gap(30 d) = 1650.
    DH02 x AMX: 4000 usable, ADC 90, protected 90x21 = 1890, surplus 2110; route 1 d -> A = D+2.
S2  CHC05 x PCM: 300 usable, ADC 100 -> stockout D+3, gap 2700. DH03: 2000 usable, ADC 70,
    protected 1470, surplus 530 -> PARTIAL_COVERAGE. RH01: 3000 usable, ADC 150,
    protected 3150 > usable -> DONOR_PROTECTED_STOCK_BREACH. DH02 -> CHC05 route unavailable.
S3  RH01 x OXY batch A: 400 units expiring D+28, ADC 5 -> 140 consumed, residual 260 (high).
    DH02 x OXY: 60 usable, ADC 10 -> stockout D+6. CHC05 has demand but no cold storage.
S4  DH03 x MET: only batch expires D+6; route DH03 -> DH02 is 2 d -> A = D+3; D+6 <= A+7.
S5  DH02 x MET: 300 usable, ADC 50, confirmed 1000 at D+4 -> stockout D+26 (medium);
    +20 d supplier delay -> stockout D+6 (critical). A delayed 500 arrives D+40.
S6  DH03 x INS: 20 usable, ADC 6 -> stockout D+3. RH01 protected 12x17 = 204 > 200;
    PHC06 temporarily closed; CMS07's only batch fully reserved by TRF-2026-0004.
S7  RH01 x CRO: 400 usable, ADC 50, gap 1100. Surpluses DH02 400, CMS07 350, CHC04 300.
S8  DH02 x SAL: one recalled batch + one available batch.
S9  CHC05 x ZNC: 3 observed days in 30; CHC04 x ENA: 90 observed zero days;
    RH01 x AML: 4 imputed days in the last 30.
S10 CMS07 x ALU: 600 available, ADC 5, protected 105, surplus 495; two proposed transfers of
    400 (to CHC04 and CHC05) -> only one can be approved.

Southmoor / Tidewater (SEED_DATA_SPEC §2a, D-060):
S11 SM-CHC03 x AMX: 120 usable, ADC 40 -> stockout D+3. SM-RH01: 5000 usable, ADC 60,
    protected 1260 -> eligible donor. SM-DH02: 900 usable, ADC 45, protected 945 -> blocked.
S12 TW-CHC02 x PCM: 160 usable, ADC 80 -> stockout D+2. TW-CMS04: 3500 usable, ADC 30 ->
    eligible donor; TW-DH01: 2600 usable, ADC 90 -> smaller surplus.
S13 SM-DH02 x ORS: 180 usable, ADC 36 -> stockout D+5; SM-RH01 x ORS donor 3000, ADC 25.
S14 TW-DH01 x OXY: 40 usable, ADC 8 -> stockout D+5. TW-CMS04 holds 300 OXY expiring D+35
    (ADC 2) -> near-expiry stock a cold-chain donor can redistribute.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.algorithms.enums import BatchStatus, ShipmentStatus, TransferStatus

ConsumptionPattern = Literal["constant", "sparse", "imputed"]


@dataclass(frozen=True, slots=True)
class BatchSpec:
    key: str
    quantity: int  # on-hand at the business date (after seeded history)
    expires_in_days: int
    status: BatchStatus = BatchStatus.AVAILABLE


@dataclass(frozen=True, slots=True)
class PairSpec:
    facility: str
    medicine: str
    daily: int  # constant daily consumption (observed)
    batches: tuple[BatchSpec, ...] = ()
    pattern: ConsumptionPattern = "constant"


def _b(
    key: str, quantity: int, expires_in_days: int, status: BatchStatus = BatchStatus.AVAILABLE
) -> BatchSpec:
    return BatchSpec(key, quantity, expires_in_days, status)


EXPLICIT_PAIRS: tuple[PairSpec, ...] = (
    # S1 critical shortage with eligible donor
    PairSpec("NV-CHC04", "AMX-500-CAP", 60, (_b("A", 150, 200),)),
    PairSpec("NV-DH02", "AMX-500-CAP", 90, (_b("A", 1500, 120), _b("B", 2500, 400))),
    # S2 protected reserve blocks full transfer
    PairSpec("NV-CHC05", "PCM-500-TAB", 100, (_b("A", 300, 250),)),
    PairSpec("NV-DH03", "PCM-500-TAB", 70, (_b("A", 2000, 300),)),
    PairSpec("NV-RH01", "PCM-500-TAB", 150, (_b("A", 1200, 150), _b("B", 1800, 380))),
    PairSpec("NV-CHC04", "PCM-500-TAB", 40, (_b("A", 700, 260),)),
    PairSpec("NV-CMS07", "PCM-500-TAB", 50, (_b("A", 2500, 320),)),
    # S3 near-expiry batch another facility can use
    PairSpec("NV-RH01", "OXY-10-INJ", 5, (_b("A", 400, 28), _b("B", 300, 400))),
    PairSpec("NV-DH02", "OXY-10-INJ", 10, (_b("A", 60, 300),)),
    PairSpec("NV-CHC05", "OXY-10-INJ", 2),  # demand only: no cold storage at CHC05
    # S4 / S5 expiry before arrival; supplier delay
    PairSpec("NV-DH02", "MET-500-TAB", 50, (_b("A", 300, 240),)),
    PairSpec("NV-DH03", "MET-500-TAB", 20, (_b("A", 500, 6),)),
    # S6 no feasible donor -> procurement only
    PairSpec("NV-DH03", "INS-HUM-100", 6, (_b("A", 20, 150),)),
    PairSpec("NV-RH01", "INS-HUM-100", 12, (_b("A", 200, 180),)),
    PairSpec("NV-PHC06", "INS-HUM-100", 3, (_b("A", 100, 200),)),
    PairSpec("NV-CMS07", "INS-HUM-100", 4, (_b("A", 300, 210),)),
    PairSpec("NV-CHC04", "INS-HUM-100", 5),  # demand only; conditional inbound TRF-2026-0004
    # S7 multiple donors
    PairSpec("NV-RH01", "CRO-1G-INJ", 50, (_b("A", 400, 220),)),
    PairSpec("NV-DH02", "CRO-1G-INJ", 20, (_b("A", 820, 260),)),
    PairSpec("NV-CHC04", "CRO-1G-INJ", 10, (_b("A", 510, 300),)),
    PairSpec("NV-CMS07", "CRO-1G-INJ", 15, (_b("A", 665, 280),)),
    # S8 recall
    PairSpec(
        "NV-DH02",
        "SAL-100-INH",
        4,
        (_b("R", 120, 300, BatchStatus.RECALLED), _b("A", 200, 400)),
    ),
    # S9 missing / zero / imputed history
    PairSpec("NV-CHC05", "ZNC-20-DTB", 0, (_b("A", 150, 260),), pattern="sparse"),
    PairSpec("NV-CHC04", "ENA-5-TAB", 0, (_b("A", 200, 75),)),
    PairSpec(
        "NV-RH01", "AML-5-TAB", 45, (_b("A", 2000, 200), _b("B", 2500, 500)), pattern="imputed"
    ),
    # S10 competing proposals for the same stock
    PairSpec("NV-CMS07", "ALU-20-120", 5, (_b("A", 600, 300),)),
    PairSpec("NV-CHC04", "ALU-20-120", 20, (_b("A", 100, 250),)),
    PairSpec("NV-CHC05", "ALU-20-120", 20, (_b("A", 80, 250),)),
    # Additional coverage
    PairSpec("NV-CHC04", "ORS-SACH", 20, (_b("X", 80, -3), _b("A", 300, 200))),
    PairSpec(
        "NV-RH01",
        "RL-500-INF",
        30,
        (_b("Q", 200, 300, BatchStatus.QUARANTINED), _b("A", 1500, 400)),
    ),
    PairSpec("NV-CHC05", "MGS-500-INJ", 2, (_b("A", 60, 400),)),
    # S11 Southmoor critical shortage with one eligible and one protected donor
    PairSpec("SM-CHC03", "AMX-500-CAP", 40, (_b("A", 120, 210),)),
    PairSpec("SM-RH01", "AMX-500-CAP", 60, (_b("A", 2000, 180), _b("B", 3000, 420))),
    PairSpec("SM-DH02", "AMX-500-CAP", 45, (_b("A", 900, 260),)),
    # S12 Tidewater critical shortage with two donors
    PairSpec("TW-CHC02", "PCM-500-TAB", 80, (_b("A", 160, 240),)),
    PairSpec("TW-CMS04", "PCM-500-TAB", 30, (_b("A", 3500, 330),)),
    PairSpec("TW-DH01", "PCM-500-TAB", 90, (_b("A", 2600, 300),)),
    # S13 Southmoor high-risk ORS shortage
    PairSpec("SM-DH02", "ORS-SACH", 36, (_b("A", 180, 220),)),
    PairSpec("SM-RH01", "ORS-SACH", 25, (_b("A", 3000, 310),)),
    # S14 Tidewater cold-chain shortage; donor holds near-expiry stock
    PairSpec("TW-DH01", "OXY-10-INJ", 8, (_b("A", 40, 280),)),
    PairSpec("TW-CMS04", "OXY-10-INJ", 2, (_b("A", 300, 35), _b("B", 200, 380))),
)

# S9: (days before D -> observed quantity); other days in the last 14 are explicit `missing`.
SPARSE_OBSERVED: dict[int, int] = {3: 12, 9: 15, 17: 10}
SPARSE_MISSING_DAYS = 14
# S9: days before D recorded as `imputed` for the imputed pattern.
IMPUTED_DAYS: tuple[int, ...] = (4, 11, 19, 26)

# Medicines a facility does not stock generically (beyond the explicit pairs above).
CLINIC_EXCLUDED_MEDICINES = ("MGS-500-INJ", "GEN-40-INJ", "RL-500-INF")

# SEED_DATA_SPEC §5a (D-052): demand anomalies for the anomaly view. On each generic pair the
# noisy quantity of `drop` days-ago is moved onto `spike` days-ago (drop becomes 0). Both days
# sit inside the 30-day window and outside the 7-day window, so every ADC window total - and
# therefore every forecast and pinned risk outcome - is unchanged.
DEMAND_ANOMALIES: tuple[tuple[str, str, int, int], ...] = (
    # (facility, medicine, spike_days_ago, drop_days_ago)
    ("NV-RH01", "ORS-SACH", 12, 19),
    ("NV-DH03", "AMX-500-CAP", 9, 23),
    ("NV-DH02", "IBU-400-TAB", 15, 26),
    ("NV-CMS07", "FEF-TAB", 20, 10),
    ("SM-RH01", "PCM-500-TAB", 14, 22),
    ("TW-CMS04", "IBU-400-TAB", 11, 25),
)
EXPLICIT_ONLY_MEDICINES = ("INS-HUM-100", "CRO-1G-INJ")  # S6/S7 need controlled holders

# No supplier lead time for this pair -> LEAD_TIME_UNKNOWN (SEED_DATA_SPEC §3 extras).
NO_LEAD_TIME_PAIRS: frozenset[tuple[str, str]] = frozenset({("NV-CHC05", "MGS-500-INJ")})
# A lead-time row whose validity ended before D (L1 must ignore it).
EXPIRED_LEAD_TIME = ("SUP-B", "NV-DH02", "MET-500-TAB", 7)


@dataclass(frozen=True, slots=True)
class ShipmentSpec:
    reference_code: str
    facility: str
    medicine: str
    supplier: str
    quantity: int
    arrival_in_days: int
    status: ShipmentStatus


SHIPMENTS: tuple[ShipmentSpec, ...] = (
    ShipmentSpec("SHP-2026-0001", "NV-DH02", "MET-500-TAB", "SUP-A", 1000, 4,
                 ShipmentStatus.CONFIRMED),
    ShipmentSpec("SHP-2026-0002", "NV-DH02", "MET-500-TAB", "SUP-A", 500, 40,
                 ShipmentStatus.DELAYED),
    ShipmentSpec("SHP-2026-0003", "NV-CHC05", "PCM-500-TAB", "SUP-A", 600, -2,
                 ShipmentStatus.CONFIRMED),  # overdue
    ShipmentSpec("SHP-2026-0004", "NV-RH01", "CRO-1G-INJ", "SUP-A", 1000, 10,
                 ShipmentStatus.PLANNED),
    ShipmentSpec("SHP-2026-0005", "NV-DH03", "FEF-TAB", "SUP-A", 2000, 5,
                 ShipmentStatus.CANCELLED),
    ShipmentSpec("SHP-2026-0006", "NV-RH01", "FEF-TAB", "SUP-A", 3000, 9,
                 ShipmentStatus.CONFIRMED),
    ShipmentSpec("SHP-2026-0007", "NV-DH03", "OMP-20-CAP", "SUP-B", 300, 6,
                 ShipmentStatus.CONFIRMED),
    ShipmentSpec("SHP-2026-0008", "NV-CHC04", "ORS-SACH", "SUP-A", 500, 3,
                 ShipmentStatus.CONFIRMED),
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class TransferSpec:
    code: str
    donor: str
    recipient: str
    medicine: str
    donor_batch_key: str
    quantity: int
    status: TransferStatus
    created_days_ago: int
    reviewed_days_ago: int | None = None
    dispatched_days_ago: int | None = None
    received_days_ago: int | None = None
    status_reason: str | None = None


TRANSFERS: tuple[TransferSpec, ...] = (
    TransferSpec("TRF-2026-0001", "NV-CMS07", "NV-DH03", "IBU-400-TAB", "A", 300,
                 TransferStatus.RECEIVED_SIMULATED, 24,
                 reviewed_days_ago=23, dispatched_days_ago=21, received_days_ago=19),
    TransferSpec("TRF-2026-0002", "NV-RH01", "NV-CHC05", "ORS-SACH", "A", 200,
                 TransferStatus.RECEIVED_SIMULATED, 14,
                 reviewed_days_ago=13, dispatched_days_ago=12, received_days_ago=10),
    TransferSpec("TRF-2026-0003", "NV-DH02", "NV-CHC04", "OMP-20-CAP", "A", 150,
                 TransferStatus.REJECTED, 8, reviewed_days_ago=7,
                 status_reason="Physical count at the recipient showed sufficient stock "
                 "(synthetic history)."),
    TransferSpec("TRF-2026-0004", "NV-CMS07", "NV-CHC04", "INS-HUM-100", "A", 300,
                 TransferStatus.APPROVED, 2, reviewed_days_ago=1),
    TransferSpec("TRF-2026-0005", "NV-CMS07", "NV-CHC04", "PCM-500-TAB", "A", 500,
                 TransferStatus.DISPATCHED_SIMULATED, 4,
                 reviewed_days_ago=3, dispatched_days_ago=1),
    TransferSpec("TRF-2026-0006", "NV-CMS07", "NV-CHC04", "ALU-20-120", "A", 400,
                 TransferStatus.PROPOSED, 1),
    TransferSpec("TRF-2026-0007", "NV-CMS07", "NV-CHC05", "ALU-20-120", "A", 400,
                 TransferStatus.PROPOSED, 1),
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class BatchStatusEventSpec:
    facility: str
    medicine: str
    batch_key: str
    new_status: BatchStatus
    days_ago: int
    reason: str


BATCH_STATUS_EVENTS: tuple[BatchStatusEventSpec, ...] = (
    BatchStatusEventSpec("NV-DH02", "SAL-100-INH", "R", BatchStatus.RECALLED, 5,
                         "Manufacturer recall notice for this batch (synthetic)."),
    BatchStatusEventSpec("NV-RH01", "RL-500-INF", "Q", BatchStatus.QUARANTINED, 2,
                         "Damaged outer packaging under inspection (synthetic)."),
)  # fmt: skip
