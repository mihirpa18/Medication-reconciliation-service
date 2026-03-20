from models.snapshot import MedicationSnapshot, IngestRequest, IngestResponse
from models.patient import PatientCreate
from services.normalizer import normalize_medications
from services.conflict_detector import detect_all_conflicts
from db.repositories.snapshot_repo import (
    get_next_version,
    save_snapshot,
    get_latest_snapshots_for_patient,
)
from db.repositories.conflict_repo import save_conflicts
from db.repositories.patient_repo import patient_exists, create_patient


async def ingest_medications(
    patient_id: str,
    request: IngestRequest
) -> IngestResponse:

    # 1. Auto-create patient if they don't exist yet
    if not await patient_exists(patient_id):
        await create_patient(PatientCreate(
            patient_id=patient_id,
            name=f"Patient {patient_id}",  # placeholder — real app would require name
            clinic_id=request.clinic_id,
        ))

    # 2. Normalize incoming medications
    normalized = normalize_medications(request.medications)

    # 3. Determine version number for this source
    version = await get_next_version(patient_id, request.source)

    # 4. Build and save the snapshot
    snapshot = MedicationSnapshot(
        patient_id=patient_id,
        clinic_id=request.clinic_id,
        source=request.source,
        version=version,
        medications=normalized,
        submitted_by=request.submitted_by,
    )
    snapshot_id = await save_snapshot(snapshot)

    # 5. Get latest snapshots across ALL sources (for conflict detection)
    latest_snapshots = await get_latest_snapshots_for_patient(patient_id)

    # 6. Detect conflicts
    conflicts = detect_all_conflicts(latest_snapshots, patient_id, request.clinic_id)

    # 7. Save detected conflicts
    await save_conflicts(conflicts)

    return IngestResponse(
        snapshot_id=snapshot_id,
        patient_id=patient_id,
        source=request.source,
        version=version,
        medications_count=len(normalized),
        conflicts_detected=len(conflicts),
        conflicts=conflicts,
    )