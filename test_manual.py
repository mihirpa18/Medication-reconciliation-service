from services.normalizer import normalize_medication
from models.snapshot import MedicationItem

item = MedicationItem(name="  Metformin ", dose=500, unit="Milligrams", frequency="Twice Daily")
result = normalize_medication(item)

print(result.name)       # should print: metformin
print(result.unit)       # should print: mg
print(result.frequency)  # should print: twice daily