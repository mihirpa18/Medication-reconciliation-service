from datetime import datetime, timedelta
from db.connection import get_database


async def get_patients_with_unresolved_conflicts(clinic_id: str) -> list[dict]:
    """
    "List all patients in Clinic X with >= 1 unresolved conflict."

    Pipeline stages:
    1. $match    — filter to this clinic + unresolved only
    2. $group    — group by patient_id, count their conflicts
    3. $match    — keep only those with count >= 1
    4. $lookup   — join with patients collection to get patient name
    5. $project  — shape the output
    """
    db = get_database()

    pipeline = [
        # Stage 1: only this clinic, only unresolved
        {
            "$match": {
                "clinic_id": clinic_id,
                "status": "unresolved"
            }
        },
        # Stage 2: group by patient, count conflicts
        {
            "$group": {
                "_id": "$patient_id",
                "unresolved_count": {"$sum": 1},
                # collect unique conflict types for context
                "conflict_types": {"$addToSet": "$conflict_type"}
            }
        },
        # Stage 3: only patients with >= 1 (redundant here but explicit)
        {
            "$match": {
                "unresolved_count": {"$gte": 1}
            }
        },
        # Stage 4: join with patients collection to get name
        {
            "$lookup": {
                "from": "patients",
                "localField": "_id",        # patient_id from conflicts
                "foreignField": "patient_id",
                "as": "patient_info"
            }
        },
        # Stage 5: flatten patient_info array and shape output
        {
            "$project": {
                "_id": 0,
                "patient_id": "$_id",
                "unresolved_count": 1,
                "conflict_types": 1,
                "patient_name": {
                    "$arrayElemAt": ["$patient_info.name", 0]
                }
            }
        },
        {"$sort": {"unresolved_count": -1}}  # worst first
    ]

    cursor = db["conflicts"].aggregate(pipeline)
    return await cursor.to_list(length=None)


async def get_conflict_summary_last_30_days() -> list[dict]:
    """
    "For the past 30 days, count patients with >= 2 conflicts per clinic."

    Pipeline stages:
    1. $match  — only last 30 days
    2. $group  — group by (clinic_id + patient_id), count
    3. $match  — keep only those with count >= 2
    4. $group  — now group by clinic_id, count distinct patients
    5. $project — shape output
    """
    db = get_database()
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)

    pipeline = [
        # Stage 1: last 30 days only
        {
            "$match": {
                "created_at": {"$gte": thirty_days_ago}
            }
        },
        # Stage 2: group by clinic + patient pair
        {
            "$group": {
                "_id": {
                    "clinic_id": "$clinic_id",
                    "patient_id": "$patient_id"
                },
                "conflict_count": {"$sum": 1}
            }
        },
        # Stage 3: keep only patients with >= 2 conflicts
        {
            "$match": {
                "conflict_count": {"$gte": 2}
            }
        },
        # Stage 4: group by clinic, count how many such patients
        {
            "$group": {
                "_id": "$_id.clinic_id",
                "patients_with_2plus_conflicts": {"$sum": 1},
                "total_conflicts": {"$sum": "$conflict_count"}
            }
        },
        # Stage 5: clean output shape
        {
            "$project": {
                "_id": 0,
                "clinic_id": "$_id",
                "patients_with_2plus_conflicts": 1,
                "total_conflicts": 1,
            }
        },
        {"$sort": {"patients_with_2plus_conflicts": -1}}
    ]

    cursor = db["conflicts"].aggregate(pipeline)
    return await cursor.to_list(length=None)