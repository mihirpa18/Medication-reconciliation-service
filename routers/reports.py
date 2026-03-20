from fastapi import APIRouter, HTTPException
from db.repositories.report_repo import (
    get_patients_with_unresolved_conflicts,
    get_conflict_summary_last_30_days,
)

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/unresolved-by-clinic/{clinic_id}")
async def unresolved_by_clinic(clinic_id: str):
    """
    GET /reports/unresolved-by-clinic/CLINIC_A

    Returns all patients in a clinic who have >= 1 unresolved conflict.
    The clinic_id comes from the URL path, not a query param —
    because it's a required identifier, not an optional filter.
    """
    results = await get_patients_with_unresolved_conflicts(clinic_id)

    if not results:
        return {
            "clinic_id": clinic_id,
            "message": "No unresolved conflicts found",
            "patients": []
        }

    return {
        "clinic_id": clinic_id,
        "total_patients_with_conflicts": len(results),
        "patients": results
    }


@router.get("/conflicts-last-30-days")
async def conflicts_last_30_days():
    """
    GET /reports/conflicts-last-30-days

    No parameters needed — the 30-day window is calculated server-side.
    Returns per-clinic count of patients with >= 2 conflicts.
    """
    results = await get_conflict_summary_last_30_days()

    return {
        "period": "last_30_days",
        "clinics": results
    }