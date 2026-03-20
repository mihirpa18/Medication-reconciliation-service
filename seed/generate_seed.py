import requests
import random
import time

BASE_URL = "http://127.0.0.1:8000"

# ── Clinics ────────────────────────────────────────────────────────────────
CLINICS = ["CLINIC_A", "CLINIC_B", "CLINIC_C"]

# ── Drug pool — used to build medication lists ─────────────────────────────
# Each entry: (name, dose, unit, frequency)
SAFE_DRUGS = [
    ("lisinopril", 10, "mg", "once daily"),
    ("amlodipine", 5, "mg", "once daily"),
    ("atorvastatin", 20, "mg", "once daily"),
    ("omeprazole", 20, "mg", "once daily"),
    ("levothyroxine", 50, "mcg", "once daily"),
    ("metoprolol", 25, "mg", "twice daily"),
]

# ── Conflict scenarios — these are injected deliberately ───────────────────
# Each scenario defines what two different sources will submit for the same patient

CONFLICT_SCENARIOS = [

    # Scenario 1: dose mismatch on metformin
    {
        "conflict_type": "dose_mismatch",
        "source_a": {
            "source": "clinic_emr",
            "medications": [
                {"name": "metformin", "dose": 500, "unit": "mg",
                 "frequency": "twice daily", "status": "active"},
            ]
        },
        "source_b": {
            "source": "hospital_discharge",
            "medications": [
                {"name": "metformin", "dose": 1000, "unit": "mg",
                 "frequency": "twice daily", "status": "active"},
            ]
        }
    },

    # Scenario 2: warfarin + aspirin class combination
    {
        "conflict_type": "class_combination",
        "source_a": {
            "source": "clinic_emr",
            "medications": [
                {"name": "warfarin", "dose": 5, "unit": "mg",
                 "frequency": "once daily", "status": "active"},
            ]
        },
        "source_b": {
            "source": "hospital_discharge",
            "medications": [
                {"name": "aspirin", "dose": 100, "unit": "mg",
                 "frequency": "once daily", "status": "active"},
            ]
        }
    },

    # Scenario 3: stopped vs active
    {
        "conflict_type": "stopped_vs_active",
        "source_a": {
            "source": "clinic_emr",
            "medications": [
                {"name": "warfarin", "dose": 5, "unit": "mg",
                 "frequency": "once daily", "status": "active"},
            ]
        },
        "source_b": {
            "source": "patient_reported",
            "medications": [
                {"name": "warfarin", "dose": 5, "unit": "mg",
                 "frequency": "once daily", "status": "stopped"},
            ]
        }
    },

    # Scenario 4: dose mismatch on warfarin (high stakes)
    {
        "conflict_type": "dose_mismatch",
        "source_a": {
            "source": "clinic_emr",
            "medications": [
                {"name": "warfarin", "dose": 2, "unit": "mg",
                 "frequency": "once daily", "status": "active"},
            ]
        },
        "source_b": {
            "source": "hospital_discharge",
            "medications": [
                {"name": "warfarin", "dose": 7, "unit": "mg",
                 "frequency": "once daily", "status": "active"},
            ]
        }
    },

    # Scenario 5: simvastatin + amiodarone (blacklisted combo)
    {
        "conflict_type": "class_combination",
        "source_a": {
            "source": "clinic_emr",
            "medications": [
                {"name": "simvastatin", "dose": 40, "unit": "mg",
                 "frequency": "once daily", "status": "active"},
            ]
        },
        "source_b": {
            "source": "hospital_discharge",
            "medications": [
                {"name": "amiodarone", "dose": 200, "unit": "mg",
                 "frequency": "once daily", "status": "active"},
            ]
        }
    },

    # Scenario 6: lisinopril + spironolactone (hyperkalemia risk)
    {
        "conflict_type": "class_combination",
        "source_a": {
            "source": "clinic_emr",
            "medications": [
                {"name": "lisinopril", "dose": 10, "unit": "mg",
                 "frequency": "once daily", "status": "active"},
            ]
        },
        "source_b": {
            "source": "patient_reported",
            "medications": [
                {"name": "spironolactone", "dose": 25, "unit": "mg",
                 "frequency": "once daily", "status": "active"},
            ]
        }
    },

    # Scenario 7: multiple conflicts on one patient
    {
        "conflict_type": "multiple",
        "source_a": {
            "source": "clinic_emr",
            "medications": [
                {"name": "metformin", "dose": 500, "unit": "mg",
                 "frequency": "twice daily", "status": "active"},
                {"name": "warfarin", "dose": 5, "unit": "mg",
                 "frequency": "once daily", "status": "active"},
            ]
        },
        "source_b": {
            "source": "hospital_discharge",
            "medications": [
                {"name": "metformin", "dose": 1000, "unit": "mg",
                 "frequency": "twice daily", "status": "active"},
                {"name": "aspirin", "dose": 100, "unit": "mg",
                 "frequency": "once daily", "status": "active"},
            ]
        }
    },
]


# ── Helpers ────────────────────────────────────────────────────────────────

def ingest(patient_id: str, clinic_id: str, source: str, medications: list):
    """POST one medication list for a patient."""
    payload = {
        "source": source,
        "clinic_id": clinic_id,
        "medications": medications,
    }
    resp = requests.post(
        f"{BASE_URL}/patients/{patient_id}/medications/ingest",
        json=payload
    )
    if resp.status_code == 200:
        data = resp.json()
        print(f"  ✓ {patient_id} | {source} | "
              f"{data['medications_count']} meds | "
              f"{data['conflicts_detected']} conflicts detected")
    else:
        print(f"  ✗ {patient_id} | {source} | ERROR: {resp.text}")


def random_safe_meds(n=2) -> list:
    """Pick n random safe drugs to pad out a medication list."""
    picked = random.sample(SAFE_DRUGS, min(n, len(SAFE_DRUGS)))
    return [
        {
            "name": d[0],
            "dose": d[1],
            "unit": d[2],
            "frequency": d[3],
            "status": "active"
        }
        for d in picked
    ]


# ── Main seeder ────────────────────────────────────────────────────────────

def seed():
    print("Starting seed...\n")

    patient_counter = 1

    # ── Group 1: 14 patients WITH conflicts (2 per scenario) ──────────────
    for scenario in CONFLICT_SCENARIOS:
        for _ in range(2):  # 2 patients per scenario = 14 patients
            patient_id = f"P{patient_counter:03d}"   # P001, P002 ...
            clinic_id = random.choice(CLINICS)

            print(f"Patient {patient_id} | Clinic: {clinic_id} "
                  f"| Scenario: {scenario['conflict_type']}")

            # Build source_a medications: conflict meds + random safe meds
            meds_a = scenario["source_a"]["medications"] + random_safe_meds(2)
            meds_b = scenario["source_b"]["medications"] + random_safe_meds(1)

            # Submit source_a
            ingest(patient_id, clinic_id,
                   scenario["source_a"]["source"], meds_a)

            # Small delay so submitted_at timestamps differ
            time.sleep(0.1)

            # Submit source_b
            ingest(patient_id, clinic_id,
                   scenario["source_b"]["source"], meds_b)

            # Some patients also have a patient_reported submission
            if random.random() > 0.5:
                ingest(patient_id, clinic_id, "patient_reported",
                       random_safe_meds(2))

            patient_counter += 1
            print()

    # ── Group 2: 6 patients with NO conflicts ─────────────────────────────
    print("--- Patients with no conflicts ---\n")
    for _ in range(6):
        patient_id = f"P{patient_counter:03d}"
        clinic_id = random.choice(CLINICS)

        print(f"Patient {patient_id} | Clinic: {clinic_id} | No conflicts")

        # All three sources submit safe, consistent medications
        safe_meds = random_safe_meds(3)
        for source in ["clinic_emr", "hospital_discharge", "patient_reported"]:
            ingest(patient_id, clinic_id, source, safe_meds)
            time.sleep(0.1)

        patient_counter += 1
        print()

    print(f"Seed complete. {patient_counter - 1} patients created.")
    print(f"\nTest your reports:")
    print(f"  GET /reports/unresolved-by-clinic/CLINIC_A")
    print(f"  GET /reports/unresolved-by-clinic/CLINIC_B")
    print(f"  GET /reports/conflicts-last-30-days")


if __name__ == "__main__":
    seed()