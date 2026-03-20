from pydantic import BaseModel, Field
from typing import Optional, Literal
from datetime import datetime
from enum import Enum


class ConflictType(str, Enum):
    dose_mismatch = "dose_mismatch"
    stopped_vs_active = "stopped_vs_active"
    class_combination = "class_combination"


class ConflictStatus(str, Enum):
    unresolved = "unresolved"
    resolved = "resolved"


class ConflictingMedication(BaseModel):
    """Describes one side of a conflict — which source said what."""
    source: str
    medication_name: str
    dose: Optional[float] = None
    unit: Optional[str] = None
    status: Optional[str] = None


class ConflictResolution(BaseModel):
    """Filled in when a clinician resolves the conflict."""
    reason: str
    chosen_source: Optional[str] = None   # which source was deemed correct
    resolved_by: str                       # user ID of the clinician
    resolved_at: datetime = Field(default_factory=datetime.utcnow)


class ConflictRecord(BaseModel):
    """A detected conflict stored in MongoDB."""
    patient_id: str
    clinic_id: str
    conflict_type: ConflictType
    drug_name: str                          # the drug at the center of the conflict
    involved: list[ConflictingMedication]   # the two (or more) conflicting sides
    status: ConflictStatus = ConflictStatus.unresolved
    resolution: Optional[ConflictResolution] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    snapshot_ids: list[str] = []            # which snapshots triggered this


class ResolveConflictRequest(BaseModel):
    """Request body for PATCH /conflicts/{conflict_id}/resolve"""
    reason: str
    chosen_source: Optional[str] = None
    resolved_by: str