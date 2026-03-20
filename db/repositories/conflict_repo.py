from bson import ObjectId
from db.connection import get_database
from models.conflict import ConflictRecord, ConflictResolution


async def save_conflicts(conflicts: list[ConflictRecord]) -> list[str]:
    """Bulk insert conflict records, return their IDs."""
    if not conflicts:
        return []
    db = get_database()
    docs = [c.model_dump() for c in conflicts]
    result = await db["conflicts"].insert_many(docs)
    return [str(i) for i in result.inserted_ids]


async def get_conflicts_for_patient(
    patient_id: str,
    status: str | None = None
) -> list[dict]:
    db = get_database()
    query = {"patient_id": patient_id}
    if status:
        query["status"] = status

    cursor = db["conflicts"].find(query, sort=[("created_at", -1)])
    docs = await cursor.to_list(length=None)
    for doc in docs:
        doc["_id"] = str(doc["_id"])
    return docs


from bson import ObjectId
from bson.errors import InvalidId

async def resolve_conflict(conflict_id: str, resolution: ConflictResolution) -> bool:
    db = get_database()
    
    # Validate the ID format before hitting MongoDB
    try:
        object_id = ObjectId(conflict_id)
    except InvalidId:
        return False   # caller gets a 404, not a 500

    result = await db["conflicts"].update_one(
        {"_id": object_id},
        {"$set": {
            "status": "resolved",
            "resolution": resolution.model_dump()
        }}
    )
    return result.modified_count == 1