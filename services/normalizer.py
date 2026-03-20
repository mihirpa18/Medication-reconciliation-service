from models.snapshot import MedicationItem, NormalizedMedicationItem

# Map of known unit aliases to a canonical form
UNIT_ALIASES: dict[str, str] = {
    "milligram": "mg",
    "milligrams": "mg",
    "microgram": "mcg",
    "micrograms": "mcg",
    "µg": "mcg",
    "ug": "mcg",
    "milliliter": "ml",
    "milliliters": "ml",
    "millilitre": "ml",
    "millilitres": "ml",
    "liter": "l",
    "liters": "l",
    "international unit": "iu",
    "international units": "iu",
    "unit": "unit",
    "units": "unit",
}


def normalize_unit(unit: str) -> str:
    """Lowercase, strip, then resolve known aliases."""
    cleaned = unit.strip().lower()
    return UNIT_ALIASES.get(cleaned, cleaned)


def normalize_name(name: str) -> str:
    """Lowercase and strip drug name."""
    return name.strip().lower()


def normalize_frequency(frequency: str | None) -> str | None:
    if frequency is None:
        return None
    return frequency.strip().lower()


def normalize_medication(item: MedicationItem) -> NormalizedMedicationItem:
    """Convert a raw MedicationItem into a normalized form ready for storage."""
    return NormalizedMedicationItem(
        name=normalize_name(item.name),
        dose=item.dose,
        unit=normalize_unit(item.unit),
        frequency=normalize_frequency(item.frequency),
        status=item.status,
    )


def normalize_medications(items: list[MedicationItem]) -> list[NormalizedMedicationItem]:
    return [normalize_medication(item) for item in items]