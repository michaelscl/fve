from __future__ import annotations

from .config import get_settings
from .influx import InfluxRepository
from .services import ForecastService
from .weather import WeatherClient


def get_repository() -> InfluxRepository:
    settings = get_settings()
    return InfluxRepository(settings)


def get_forecast_service() -> ForecastService:
    settings = get_settings()
    repository = InfluxRepository(settings)
    weather_client = WeatherClient(settings.metno_user_agent, settings.app_timezone)
    return ForecastService(repository, weather_client)
