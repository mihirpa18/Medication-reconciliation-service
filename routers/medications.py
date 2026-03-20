from fastapi import APIRouter, HTTPException
from models.snapshot import IngestRequest, IngestResponse
from services.ingestor import ingest_medications
from db.repositories.snapshot_repo import get_all_snapshots_for_patient

router = APIRouter(prefix="/patients", tags=["medications"])


@router.post("/{patient_id}/medications/ingest", response_model=IngestResponse)
async def ingest(patient_id: str, request: IngestRequest):
    if not patient_id.strip():
        raise HTTPException(status_code=400, detail="patient_id cannot be empty")
    return await ingest_medications(patient_id, request)


@router.get("/{patient_id}/medications/history")
async def get_history(patient_id: str):
    snapshots = await get_all_snapshots_for_patient(patient_id)
    if not snapshots:
        raise HTTPException(status_code=404, detail="No medication history found for this patient")
    return {"patient_id": patient_id, "snapshots": snapshots}