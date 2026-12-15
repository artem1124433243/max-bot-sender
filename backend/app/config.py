from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[1]


class PathSettings(BaseModel):
    @field_validator("path", mode="before", check_fields=False)
    @classmethod
    def resolve_path(cls, value):
        value = Path(value).expanduser()
        return value if value.is_absolute() else BASE_DIR / value


class AppSettings(BaseModel):
    name: str = "MAX Publikator"
    env: str = "local"
    debug: bool = False
    timezone: str = "Asia/Yekaterinburg"
    require_auth: bool = True
    public_url: str = ""
    max_confirmation: bool = True
    chief_admin_phone: str = "+79826592788"
    chief_admin_token: str = ""
    chief_admin_user_id: int | None = None
    blocked_user_ids: list[int] = Field(default_factory=list)


class ApiSettings(BaseModel):
    host: str = "127.0.0.1"
    port: int = Field(default=8080, ge=1, le=65535)


class DbSettings(PathSettings):
    path: Path = BASE_DIR / "var" / "maxbot.sqlite3"


class PlanSettings(PathSettings):
    path: Path = BASE_DIR / "var" / "incoming" / "plan.xlsx"


class RegistrySettings(PathSettings):
    path: Path = BASE_DIR / "var" / "incoming" / "channels.xlsx"


class JournalSettings(PathSettings):
    path: Path = BASE_DIR / "var" / "journal" / "journal.csv"


class MaxApiSettings(BaseModel):
    bot_token: SecretStr = SecretStr("")
    transport: str = "mock"


class MailSettings(BaseModel):
    host: str = ""
    port: int = Field(default=587, ge=1, le=65535)
    username: str = ""
    password: SecretStr = SecretStr("")
    from_address: str = ""
    notify_to: str = ""


class ScheduleSettings(BaseModel):
    enabled: bool = False
    hour: int = Field(default=9, ge=0, le=23)
    minute: int = Field(default=0, ge=0, le=59)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="MAXBOT_",
        env_nested_delimiter="__",
        env_file=(BASE_DIR / ".env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app: AppSettings = Field(default_factory=AppSettings)
    api: ApiSettings = Field(default_factory=ApiSettings)
    db: DbSettings = Field(default_factory=DbSettings)
    plan: PlanSettings = Field(default_factory=PlanSettings)
    registry: RegistrySettings = Field(default_factory=RegistrySettings)
    journal: JournalSettings = Field(default_factory=JournalSettings)
    max_api: MaxApiSettings = Field(default_factory=MaxApiSettings)
    mail: MailSettings = Field(default_factory=MailSettings)
    schedule: ScheduleSettings = Field(default_factory=ScheduleSettings)

    def public_dump(self) -> dict:
        data = self.model_dump(mode="json")
        for section, field_name in (
            ("max_api", "bot_token"),
            ("mail", "password"),
            ("app", "chief_admin_token"),
        ):
            if data[section][field_name]:
                data[section][field_name] = "***"
        return data


@lru_cache
def get_settings() -> Settings:
    return Settings()
