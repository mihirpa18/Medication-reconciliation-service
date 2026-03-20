from fastapi import APIRouter, HTTPException, Query
from models.conflict import ResolveConflictRequest
from db.repositories.conflict_repo import (
    get_conflicts_for_patient,
    resolve_conflict,
)

router = APIRouter(prefix="/patients", tags=["conflicts"])


@router.get("/{patient_id}/conflicts")
async def list_conflicts(
    patient_id: str,
    status: str | None = Query(default=None, description="Filter by status: unresolved or resolved")
):
    """
    GET /patients/P001/conflicts
    GET /patients/P001/conflicts?status=unresolved
    
    Query parameter 'status' is optional.
    FastAPI reads it from the URL automatically — you don't parse it manually.
    """
    conflicts = await get_conflicts_for_patient(patient_id, status)
    return {
        "patient_id": patient_id,
        "total": len(conflicts),
        "conflicts": conflicts
    }

@router.patch("/{patient_id}/conflicts/{conflict_id}/resolve")
async def resolve(
    patient_id: str,
    conflict_id: str,
    request: ResolveConflictRequest
):
    """
    PATCH /patients/P001/conflicts/abc123/resolve
    Body: { "reason": "...", "chosen_source": "clinic_emr", "resolved_by": "dr_john" }

    PATCH is used (not PUT) because we're partially updating one field (status + resolution),
    not replacing the whole document.
    """
    from models.conflict import ConflictResolution

    resolution = ConflictResolution(
        reason=request.reason,
        chosen_source=request.chosen_source,
        resolved_by=request.resolved_by,
    )

    updated = await resolve_conflict(conflict_id, resolution)

    if not updated:
        raise HTTPException(
            status_code=404,
            detail=f"Conflict {conflict_id} not found or already resolved"
        )

    return {"message": "Conflict resolved successfully", "conflict_id": conflict_id}