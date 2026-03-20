from db.connection import get_database
from models.patient import PatientCreate


async def get_patient(patient_id: str) -> dict | None:
    db = get_database()
    return await db["patients"].find_one({"patient_id": patient_id})


async def create_patient(patient: PatientCreate) -> str:
    db = get_database()
    doc = patient.model_dump()
    result = await db["patients"].insert_one(doc)
    return str(result.inserted_id)


async def patient_exists(patient_id: str) -> bool:
    db = get_database()
    doc = await db["patients"].find_one(
        {"patient_id": patient_id},
        projection={"_id": 1}   # only fetch _id, faster
    )
    return doc is not None