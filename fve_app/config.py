from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    influx_url: str = Field(..., alias="INFLUX_URL")
    influx_org: str = Field(..., alias="INFLUX_ORG")
    influx_bucket: str = Field(..., alias="INFLUX_BUCKET")
    influx_token: str = Field(..., alias="INFLUX_TOKEN")
    app_timezone: str = Field(default="Europe/Prague", alias="APP_TIMEZONE")
    fetch_time: str = Field(default="06:00", alias="FETCH_TIME")
    metno_user_agent: str = Field(..., alias="METNO_USER_AGENT")
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")

    @field_validator("fetch_time")
    @classmethod
    def validate_fetch_time(cls, value: str) -> str:
        hour, minute = value.split(":")
        if not (0 <= int(hour) <= 23 and 0 <= int(minute) <= 59):
            raise ValueError("FETCH_TIME must be in HH:MM format")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
