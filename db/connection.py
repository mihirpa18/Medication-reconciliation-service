import os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")
DATABASE_NAME = os.getenv("DATABASE_NAME")


class Database:
    client: AsyncIOMotorClient = None


db_instance = Database()


def get_database():
    return db_instance.client[DATABASE_NAME]


async def connect_to_mongo():
    # Atlas URI is passed directly — motor handles SRV resolution automatically
    db_instance.client = AsyncIOMotorClient(MONGO_URI)
    db = get_database()

    await db["snapshots"].create_index(
        [("patient_id", 1), ("source", 1), ("submitted_at", -1)]
    )
    await db["snapshots"].create_index([("submitted_at", -1)])
    await db["conflicts"].create_index([("patient_id", 1), ("status", 1)])
    await db["conflicts"].create_index([("clinic_id", 1), ("created_at", -1)])
    await db["patients"].create_index([("patient_id", 1)], unique=True)
    await db["patients"].create_index([("clinic_id", 1)])

    print("Connected to MongoDB .")


async def close_mongo_connection():
    db_instance.client.close()
    print("Disconnected from MongoDB .")