from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from .config import get_settings
from .dependencies import get_forecast_service, get_repository
from .influx import InfluxRepository
from .schemas import SiteForm
from .services import ForecastService


templates = Jinja2Templates(directory="fve_app/templates")
settings = get_settings()
app_timezone = ZoneInfo(settings.app_timezone)
scheduler = AsyncIOScheduler(timezone=app_timezone)


@asynccontextmanager
async def lifespan(_: FastAPI):
    hour, minute = map(int, settings.fetch_time.split(":"))
    scheduler.add_job(
        scheduled_fetch,
        trigger="cron",
        hour=hour,
        minute=minute,
        id="daily-forecast-fetch",
        replace_existing=True,
    )
    scheduler.start()
    yield
    scheduler.shutdown(wait=False)


app = FastAPI(title="FVE Forecast Service", lifespan=lifespan)


async def scheduled_fetch() -> None:
    service = get_forecast_service()
    try:
        await service.fetch_for_all_sites()
    finally:
        service.repository.close()


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
async def index() -> RedirectResponse:
    return RedirectResponse("/sites", status_code=303)


@app.get("/sites", response_class=HTMLResponse)
async def sites_page(request: Request, repo: InfluxRepository = Depends(get_repository)) -> HTMLResponse:
    try:
        sites = repo.list_sites(include_inactive=True)
        return templates.TemplateResponse(
            name="sites.html",
            request=request,
            context={
                "sites": sites,
                "editing_site": None,
                "form_action": "/sites",
                "page_title": "FVE",
            },
        )
    finally:
        repo.close()


@app.get("/sites/new", response_class=HTMLResponse)
async def sites_new(request: Request, repo: InfluxRepository = Depends(get_repository)) -> HTMLResponse:
    try:
        sites = repo.list_sites(include_inactive=True)
        return templates.TemplateResponse(
            name="sites.html",
            request=request,
            context={
                "sites": sites,
                "editing_site": None,
                "form_action": "/sites",
                "page_title": "Nova FVE",
            },
        )
    finally:
        repo.close()


@app.post("/sites")
async def create_site(
    name: str = Form(...),
    lat: float = Form(...),
    lon: float = Form(...),
    slope: float = Form(...),
    azimuth: float = Form(...),
    repo: InfluxRepository = Depends(get_repository),
) -> RedirectResponse:
    try:
        data = SiteForm(name=name, lat=lat, lon=lon, slope=slope, azimuth=azimuth)
        repo.save_site(site_id=str(uuid4()), **data.model_dump())
        return RedirectResponse("/sites", status_code=303)
    finally:
        repo.close()


@app.get("/sites/{site_id}/edit", response_class=HTMLResponse)
async def edit_site_page(request: Request, site_id: str, repo: InfluxRepository = Depends(get_repository)) -> HTMLResponse:
    try:
        sites = repo.list_sites(include_inactive=True)
        editing_site = repo.get_site(site_id)
        if not editing_site:
            raise HTTPException(status_code=404, detail="Site not found")
        return templates.TemplateResponse(
            name="sites.html",
            request=request,
            context={
                "sites": sites,
                "editing_site": editing_site,
                "form_action": f"/sites/{site_id}",
                "page_title": "Uprava FVE",
            },
        )
    finally:
        repo.close()


@app.post("/sites/{site_id}")
async def update_site(
    site_id: str,
    name: str = Form(...),
    lat: float = Form(...),
    lon: float = Form(...),
    slope: float = Form(...),
    azimuth: float = Form(...),
    repo: InfluxRepository = Depends(get_repository),
) -> RedirectResponse:
    try:
        existing = repo.get_site(site_id)
        if not existing:
            raise HTTPException(status_code=404, detail="Site not found")
        data = SiteForm(name=name, lat=lat, lon=lon, slope=slope, azimuth=azimuth)
        repo.save_site(site_id=site_id, active=existing.active, **data.model_dump())
        return RedirectResponse("/sites", status_code=303)
    finally:
        repo.close()


@app.post("/sites/{site_id}/delete")
async def delete_site(site_id: str, repo: InfluxRepository = Depends(get_repository)) -> RedirectResponse:
    try:
        repo.soft_delete_site(site_id)
        return RedirectResponse("/sites", status_code=303)
    finally:
        repo.close()


@app.get("/forecasts", response_class=HTMLResponse)
async def forecasts_page(
    request: Request,
    site_id: str | None = None,
    date_value: str | None = None,
    repo: InfluxRepository = Depends(get_repository),
    service: ForecastService = Depends(get_forecast_service),
) -> HTMLResponse:
    try:
        target_date = date.fromisoformat(date_value) if date_value else datetime.now(app_timezone).date() + timedelta(days=1)
        sites = repo.list_sites(include_inactive=False)
        site_lookup = {site.site_id: site.name for site in sites}
        rows = service.list_forecasts(target_date, site_id)
        for row in rows:
            row["site_name"] = site_lookup.get(row["site_id"], row["site_id"])
            row["timestamp_local"] = row["timestamp"].astimezone(app_timezone)
        return templates.TemplateResponse(
            name="forecasts.html",
            request=request,
            context={
                "rows": rows,
                "sites": sites,
                "selected_site_id": site_id,
                "selected_date": target_date.isoformat(),
            },
        )
    finally:
        repo.close()
        service.repository.close()


@app.post("/jobs/fetch-now")
async def fetch_now(service: ForecastService = Depends(get_forecast_service)) -> RedirectResponse:
    try:
        await service.fetch_for_all_sites()
        return RedirectResponse("/forecasts", status_code=303)
    finally:
        service.repository.close()
