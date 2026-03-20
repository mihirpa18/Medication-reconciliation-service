from pydantic import BaseModel, Field, field_validator
from typing import Optional, Literal
from datetime import datetime
from enum import Enum


class MedicationStatus(str, Enum):
    active = "active"
    stopped = "stopped"


class MedicationSource(str, Enum):
    clinic_emr = "clinic_emr"
    hospital_discharge = "hospital_discharge"
    patient_reported = "patient_reported"


class MedicationItem(BaseModel):
    """A single medication as submitted by the caller (raw, not yet normalized)."""
    name: str
    dose: float
    unit: str
    frequency: Optional[str] = None
    status: MedicationStatus = MedicationStatus.active

    @field_validator("name")
    @classmethod
    def name_must_not_be_empty(cls, v):
        if not v or not v.strip():
            raise ValueError("Medication name cannot be empty")
        return v

    @field_validator("dose")
    @classmethod
    def dose_must_be_positive(cls, v):
        if v <= 0:
            raise ValueError("Dose must be a positive number")
        return v


class NormalizedMedicationItem(BaseModel):
    """A medication after normalization — this is what gets stored in MongoDB."""
    name: str           # lowercased, stripped
    dose: float
    unit: str           # lowercased, stripped, canonical form
    frequency: Optional[str] = None   # lowercased
    status: MedicationStatus


class MedicationSnapshot(BaseModel):
    """One full submission from one source — stored as a MongoDB document."""
    patient_id: str
    clinic_id: str
    source: MedicationSource
    version: int                        # auto-incremented per source per patient
    medications: list[NormalizedMedicationItem]
    submitted_at: datetime = Field(default_factory=datetime.utcnow)
    submitted_by: Optional[str] = None  # e.g. nurse's user ID


class IngestRequest(BaseModel):
    """The request body for POST /patients/{patient_id}/medications/ingest"""
    source: MedicationSource
    clinic_id: str
    medications: list[MedicationItem]
    submitted_by: Optional[str] = None


class IngestResponse(BaseModel):
    """What the API returns after a successful ingest."""
    snapshot_id: str
    patient_id: str
    source: MedicationSource
    version: int
    medications_count: int
    conflicts_detected: int
    conflicts: list  # will be list[ConflictRecord] once you define that model