# FVE Forecast Service

> Upozornění: Toto je pracovní nefunkční verze určená pro vývoj a návrh řešení. Nepředpokládejte, že aplikace je kompletně dokončená nebo připravená pro produkční použití.

Dockerized aplikace pro evidenci FVE a ukládání hodinové předpovědi počasí do InfluxDB.

## Co umí

- CRUD správa FVE přes web
- denní nebo ruční načtení forecastu z `met.no`
- ukládání forecastů do InfluxDB 2.x
- webový přehled FVE a forecastů
- samostatně dostupné InfluxDB UI na `http://localhost:8086`

## Spuštění

1. Zkopírujte `.env.example` na `.env` a upravte hesla, tokeny a `METNO_USER_AGENT`.
2. Spusťte:

```powershell
docker compose up -d --build
```

Na Linuxu můžete místo toho použít připravené skripty:

```bash
./start.sh
./stop.sh
./reset.sh
```

`./reset.sh` smaže i Docker volumes, tedy i uložená data InfluxDB.

3. Otevřete:
   - aplikaci: `http://localhost:8000`
   - InfluxDB UI: `http://localhost:8086`

## Poznámky ke konfiguraci

- `FETCH_TIME` je denní čas ve formátu `HH:MM` v časové zóně `APP_TIMEZONE`
- `INFLUX_TOKEN` musí mít právo číst i zapisovat do bucketu `INFLUX_BUCKET`
- `METNO_USER_AGENT` musí být vlastní identifikace aplikace, jinak může `met.no` vracet `403`

## Datový model

- measurement `fve_sites`
  - tag: `site_id`
  - fields: `name`, `lat`, `lon`, `slope`, `azimuth`, `active`
- measurement `weather_forecast_hourly`
  - tag: `site_id`
  - fields: `air_temperature`, `cloud_area_fraction_high`, `cloud_area_fraction_low`, `cloud_area_fraction_medium`, `dew_point_temperature`, `fog_area_fraction`, `relative_humidity`, `forecast_run_at`

Aktuální stav FVE je vždy poslední záznam pro daný `site_id`. Smazání je řešené jako soft-delete přes `active=false`.
