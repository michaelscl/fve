from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from influxdb_client import InfluxDBClient, Point, WritePrecision
from influxdb_client.client.write_api import SYNCHRONOUS

from .config import Settings
from .models import FORECAST_FIELDS, ForecastRow, Site


class InfluxRepository:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.timezone = ZoneInfo(settings.app_timezone)
        self.client = InfluxDBClient(
            url=settings.influx_url,
            token=settings.influx_token,
            org=settings.influx_org,
        )
        self.query_api = self.client.query_api()
        self.write_api = self.client.write_api(write_options=SYNCHRONOUS)
        self.delete_api = self.client.delete_api()

    def close(self) -> None:
        self.client.close()

    @staticmethod
    def _to_bool(value: object) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.lower() == "true"
        return bool(value)

    def _local_day_bounds_utc(self, target_date: date) -> tuple[datetime, datetime]:
        local_start = datetime.combine(target_date, time.min, tzinfo=self.timezone)
        local_stop = local_start + timedelta(days=1)
        return local_start.astimezone(UTC), local_stop.astimezone(UTC)

    def list_sites(self, include_inactive: bool = False) -> list[Site]:
        filter_active = "" if include_inactive else '|> filter(fn: (r) => r.active == true)'
        query = f'''
latest = from(bucket: "{self.settings.influx_bucket}")
  |> range(start: 0)
  |> filter(fn: (r) => r._measurement == "fve_sites")
  |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")
  |> group(columns: ["site_id"])
  |> sort(columns: ["_time"], desc: true)
  |> limit(n: 1)
  {filter_active}
  |> sort(columns: ["name"])

latest
'''
        tables = self.query_api.query(query)
        sites: list[Site] = []
        for table in tables:
            for record in table.records:
                values = record.values
                sites.append(
                    Site(
                        site_id=str(values["site_id"]),
                        name=str(values["name"]),
                        lat=float(values["lat"]),
                        lon=float(values["lon"]),
                        slope=float(values["slope"]),
                        azimuth=float(values["azimuth"]),
                        active=self._to_bool(values["active"]),
                        updated_at=record.get_time().astimezone(UTC),
                    )
                )
        return sites

    def get_site(self, site_id: str) -> Site | None:
        query = f'''
from(bucket: "{self.settings.influx_bucket}")
  |> range(start: 0)
  |> filter(fn: (r) => r._measurement == "fve_sites" and r.site_id == "{site_id}")
  |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")
  |> sort(columns: ["_time"], desc: true)
  |> limit(n: 1)
'''
        tables = self.query_api.query(query)
        for table in tables:
            for record in table.records:
                values = record.values
                return Site(
                    site_id=str(values["site_id"]),
                    name=str(values["name"]),
                    lat=float(values["lat"]),
                    lon=float(values["lon"]),
                    slope=float(values["slope"]),
                    azimuth=float(values["azimuth"]),
                    active=self._to_bool(values["active"]),
                    updated_at=record.get_time().astimezone(UTC),
                )
        return None

    def save_site(
        self,
        *,
        site_id: str,
        name: str,
        lat: float,
        lon: float,
        slope: float,
        azimuth: float,
        active: bool = True,
    ) -> None:
        point = (
            Point("fve_sites")
            .tag("site_id", site_id)
            .field("name", name)
            .field("lat", lat)
            .field("lon", lon)
            .field("slope", slope)
            .field("azimuth", azimuth)
            .field("active", active)
            .time(datetime.now(UTC), WritePrecision.NS)
        )
        self.write_api.write(bucket=self.settings.influx_bucket, org=self.settings.influx_org, record=point)

    def soft_delete_site(self, site_id: str) -> None:
        site = self.get_site(site_id)
        if not site:
            return
        self.save_site(
            site_id=site.site_id,
            name=site.name,
            lat=site.lat,
            lon=site.lon,
            slope=site.slope,
            azimuth=site.azimuth,
            active=False,
        )

    def replace_forecast_rows(self, site_id: str, target_date: date, rows: Iterable[ForecastRow]) -> None:
        start, stop = self._local_day_bounds_utc(target_date)
        predicate = '_measurement="weather_forecast_hourly" AND site_id="%s"' % site_id
        self.delete_api.delete(
            start=start,
            stop=stop,
            predicate=predicate,
            bucket=self.settings.influx_bucket,
            org=self.settings.influx_org,
        )

        points: list[Point] = []
        for row in rows:
            point = (
                Point("weather_forecast_hourly")
                .tag("site_id", row.site_id)
                .field("forecast_run_at", row.forecast_run_at)
                .time(row.timestamp, WritePrecision.NS)
            )
            for field_name in FORECAST_FIELDS:
                value = row.values.get(field_name)
                if value is not None:
                    point.field(field_name, float(value))
            points.append(point)
        if points:
            self.write_api.write(bucket=self.settings.influx_bucket, org=self.settings.influx_org, record=points)

    def list_forecasts(self, *, target_date: date, site_id: str | None = None) -> list[dict]:
        start, stop = self._local_day_bounds_utc(target_date)
        site_filter = f'and r.site_id == "{site_id}"' if site_id else ""
        query = f'''
from(bucket: "{self.settings.influx_bucket}")
  |> range(start: {start.isoformat()}, stop: {stop.isoformat()})
  |> filter(fn: (r) => r._measurement == "weather_forecast_hourly" {site_filter})
  |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")
  |> sort(columns: ["site_id", "_time"])
'''
        tables = self.query_api.query(query)
        rows: list[dict] = []
        for table in tables:
            for record in table.records:
                values = record.values
                row = {
                    "site_id": str(values["site_id"]),
                    "timestamp": record.get_time().astimezone(UTC),
                    "forecast_run_at": values.get("forecast_run_at", ""),
                }
                for field_name in FORECAST_FIELDS:
                    row[field_name] = values.get(field_name)
                rows.append(row)
        return rows
