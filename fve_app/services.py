from __future__ import annotations

from datetime import date

from .influx import InfluxRepository
from .weather import WeatherClient


class ForecastService:
    def __init__(self, repository: InfluxRepository, weather_client: WeatherClient) -> None:
        self.repository = repository
        self.weather_client = weather_client

    async def fetch_for_all_sites(self) -> dict[str, int]:
        sites = self.repository.list_sites(include_inactive=False)
        imported = 0
        total_rows = 0
        for site in sites:
            target_date, rows = await self.weather_client.fetch_next_day_forecast(site)
            self.repository.replace_forecast_rows(site.site_id, target_date, rows)
            imported += 1
            total_rows += len(rows)
        return {"sites": imported, "rows": total_rows}

    def list_forecasts(self, target_date: date, site_id: str | None) -> list[dict]:
        return self.repository.list_forecasts(target_date=target_date, site_id=site_id)
