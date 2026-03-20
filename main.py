# main.py
from contextlib import asynccontextmanager
from fastapi import FastAPI
from db.connection import connect_to_mongo, close_mongo_connection
from routers import medications, conflicts, reports


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_to_mongo()
    yield
    await close_mongo_connection()


app = FastAPI(
    title="Medication Reconciliation Service",
    description="Ingests, normalizes, and conflict-checks medication lists across sources.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(medications.router)
app.include_router(conflicts.router)
app.include_router(reports.router)


@app.get("/health")
async def health():
    return {"status": "ok"}