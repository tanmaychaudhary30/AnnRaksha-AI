"""Bounded India-only public-town weather lookup for a non-commercial demo."""
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, AwareDatetime, ValidationError, model_validator

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
SOURCE_URL = "https://open-meteo.com/"
INDIA_TZ = timezone(timedelta(hours=5, minutes=30))
PAST_DAYS = 3
FORECAST_DAYS = 3
MAX_RESULTS = 5


class WeatherError(Exception):
    """Weather lookup failed; the investigation can continue without it."""


class WeatherLocation(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)
    name: str = Field(min_length=1, max_length=120)
    region: str = Field(max_length=120)
    latitude: float = Field(ge=-90, le=90, strict=True)
    longitude: float = Field(ge=-180, le=180, strict=True)
    country_code: Literal["IN"] = "IN"

    @property
    def label(self) -> str:
        return ", ".join(part for part in (self.name, self.region, "India") if part)


class WeatherDay(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)
    day: date
    kind: Literal["recent_model_estimate", "forecast"]
    min_temp_c: float = Field(ge=-90, le=65, strict=True)
    max_temp_c: float = Field(ge=-90, le=65, strict=True)
    precipitation_mm: float = Field(ge=0, le=2500, strict=True)

    @model_validator(mode="after")
    def temperature_order(self):
        if self.min_temp_c > self.max_temp_c:
            raise ValueError("Inverted temperature range")
        return self


class WeatherSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True, allow_inf_nan=False)
    provider: Literal["Open-Meteo"] = "Open-Meteo"
    fetched_at: AwareDatetime
    valid_at: AwareDatetime
    temperature_c: float = Field(ge=-90, le=65, strict=True)
    humidity_pct: float = Field(ge=0, le=100, strict=True)
    wind_kmh: float = Field(ge=0, le=400, strict=True)
    daily: tuple[WeatherDay, ...] = Field(min_length=6, max_length=6)

    @model_validator(mode="after")
    def validate_timeline(self):
        delta = self.fetched_at - self.valid_at
        if not timedelta(minutes=-30) <= delta <= timedelta(hours=3):
            raise ValueError("Current model estimate is stale or in the future")
        local_day = self.valid_at.astimezone(INDIA_TZ).date()
        for index, item in enumerate(self.daily):
            offset = index - PAST_DAYS
            if item.day != local_day + timedelta(days=offset):
                raise ValueError("Weather dates not consecutive or incorrectly aligned")
            expected = "recent_model_estimate" if offset < 0 else "forecast"
            if item.kind != expected:
                raise ValueError("Weather period misclassified")
        return self


class WeatherContext(BaseModel):
    """Backend-owned, persisted with the report; never authored by the LLM."""
    model_config = ConfigDict(frozen=True)
    status: Literal["not_requested", "unavailable", "available"] = "not_requested"
    location: WeatherLocation | None = None
    snapshot: WeatherSnapshot | None = None

    @model_validator(mode="after")
    def consistent_status(self):
        if self.status == "available" and (self.location is None or self.snapshot is None):
            raise ValueError("Available weather requires source and location")
        if self.status == "unavailable" and (self.location is None or self.snapshot is not None):
            raise ValueError("Unavailable weather must not contain estimates")
        if self.status == "not_requested" and (self.location is not None or self.snapshot is not None):
            raise ValueError("No weather was requested")
        return self


class WeatherClient:
    """One HTTPS GET per explicit action, no retries and no credentials."""

    def __init__(self, get_fn: Callable | None = None, clock: Callable | None = None):
        self._get = get_fn or httpx.get
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def _request(self, url: str, params: dict) -> dict:
        from services.public_beta import public_beta_enabled
        try:
            if public_beta_enabled():
                from services.beta_model_guard import session_request_guard
                from tools.model_client import ModelClientError
                try:
                    with session_request_guard()():
                        response = self._get(url, params=params, timeout=8.0, follow_redirects=False)
                except ModelClientError:
                    raise WeatherError("Public beta external request capacity unavailable.") from None
            else:
                response = self._get(url, params=params, timeout=8.0, follow_redirects=False)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict) or payload.get("error"):
                raise ValueError("Invalid weather response")
            return payload
        except (httpx.HTTPError, ValueError, OSError):
            # Avoid logging a location, query, or provider response body.
            raise WeatherError("Weather provider is unavailable or returned invalid data.") from None

    def search_locations(self, town: str, language: str = "en") -> tuple[WeatherLocation, ...]:
        query = town.strip()
        if not 2 <= len(query) <= 80 or any(ord(c) < 32 for c in query):
            raise WeatherError("Enter a nearby public town or district name (2–80 characters).")
        data = self._request(GEOCODING_URL, {
            "name": query, "count": MAX_RESULTS, "countryCode": "IN",
            "language": "hi" if language == "hi" else "en", "format": "json",
        })
        rows = data.get("results", [])
        if not isinstance(rows, list):
            raise WeatherError("Location search returned invalid data.")
        found = []
        for row in rows[:MAX_RESULTS]:
            if not isinstance(row, dict) or row.get("country_code") != "IN":
                continue
            try:
                location = WeatherLocation(
                    name=row["name"], region=", ".join(dict.fromkeys(
                        part for part in (row.get("admin2"), row.get("admin1"))
                        if isinstance(part, str) and part.strip())),
                    latitude=row["latitude"], longitude=row["longitude"],
                )
            except (KeyError, ValidationError):
                continue
            if location not in found:
                found.append(location)
        return tuple(found)

    def fetch(self, location: WeatherLocation) -> WeatherSnapshot:
        data = self._request(FORECAST_URL, {
            "latitude": location.latitude, "longitude": location.longitude,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
            "daily": "temperature_2m_min,temperature_2m_max,precipitation_sum",
            "past_days": PAST_DAYS, "forecast_days": FORECAST_DAYS,
            "timezone": "Asia/Kolkata", "temperature_unit": "celsius",
            "wind_speed_unit": "kmh", "precipitation_unit": "mm",
        })
        try:
            # API returns the model grid point, which may differ slightly from
            # the town coordinate. Reject a remote or malformed grid response.
            latitude, longitude = data["latitude"], data["longitude"]
            if (type(latitude) not in {int, float} or type(longitude) not in {int, float}
                    or not abs(latitude - location.latitude) <= 1
                    or not abs(longitude - location.longitude) <= 1):
                raise ValueError("Unexpected forecast grid")
            if data["timezone"] not in {"Asia/Kolkata", "Asia/Calcutta"} or data["utc_offset_seconds"] != 19800:
                raise ValueError("Unexpected time zone")
            current_units = data["current_units"]
            daily_units = data["daily_units"]
            if any(current_units[key] != unit for key, unit in {
                "temperature_2m": "°C", "relative_humidity_2m": "%", "wind_speed_10m": "km/h",
            }.items()) or any(daily_units[key] != unit for key, unit in {
                "temperature_2m_min": "°C", "temperature_2m_max": "°C", "precipitation_sum": "mm",
            }.items()):
                raise ValueError("Unexpected weather units")
            current = data["current"]
            valid_at = datetime.fromisoformat(current["time"])
            if valid_at.tzinfo is not None:
                raise ValueError("Unexpected timestamp format")
            valid_at = valid_at.replace(tzinfo=INDIA_TZ)
            daily = data["daily"]
            keys = ("time", "temperature_2m_min", "temperature_2m_max", "precipitation_sum")
            if any(not isinstance(daily[k], list) or len(daily[k]) != 6 for k in keys):
                raise ValueError("Incomplete daily time series")
            days = tuple(WeatherDay(
                day=date.fromisoformat(daily["time"][i]),
                kind="recent_model_estimate" if i < PAST_DAYS else "forecast",
                min_temp_c=daily["temperature_2m_min"][i],
                max_temp_c=daily["temperature_2m_max"][i],
                precipitation_mm=daily["precipitation_sum"][i],
            ) for i in range(6))
            return WeatherSnapshot(
                fetched_at=self._clock(), valid_at=valid_at,
                temperature_c=current["temperature_2m"],
                humidity_pct=current["relative_humidity_2m"],
                wind_kmh=current["wind_speed_10m"], daily=days,
            )
        except (KeyError, TypeError, ValueError, AttributeError):
            raise WeatherError("Weather provider returned missing, stale or invalid values.") from None
