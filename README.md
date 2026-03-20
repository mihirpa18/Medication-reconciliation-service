# Medication Reconciliation & Conflict Reporting Service

## Overview
A FastAPI service that ingests medication lists from multiple clinical sources,
detects conflicts across sources, and surfaces unresolved conflicts for clinicians.

## Stack
- **Python 3.12** + **FastAPI**
- **MongoDB** — Atlas (cloud) or local Docker
- **Motor** (async MongoDB driver)

## Setup

### Option A — MongoDB Atlas (Cloud)

1. Create a free cluster at [cloud.mongodb.com](https://cloud.mongodb.com)
2. Create a database user with read/write access
3. Whitelist your IP under Network Access
4. Copy your connection string
```bash
cp .env.example .env
# Fill in your Atlas URI
```

`.env`:
```
MONGO_URI=mongodb+srv://<user>:<password>@<cluster>.mongodb.net/?retryWrites=true&w=majority
DATABASE_NAME=med_reconciliation
```

### Option B — Local Docker (MongoDB)

No Atlas account needed. Just run:
```bash
docker compose up -d
```

`.env`:
```
MONGO_URI=mongodb://admin:secret@localhost:27017/med_reconciliation?authSource=admin
DATABASE_NAME=med_reconciliation
```

`docker-compose.yml` is included in the repo.

---

## Running the Service
```bash
# Create and activate virtual environment
python -m venv venv
source venv/bin/activate        # Mac/Linux
# venv\Scripts\activate         # Windows

# Install dependencies
pip install -r requirements.txt

# Start the server
uvicorn main:app --reload
```

Visit `http://localhost:8000/docs` for the interactive Swagger UI.

---

## Seeding Test Data

The seed script generates 20 patients across 3 clinics with deliberately crafted
conflict scenarios — dose mismatches, dangerous drug combinations, and stopped vs
active conflicts. Some patients have no conflicts to reflect a realistic dataset.

Make sure the server is running first, then in a separate terminal:
```bash
python seed/generate_seed.py
```

Expected output:
```
Starting seed...

Patient P001 | Clinic: CLINIC_B | Scenario: dose_mismatch
  ✓ P001 | clinic_emr      | 4 meds | 0 conflicts detected
  ✓ P001 | hospital_discharge | 3 meds | 1 conflicts detected
...
Seed complete. 20 patients created.
```

After seeding, verify the reports:
```bash
curl http://localhost:8000/reports/unresolved-by-clinic/CLINIC_A
curl http://localhost:8000/reports/unresolved-by-clinic/CLINIC_B
curl http://localhost:8000/reports/conflicts-last-30-days
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/patients/{id}/medications/ingest` | Ingest a medication list from a source |
| GET | `/patients/{id}/medications/history` | View full longitudinal history |
| GET | `/patients/{id}/conflicts` | List conflicts (filter by `?status=unresolved`) |
| PATCH | `/patients/{id}/conflicts/{conflict_id}/resolve` | Resolve a conflict |
| GET | `/reports/unresolved-by-clinic/{clinic_id}` | Patients with unresolved conflicts |
| GET | `/reports/conflicts-last-30-days` | 30-day conflict summary per clinic |
| GET | `/health` | Health check |

Full interactive docs available at `http://localhost:8000/docs`

---

## MongoDB Schema

### Collections

**patients**
```json
{
  "patient_id": "P001",
  "name": "Patient P001",
  "clinic_id": "CLINIC_A",
  "date_of_birth": "1975-04-12",
  "created_at": "2026-03-20T10:00:00Z"
}
```

**snapshots** — immutable, append-only. One document per source submission.
```json
{
  "patient_id": "P001",
  "clinic_id": "CLINIC_A",
  "source": "clinic_emr",
  "version": 1,
  "submitted_by": "nurse_jane",
  "submitted_at": "2026-03-20T10:00:00Z",
  "medications": [
    {
      "name": "metformin",
      "dose": 500,
      "unit": "mg",
      "frequency": "twice daily",
      "status": "active"
    }
  ]
}
```

**conflicts** — one document per detected conflict, auditable.
```json
{
  "patient_id": "P001",
  "clinic_id": "CLINIC_A",
  "conflict_type": "dose_mismatch",
  "drug_name": "metformin",
  "status": "unresolved",
  "involved": [
    { "source": "clinic_emr", "medication_name": "metformin", "dose": 500, "unit": "mg" },
    { "source": "hospital_discharge", "medication_name": "metformin", "dose": 1000, "unit": "mg" }
  ],
  "snapshot_ids": ["abc123", "def456"],
  "resolution": null,
  "created_at": "2026-03-20T10:05:00Z"
}
```

### Indexes

| Collection | Index | Reason |
|------------|-------|--------|
| patients | `patient_id` (unique) | Primary lookup |
| patients | `clinic_id` | Clinic-level queries |
| snapshots | `(patient_id, source, submitted_at DESC)` | Latest snapshot per source |
| snapshots | `submitted_at DESC` | 30-day window reports |
| conflicts | `(patient_id, status)` | Unresolved conflicts per patient |
| conflicts | `(clinic_id, created_at DESC)` | Reporting aggregations |

---

## Conflict Detection

Three types are detected automatically on every ingest by comparing the
latest snapshot per source for a patient:

**1. dose_mismatch**
Same drug appears in two sources with a different dose or unit.
```
clinic_emr:          metformin 500mg
hospital_discharge:  metformin 1000mg  → CONFLICT
```

**2. stopped_vs_active**
One source marks a drug as stopped, another lists it as active.
```
clinic_emr:      warfarin → active
patient_reported: warfarin → stopped  → CONFLICT
```

**3. class_combination**
Two drugs from a dangerous pair are both active across the combined medication list.
Rules are defined in `rules/conflict_rules.json`.
```
clinic_emr:          warfarin (active)
hospital_discharge:  aspirin  (active)  → CONFLICT (bleeding risk)
```

---

## Conflict Rules

Defined statically in `rules/conflict_rules.json`. Replaceable with a real
drug database without changing any application code.

Current blacklisted combinations:
- warfarin + aspirin (bleeding risk)
- warfarin + ibuprofen (NSAID potentiation)
- lisinopril + spironolactone (hyperkalemia in CKD)
- simvastatin + amiodarone (myopathy risk)
- metformin + contrast_dye (lactic acidosis)

---

## Resolving Conflicts

Conflicts are resolved by clinicians via API — never automatically.
This matches clinical reality: automated resolution of medication conflicts is unsafe.
```bash
# 1. Find the conflict_id
curl http://localhost:8000/patients/P001/conflicts?status=unresolved

# 2. Resolve it
curl -X PATCH \
  http://localhost:8000/patients/P001/conflicts/{conflict_id}/resolve \
  -H 'Content-Type: application/json' \
  -d '{
    "reason": "Hospital discharge record is more recent",
    "chosen_source": "hospital_discharge",
    "resolved_by": "dr_smith"
  }'
```

---

## Key Design Decisions

**Snapshot immutability**
Every ingest creates a new snapshot. Old ones are never mutated.
Trade-off: larger storage, but complete audit trail with no data loss.

**Versioning per source**
Version numbers are scoped per patient+source independently.
clinic_emr v1, v2 and hospital_discharge v1 are separate sequences.

**Conflict detection on write**
Conflicts are detected at ingest time, not lazily on read.
Trade-off: slightly slower writes, but reads are always fast and conflicts are never stale.

**No auto-resolution**
Conflicts are only resolved by explicit clinician action via API.

**Deduplication**
A conflict is not re-created if an unresolved one already exists for the
same patient + conflict type + drug. Prevents duplicate alerts on repeated ingests.

**clinic_id denormalized onto conflicts**
Copied from the snapshot at ingest time.
Trade-off: slight redundancy, but reporting queries stay single-collection without joins.

---

## Project Structure
```
med_reconciliation/
├── main.py                      # FastAPI app, lifespan, router wiring
├── models/
│   ├── patient.py               # Patient data contracts
│   ├── snapshot.py              # Medication + snapshot models
│   └── conflict.py              # Conflict + resolution models
├── db/
│   ├── connection.py            # MongoDB client, indexes
│   └── repositories/
│       ├── patient_repo.py
│       ├── snapshot_repo.py
│       └── conflict_repo.py
├── services/
│   ├── normalizer.py            # Name/dose/unit normalization
│   ├── conflict_detector.py     # Three detection algorithms
│   └── ingestor.py              # Orchestrates ingest pipeline
├── routers/
│   ├── medications.py           # Ingest + history endpoints
│   ├── conflicts.py             # Conflict list + resolve endpoints
│   └── reports.py               # Aggregation endpoints
├── rules/
│   └── conflict_rules.json      # Static drug blacklist rules
├── seed/
│   └── generate_seed.py         # Generates 20 patients with varied conflicts
├── docker-compose.yml           # Local MongoDB (alternative to Atlas)
├── .env.example
├── requirements.txt
└── README.md
```