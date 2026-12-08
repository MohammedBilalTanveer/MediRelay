"""Synthetic reference catalogue for three fictional regions (docs/SEED_DATA_SPEC.md §2, §2a).

Every name, code, coordinate and distance here is fictional. Coordinates are schematic points
(deliberately offshore) and `distance_km` is a synthetic figure, not a measured road distance.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.algorithms.enums import FacilityStatus, FacilityType, StorageRequirement

REGION = "Northvale (synthetic)"
REGION_SOUTHMOOR = "Southmoor (synthetic)"
REGION_TIDEWATER = "Tidewater (synthetic)"
REGIONS = (REGION, REGION_SOUTHMOOR, REGION_TIDEWATER)


@dataclass(frozen=True, slots=True)
class FacilitySeed:
    code: str
    name: str
    facility_type: FacilityType
    status: FacilityStatus
    has_cold_chain_storage: bool
    priority_tier: int
    latitude: str
    longitude: str
    demand_scale: float  # multiplier applied to medicine base demand for generic pairs
    region: str = REGION


FACILITIES: tuple[FacilitySeed, ...] = (
    FacilitySeed(
        "NV-RH01", "Northvale Regional Hospital", FacilityType.REGIONAL_HOSPITAL,
        FacilityStatus.ACTIVE, True, 1, "0.400000", "3.300000", 3.0,
    ),
    FacilitySeed(
        "NV-DH02", "Eastbrook District Hospital", FacilityType.DISTRICT_HOSPITAL,
        FacilityStatus.ACTIVE, True, 2, "0.430000", "3.560000", 2.0,
    ),
    FacilitySeed(
        "NV-DH03", "Westmere District Hospital", FacilityType.DISTRICT_HOSPITAL,
        FacilityStatus.ACTIVE, True, 2, "0.390000", "2.950000", 2.0,
    ),
    FacilitySeed(
        "NV-CHC04", "Riverside Community Health Centre", FacilityType.COMMUNITY_HEALTH_CENTRE,
        FacilityStatus.ACTIVE, True, 3, "0.380000", "3.480000", 1.0,
    ),
    FacilitySeed(
        "NV-CHC05", "Hillcrest Community Health Centre", FacilityType.COMMUNITY_HEALTH_CENTRE,
        FacilityStatus.ACTIVE, False, 3, "0.150000", "3.050000", 1.0,
    ),
    FacilitySeed(
        "NV-PHC06", "Lakeside Primary Clinic", FacilityType.PRIMARY_CLINIC,
        FacilityStatus.TEMPORARILY_CLOSED, True, 3, "0.620000", "2.900000", 0.5,
    ),
    FacilitySeed(
        "NV-CMS07", "Northvale Central Medical Store", FacilityType.CENTRAL_STORE,
        FacilityStatus.ACTIVE, True, 1, "0.420000", "3.260000", 1.5,
    ),
    # Southmoor and Tidewater (D-060). Codes sort after "NV-" so every Northvale generic pair
    # keeps its original position in the deterministic random sequences.
    FacilitySeed(
        "SM-RH01", "Southmoor General Hospital", FacilityType.REGIONAL_HOSPITAL,
        FacilityStatus.ACTIVE, True, 1, "-0.200000", "3.200000", 2.5, REGION_SOUTHMOOR,
    ),
    FacilitySeed(
        "SM-DH02", "Harrowgate District Hospital", FacilityType.DISTRICT_HOSPITAL,
        FacilityStatus.ACTIVE, True, 2, "-0.050000", "3.420000", 1.8, REGION_SOUTHMOOR,
    ),
    FacilitySeed(
        "SM-CHC03", "Millbrook Community Health Centre", FacilityType.COMMUNITY_HEALTH_CENTRE,
        FacilityStatus.ACTIVE, True, 3, "-0.320000", "3.380000", 1.0, REGION_SOUTHMOOR,
    ),
    FacilitySeed(
        "SM-PHC04", "Fernhill Primary Clinic", FacilityType.PRIMARY_CLINIC,
        FacilityStatus.ACTIVE, False, 3, "-0.300000", "3.050000", 0.5, REGION_SOUTHMOOR,
    ),
    FacilitySeed(
        "TW-CHC02", "Saltmarsh Community Health Centre", FacilityType.COMMUNITY_HEALTH_CENTRE,
        FacilityStatus.ACTIVE, True, 3, "0.120000", "4.150000", 1.0, REGION_TIDEWATER,
    ),
    FacilitySeed(
        "TW-CHC03", "Gullhaven Community Health Centre", FacilityType.COMMUNITY_HEALTH_CENTRE,
        FacilityStatus.ACTIVE, False, 3, "0.550000", "4.250000", 0.8, REGION_TIDEWATER,
    ),
    FacilitySeed(
        "TW-CMS04", "Tidewater Medical Store", FacilityType.CENTRAL_STORE,
        FacilityStatus.ACTIVE, True, 1, "0.300000", "4.050000", 1.5, REGION_TIDEWATER,
    ),
    FacilitySeed(
        "TW-DH01", "Kingsport District Hospital", FacilityType.DISTRICT_HOSPITAL,
        FacilityStatus.ACTIVE, True, 2, "0.450000", "3.950000", 2.0, REGION_TIDEWATER,
    ),
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class MedicineSeed:
    code: str
    name: str
    active_ingredient: str
    strength: str
    dosage_form: str
    route: str
    base_unit: str
    units_per_pack: int | None
    storage_requirement: StorageRequirement
    base_daily_demand: int  # per unit of facility demand_scale
    primary_supplier: str


_RT = StorageRequirement.ROOM_TEMPERATURE
_CC = StorageRequirement.COLD_CHAIN

MEDICINES: tuple[MedicineSeed, ...] = (
    MedicineSeed("AMX-500-CAP", "Amoxicillin 500 mg capsule", "amoxicillin", "500 mg",
                 "capsule", "oral", "capsule", 100, _RT, 30, "SUP-A"),
    MedicineSeed("AMX-250-SUS", "Amoxicillin 250 mg/5 mL oral suspension", "amoxicillin",
                 "250 mg/5 mL", "oral suspension", "oral", "bottle", None, _RT, 6, "SUP-B"),
    MedicineSeed("PCM-500-TAB", "Paracetamol 500 mg tablet", "paracetamol", "500 mg",
                 "tablet", "oral", "tablet", 100, _RT, 50, "SUP-A"),
    MedicineSeed("PCM-120-SYR", "Paracetamol 120 mg/5 mL syrup", "paracetamol",
                 "120 mg/5 mL", "syrup", "oral", "bottle", None, _RT, 8, "SUP-B"),
    MedicineSeed("MET-500-TAB", "Metformin 500 mg tablet", "metformin", "500 mg",
                 "tablet", "oral", "tablet", 100, _RT, 25, "SUP-A"),
    MedicineSeed("AML-5-TAB", "Amlodipine 5 mg tablet", "amlodipine", "5 mg",
                 "tablet", "oral", "tablet", 30, _RT, 15, "SUP-B"),
    MedicineSeed("ENA-5-TAB", "Enalapril 5 mg tablet", "enalapril", "5 mg",
                 "tablet", "oral", "tablet", 30, _RT, 10, "SUP-B"),
    MedicineSeed("ORS-SACH", "Oral rehydration salts sachet", "oral rehydration salts",
                 "20.5 g", "powder for oral solution", "oral", "sachet", 50, _RT, 20, "SUP-A"),
    MedicineSeed("ZNC-20-DTB", "Zinc sulfate 20 mg dispersible tablet", "zinc sulfate",
                 "20 mg", "dispersible tablet", "oral", "tablet", 100, _RT, 15, "SUP-A"),
    MedicineSeed("INS-HUM-100", "Human insulin 100 IU/mL vial", "human insulin",
                 "100 IU/mL", "solution for injection", "subcutaneous", "vial", None, _CC,
                 3, "SUP-C"),
    MedicineSeed("OXY-10-INJ", "Oxytocin 10 IU/mL ampoule", "oxytocin", "10 IU/mL",
                 "solution for injection", "intramuscular", "ampoule", None, _CC, 3, "SUP-C"),
    MedicineSeed("CRO-1G-INJ", "Ceftriaxone 1 g powder for injection", "ceftriaxone",
                 "1 g", "powder for injection", "intravenous", "vial", None, _RT, 8, "SUP-A"),
    MedicineSeed("SAL-100-INH", "Salbutamol 100 mcg/dose inhaler", "salbutamol",
                 "100 mcg/dose", "pressurised inhalation", "inhalation", "inhaler", None, _RT,
                 2, "SUP-B"),
    MedicineSeed("ALU-20-120", "Artemether/lumefantrine 20/120 mg tablet",
                 "artemether + lumefantrine", "20 mg/120 mg", "tablet", "oral", "tablet", 24,
                 _RT, 12, "SUP-A"),
    MedicineSeed("FEF-TAB", "Ferrous sulfate + folic acid tablet",
                 "ferrous sulfate + folic acid", "200 mg/0.4 mg", "tablet", "oral", "tablet",
                 100, _RT, 30, "SUP-A"),
    MedicineSeed("MGS-500-INJ", "Magnesium sulfate 500 mg/mL ampoule", "magnesium sulfate",
                 "500 mg/mL", "solution for injection", "intravenous", "ampoule", None, _RT, 2,
                 "SUP-A"),
    MedicineSeed("RL-500-INF", "Ringer's lactate 500 mL infusion bag", "compound sodium lactate",
                 "500 mL", "solution for infusion", "intravenous", "bag", None, _RT, 10,
                 "SUP-B"),
    MedicineSeed("OMP-20-CAP", "Omeprazole 20 mg capsule", "omeprazole", "20 mg",
                 "gastro-resistant capsule", "oral", "capsule", 28, _RT, 12, "SUP-B"),
    MedicineSeed("GEN-40-INJ", "Gentamicin 40 mg/mL ampoule", "gentamicin", "40 mg/mL",
                 "solution for injection", "intramuscular", "ampoule", None, _RT, 4, "SUP-B"),
    MedicineSeed("IBU-400-TAB", "Ibuprofen 400 mg tablet", "ibuprofen", "400 mg",
                 "tablet", "oral", "tablet", 100, _RT, 20, "SUP-A"),
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class SupplierSeed:
    code: str
    name: str
    active: bool
    lead_time_days: int
    pack_size_from_medicine: bool
    fixed_pack_size: int | None = None
    minimum_order_quantity: int | None = None


SUPPLIERS: tuple[SupplierSeed, ...] = (
    SupplierSeed("SUP-A", "Northvale Pharma Distributors", True, 14, True),
    SupplierSeed("SUP-B", "Meridian Medical Supplies", True, 21, False),
    SupplierSeed("SUP-C", "Coldline Biologicals", True, 10, False, 10, 50),
    SupplierSeed("SUP-D", "Harbor Generics", False, 5, False),
)

# Inactive SUP-D still has (shorter) lead-time rows for these medicines; L1 must skip them.
INACTIVE_SUPPLIER_MEDICINES = ("AMX-500-CAP", "PCM-500-TAB")


# Synthetic symmetric distances (km). Transit days: <= 35 km -> 1, <= 80 km -> 2, else 3.
DISTANCES_KM: dict[frozenset[str], int] = {
    frozenset(pair): km
    for pair, km in (
        (("NV-RH01", "NV-DH02"), 30), (("NV-RH01", "NV-DH03"), 45),
        (("NV-RH01", "NV-CHC04"), 25), (("NV-RH01", "NV-CHC05"), 60),
        (("NV-RH01", "NV-PHC06"), 70), (("NV-RH01", "NV-CMS07"), 15),
        (("NV-DH02", "NV-DH03"), 55), (("NV-DH02", "NV-CHC04"), 20),
        (("NV-DH02", "NV-CHC05"), 85), (("NV-DH02", "NV-PHC06"), 95),
        (("NV-DH02", "NV-CMS07"), 32), (("NV-DH03", "NV-CHC04"), 50),
        (("NV-DH03", "NV-CHC05"), 40), (("NV-DH03", "NV-PHC06"), 35),
        (("NV-DH03", "NV-CMS07"), 48), (("NV-CHC04", "NV-CHC05"), 65),
        (("NV-CHC04", "NV-PHC06"), 80), (("NV-CHC04", "NV-CMS07"), 28),
        (("NV-CHC05", "NV-PHC06"), 45), (("NV-CHC05", "NV-CMS07"), 70),
        (("NV-PHC06", "NV-CMS07"), 75),
        # Southmoor (complete within the region)
        (("SM-RH01", "SM-DH02"), 30), (("SM-RH01", "SM-CHC03"), 25),
        (("SM-RH01", "SM-PHC04"), 20), (("SM-DH02", "SM-CHC03"), 28),
        (("SM-DH02", "SM-PHC04"), 45), (("SM-CHC03", "SM-PHC04"), 38),
        # Tidewater (complete within the region)
        (("TW-CMS04", "TW-DH01"), 22), (("TW-CMS04", "TW-CHC02"), 30),
        (("TW-CMS04", "TW-CHC03"), 40), (("TW-DH01", "TW-CHC02"), 50),
        (("TW-DH01", "TW-CHC03"), 18), (("TW-CHC02", "TW-CHC03"), 60),
        # Inter-region trunk links between hubs only
        (("NV-CMS07", "SM-RH01"), 95), (("NV-CMS07", "TW-CMS04"), 110),
        (("NV-DH02", "TW-DH01"), 85),
    )
}  # fmt: skip
# Only listed pairs have routes (both directions). Northvale is fully connected (42 routes).

# Directed routes marked unavailable (SEED_DATA_SPEC §2; DECISIONS D-035).
UNAVAILABLE_ROUTES: frozenset[tuple[str, str]] = frozenset({("NV-DH02", "NV-CHC05")})
# Routes touching a facility without cold-chain handling are not cold-chain capable.
NON_COLD_CHAIN_FACILITIES: frozenset[str] = frozenset({"NV-CHC05", "SM-PHC04", "TW-CHC03"})


def transit_days_for(distance_km: int) -> int:
    if distance_km <= 35:
        return 1
    if distance_km <= 80:
        return 2
    return 3
