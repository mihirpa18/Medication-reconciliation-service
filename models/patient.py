from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class Patient(BaseModel):
    patient_id: str
    name: str
    clinic_id: str
    date_of_birth: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class PatientCreate(BaseModel):
    """What the API caller sends when registering a patient."""
    patient_id: str
    name: str
    clinic_id: str
    date_of_birth: Optional[str] = None