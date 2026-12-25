"""Structured, user-supplied soil context. No inferred laboratory values."""
from datetime import date, datetime, timedelta, timezone
from math import isfinite
from typing import Literal
import re

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

NUTRIENTS = ("N", "P", "K", "S", "Zn", "Fe", "Cu", "Mn", "B")
SOIL_PARAMETERS = ("PH", "EC", "OC", *(name.upper() for name in NUTRIENTS))
SOIL_CARD_URL = "https://soilhealth.dac.gov.in/"
SOIL_CARD_REFERENCE = "https://soilhealth.dac.gov.in/files/FAQ_Final_English.pdf"
SoilSource = Literal["card_transcribed", "farmer_reported"]
Nutrient = Literal["N", "P", "K", "S", "Zn", "Fe", "Cu", "Mn", "B"]
Unit = Literal["kg/ha", "mg/kg", "ppm"]
Basis = Literal["P", "P2O5", "K", "K2O", "not_stated"]
Rating = Literal["very_low", "low", "medium", "high", "very_high"]
Texture = Literal["sandy", "loamy", "clayey", "silty", "other"]


class SoilInputError(ValueError):
    """Input is invalid or the meaning of a soil value is ambiguous."""


def india_today() -> date:
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()


class NutrientReading(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False, extra="forbid")
    nutrient: Nutrient
    value: float | None = Field(default=None, ge=0, le=1_000_000, strict=True)
    unit: Unit | None = None
    basis: Basis | None = None
    reported_rating: Rating | None = None

    @model_validator(mode="after")
    def check_meaning(self):
        if self.value is None and self.reported_rating is None:
            raise ValueError("A nutrient reading needs a value or reported rating.")
        if (self.value is None) != (self.unit is None):
            raise ValueError("A numeric nutrient value and its unit must be supplied together.")
        allowed_basis = {"P": {"P", "P2O5", "not_stated"},
                         "K": {"K", "K2O", "not_stated"}}
        if self.value is not None and self.nutrient in allowed_basis:
            if self.basis not in allowed_basis[self.nutrient]:
                raise ValueError("Specify the P or K chemical basis, or mark it not stated.")
        elif self.basis is not None:
            raise ValueError("Chemical basis applies only to numeric P or K readings.")
        return self


class SoilSample(BaseModel):
    """A dated, manually reported sample, not an authenticated lab record."""
    model_config = ConfigDict(frozen=True, allow_inf_nan=False, extra="forbid")
    source: SoilSource
    recorded_on: date
    sample_date: date | None = None
    ph: float | None = Field(default=None, ge=0, le=14, strict=True)
    ec_ds_m: float | None = Field(default=None, ge=0, strict=True)
    oc_pct: float | None = Field(default=None, ge=0, le=100, strict=True)
    texture: Texture | None = None
    nutrients: tuple[NutrientReading, ...] = Field(default_factory=tuple, max_length=9)

    @model_validator(mode="after")
    def check_sample(self):
        if self.sample_date is not None and self.sample_date > self.recorded_on:
            raise ValueError("Sample date cannot be later than the intake date.")
        names = [item.nutrient for item in self.nutrients]
        if len(names) != len(set(names)):
            raise ValueError("Duplicate nutrient reading.")
        if all(value is None for value in (self.ph, self.ec_ds_m, self.oc_pct, self.texture)) and not self.nutrients:
            raise ValueError("Enter at least one soil property, nutrient value/rating or texture.")
        return self

    def available_parameters(self) -> set[str]:
        available = {key for key, value in (("PH", self.ph), ("EC", self.ec_ds_m),
                       ("OC", self.oc_pct), ("TEXTURE", self.texture)) if value is not None}
        return available | {item.nutrient.upper() for item in self.nutrients}

    def review(self) -> dict:
        """Deterministic data quality summary, never a diagnostic threshold/rating."""
        provided = self.available_parameters()
        numeric = {key for key, value in (("PH", self.ph), ("EC", self.ec_ds_m),
                   ("OC", self.oc_pct)) if value is not None}
        numeric.update(item.nutrient.upper() for item in self.nutrients if item.value is not None)
        return {
            "recorded_parameters": [key for key in SOIL_PARAMETERS if key in provided],
            "numeric_parameters": [key for key in SOIL_PARAMETERS if key in numeric],
            "missing_parameters": [key for key in SOIL_PARAMETERS if key not in provided],
            "reported_low_ratings": [item.nutrient for item in self.nutrients
                                     if item.reported_rating in {"low", "very_low"}],
            "reported_high_ratings": [item.nutrient for item in self.nutrients
                                      if item.reported_rating in {"high", "very_high"}],
            "sample_age_days_at_intake": ((self.recorded_on - self.sample_date).days
                                          if self.sample_date is not None else None),
            "record_verified_by_app": False,
        }


def _number(text: str, label: str, *, maximum: float | None = None) -> float | None:
    text = text.strip()
    if not text:
        return None
    # Decimal point only. Do not turn inequalities/ND/commas into made-up values.
    if not re.fullmatch(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", text):
        raise SoilInputError(f"{label}: enter a non-negative decimal number or leave blank.")
    number = float(text)
    if not isfinite(number) or (maximum is not None and number > maximum):
        raise SoilInputError(f"{label}: value is outside the accepted input range.")
    return number


def parse_soil_input(raw: dict, *, today: date | None = None) -> SoilSample | None:
    """Convert optional case form strings into validated immutable input."""
    today = today or india_today()
    ph = _number(raw.get("ph", ""), "pH", maximum=14)
    ec = _number(raw.get("ec_ds_m", ""), "EC (dS/m)")
    oc = _number(raw.get("oc_pct", ""), "Organic carbon (%)", maximum=100)
    nutrient_readings = []
    for nutrient, entry in raw.get("nutrients", {}).items():
        value = _number(entry.get("value", ""), nutrient, maximum=1_000_000)
        unit_choice = entry.get("unit_choice")
        rating = entry.get("rating")
        if value is None and rating is None and unit_choice is None:
            continue
        if value is not None and unit_choice is None:
            raise SoilInputError(f"{nutrient}: select the unit shown on the source.")
        if value is None and unit_choice is not None:
            raise SoilInputError(f"{nutrient}: remove the unit selection or enter its value.")
        try:
            unit, basis = unit_choice if unit_choice is not None else (None, None)
            nutrient_readings.append(NutrientReading(
                nutrient=nutrient, value=value, unit=unit, basis=basis, reported_rating=rating))
        except (ValidationError, TypeError, ValueError):
            raise SoilInputError(f"{nutrient}: check the value, unit, chemical basis and rating.") from None
    source = raw.get("source", "not_provided")
    sample_date, texture = raw.get("sample_date"), raw.get("texture")
    if source == "not_provided":
        if any(value is not None for value in (ph, ec, oc, sample_date, texture)) or nutrient_readings:
            raise SoilInputError("Choose Soil Health Card/lab report or farmer-reported information before submitting soil details.")
        return None
    if sample_date is not None and sample_date > today:
        raise SoilInputError("Sample date cannot be in the future.")
    try:
        return SoilSample(source=source, recorded_on=today, sample_date=sample_date,
                          ph=ph, ec_ds_m=ec, oc_pct=oc, texture=texture,
                          nutrients=tuple(nutrient_readings))
    except ValidationError:
        raise SoilInputError("Enter a valid soil source and at least one actual soil reading, reported rating or texture.") from None
