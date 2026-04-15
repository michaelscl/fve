from pydantic import BaseModel, Field


class SiteForm(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    slope: float = Field(ge=0, le=90)
    azimuth: float = Field(ge=0, le=360)
