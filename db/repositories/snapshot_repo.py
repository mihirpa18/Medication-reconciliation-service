from datetime import datetime
from bson import ObjectId
from db.connection import get_database
from models.snapshot import MedicationSnapshot, MedicationSource


async def get_next_version(patient_id: str, source: MedicationSource) -> int:
    """
    Count how many snapshots already exist for this patient+source.
    Next version = that count + 1.
    """
    db = get_database()
    count = await db["snapshots"].count_documents({
        "patient_id": patient_id,
        "source": source.value
    })
    return count + 1


async def save_snapshot(snapshot: MedicationSnapshot) -> str:
    """Insert a new snapshot document, return its inserted ID as string."""
    db = get_database()
    doc = snapshot.model_dump()
    result = await db["snapshots"].insert_one(doc)
    return str(result.inserted_id)


async def get_latest_snapshots_for_patient(patient_id: str) -> list[dict]:
    """
    Get the most recent snapshot per source for a patient.
    This is what conflict detection runs against.
    """
    db = get_database()

    # Aggregation: group by source, pick the one with latest submitted_at
    pipeline = [
        {"$match": {"patient_id": patient_id}},
        {"$sort": {"submitted_at": -1}},
        {
            "$group": {
                "_id": "$source",
                "snapshot_id": {"$first": {"$toString": "$_id"}},
                "source": {"$first": "$source"},
                "clinic_id": {"$first": "$clinic_id"},
                "version": {"$first": "$version"},
                "medications": {"$first": "$medications"},
                "submitted_at": {"$first": "$submitted_at"},
            }
        }
    ]

    cursor = db["snapshots"].aggregate(pipeline)
    return await cursor.to_list(length=None)


async def get_all_snapshots_for_patient(patient_id: str) -> list[dict]:
    """Return full history — all snapshots across all sources, sorted by time."""
    db = get_database()
    cursor = db["snapshots"].find(
        {"patient_id": patient_id},
        sort=[("submitted_at", -1)]
    )
    docs = await cursor.to_list(length=None)

    # Convert ObjectId to string for JSON serialization
    for doc in docs:
        doc["_id"] = str(doc["_id"])
    return docs