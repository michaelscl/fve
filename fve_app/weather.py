from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx

from .models import FORECAST_FIELDS, ForecastRow, Site


class WeatherClient:
    base_url = "https://api.met.no/weatherapi/locationforecast/2.0/complete"

    def __init__(self, user_agent: str, timezone_name: str) -> None:
        self.user_agent = user_agent
        self.timezone = ZoneInfo(timezone_name)

    async def fetch_next_day_forecast(self, site: Site) -> tuple[date, list[ForecastRow]]:
        async with httpx.AsyncClient(
            headers={"User-Agent": self.user_agent, "Accept": "application/json"},
            timeout=30.0,
        ) as client:
            response = await client.get(self.base_url, params={"lat": site.lat, "lon": site.lon})
            response.raise_for_status()
            payload = response.json()

        now_local = datetime.now(self.timezone)
        target_date = now_local.date() + timedelta(days=1)
        forecast_run_at = now_local.isoformat()

        rows: list[ForecastRow] = []
        for item in payload.get("properties", {}).get("timeseries", []):
            timestamp = datetime.fromisoformat(item["time"].replace("Z", "+00:00")).astimezone(UTC)
            local_date = timestamp.astimezone(self.timezone).date()
            if local_date != target_date:
                continue

            details = item.get("data", {}).get("instant", {}).get("details", {})
            values = {field_name: details.get(field_name) for field_name in FORECAST_FIELDS}
            rows.append(
                ForecastRow(
                    site_id=site.site_id,
                    timestamp=timestamp,
                    forecast_run_at=forecast_run_at,
                    values=values,
                )
            )
        return target_date, rows
