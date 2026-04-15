from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


FORECAST_FIELDS = (
    "air_temperature",
    "cloud_area_fraction_high",
    "cloud_area_fraction_low",
    "cloud_area_fraction_medium",
    "dew_point_temperature",
    "fog_area_fraction",
    "relative_humidity",
)


@dataclass
class Site:
    site_id: str
    name: str
    lat: float
    lon: float
    slope: float
    azimuth: float
    active: bool
    updated_at: datetime


@dataclass
class ForecastRow:
    site_id: str
    timestamp: datetime
    forecast_run_at: str
    values: dict[str, float | None]
