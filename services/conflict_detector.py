import json
from pathlib import Path
from models.conflict import ConflictRecord, ConflictType, ConflictingMedication
from models.snapshot import NormalizedMedicationItem, MedicationStatus

# Load rules once at module level — not on every request
_rules_path = Path(__file__).parent.parent / "rules" / "conflict_rules.json"
with open(_rules_path) as f:
    CONFLICT_RULES = json.load(f)


def _detect_dose_mismatches(
    snapshots: list[dict],
    patient_id: str,
    clinic_id: str
) -> list[ConflictRecord]:
    """
    Same drug, different dose or unit across two sources.
    Build a map: drug_name -> list of (source, dose, unit, snapshot_id)
    Then find any drug that appears in 2+ sources with different dose/unit.
    """
    conflicts = []

    # drug_name -> list of appearances
    drug_map: dict[str, list[dict]] = {}

    for snap in snapshots:
        for med in snap["medications"]:
            name = med["name"]
            if med["status"] == MedicationStatus.stopped.value:
                continue  # skip stopped meds for dose comparison

            if name not in drug_map:
                drug_map[name] = []

            drug_map[name].append({
                "source": snap["source"],
                "snapshot_id": snap["snapshot_id"],
                "dose": med["dose"],
                "unit": med["unit"],
            })

    for drug_name, appearances in drug_map.items():
        if len(appearances) < 2:
            continue

        # Check if any two appearances have different dose or unit
        base = appearances[0]
        for other in appearances[1:]:
            if base["dose"] != other["dose"] or base["unit"] != other["unit"]:
                conflicts.append(ConflictRecord(
                    patient_id=patient_id,
                    clinic_id=clinic_id,
                    conflict_type=ConflictType.dose_mismatch,
                    drug_name=drug_name,
                    involved=[
                        ConflictingMedication(
                            source=base["source"],
                            medication_name=drug_name,
                            dose=base["dose"],
                            unit=base["unit"],
                        ),
                        ConflictingMedication(
                            source=other["source"],
                            medication_name=drug_name,
                            dose=other["dose"],
                            unit=other["unit"],
                        ),
                    ],
                    snapshot_ids=[base["snapshot_id"], other["snapshot_id"]]
                ))

    return conflicts


def _detect_stopped_vs_active(
    snapshots: list[dict],
    patient_id: str,
    clinic_id: str
) -> list[ConflictRecord]:
    """
    Drug is active in one source but stopped in another.
    """
    conflicts = []
    drug_map: dict[str, list[dict]] = {}

    for snap in snapshots:
        for med in snap["medications"]:
            name = med["name"]
            if name not in drug_map:
                drug_map[name] = []
            drug_map[name].append({
                "source": snap["source"],
                "snapshot_id": snap["snapshot_id"],
                "status": med["status"],
            })

    for drug_name, appearances in drug_map.items():
        statuses = {a["status"] for a in appearances}
        # Conflict only if BOTH active and stopped exist
        if MedicationStatus.active.value in statuses and \
           MedicationStatus.stopped.value in statuses:

            conflicts.append(ConflictRecord(
                patient_id=patient_id,
                clinic_id=clinic_id,
                conflict_type=ConflictType.stopped_vs_active,
                drug_name=drug_name,
                involved=[
                    ConflictingMedication(
                        source=a["source"],
                        medication_name=drug_name,
                        status=a["status"],
                    )
                    for a in appearances
                ],
                snapshot_ids=list({a["snapshot_id"] for a in appearances})
            ))

    return conflicts


def _detect_blacklisted_combinations(
    snapshots: list[dict],
    patient_id: str,
    clinic_id: str
) -> list[ConflictRecord]:
    """
    Dangerous drug combinations across the combined active medication list.
    """
    conflicts = []

    # Build the full set of active drug names across all sources
    active_drugs: dict[str, str] = {}  # drug_name -> snapshot_id
    for snap in snapshots:
        for med in snap["medications"]:
            if med["status"] == MedicationStatus.active.value:
                active_drugs[med["name"]] = snap["snapshot_id"]

    for rule in CONFLICT_RULES.get("blacklisted_combinations", []):
        drug_a, drug_b = rule["drugs"][0], rule["drugs"][1]

        if drug_a in active_drugs and drug_b in active_drugs:
            conflicts.append(ConflictRecord(
                patient_id=patient_id,
                clinic_id=clinic_id,
                conflict_type=ConflictType.class_combination,
                drug_name=f"{drug_a} + {drug_b}",
                involved=[
                    ConflictingMedication(
                        source="combined_sources",
                        medication_name=drug_a,
                        status="active"
                    ),
                    ConflictingMedication(
                        source="combined_sources",
                        medication_name=drug_b,
                        status="active"
                    ),
                ],
                snapshot_ids=list({
                    active_drugs[drug_a],
                    active_drugs[drug_b]
                })
            ))

    return conflicts


def detect_all_conflicts(
    snapshots: list[dict],
    patient_id: str,
    clinic_id: str
) -> list[ConflictRecord]:
    """
    Run all three detectors. Entry point called by the ingestor.
    snapshots: output of get_latest_snapshots_for_patient()
    """
    if len(snapshots) < 2:
        # Need at least 2 sources to have a cross-source conflict
        return []

    conflicts = []
    conflicts += _detect_dose_mismatches(snapshots, patient_id, clinic_id)
    conflicts += _detect_stopped_vs_active(snapshots, patient_id, clinic_id)
    conflicts += _detect_blacklisted_combinations(snapshots, patient_id, clinic_id)

    return conflicts