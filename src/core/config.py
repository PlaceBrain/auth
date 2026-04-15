import logging
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, PostgresDsn
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).parent.parent.parent


class AppSettings(BaseModel):
    debug: bool = Field(default=False)
    port: int = Field(default=50051)


class LoggingConfig(BaseModel):
    level: Literal[
        "debug",
        "info",
        "warning",
        "error",
        "critical",
    ] = Field(default="info")
    format: str = Field(
        default=(
            "[%(asctime)s.%(msecs)03d] %(module)10s:%(lineno)-3d %(levelname)-7s - %(message)s"
        )
    )
    date_format: str = Field(default="%Y-%m-%d %H:%M:%S")

    @property
    def level_value(self) -> int:
        return logging.getLevelNamesMapping()[self.level.upper()]


class JWTConfig(BaseModel):
    secret: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30


class SmtpConfig(BaseModel):
    host: str
    port: int = 587
    username: str
    password: str
    from_addr: str


class OtpConfig(BaseModel):
    expire_minutes: int = 5
    max_attempts: int = 5
    resend_cooldown_seconds: int = 60


class PostgresConfig(BaseModel):
    url: PostgresDsn = Field(default=...)
    echo: bool = Field(default=False)
    echo_pool: bool = Field(default=False)
    pool_size: int = Field(default=10)
    max_overflow: int = Field(default=5)
    pool_pre_ping: bool = Field(default=True)
    pool_timeout: int = Field(default=30)


class KafkaConfig(BaseModel):
    url: str = Field(default="placebrain-kafka:19092")


class Settings(BaseSettings):
    app: AppSettings = Field(default=...)
    logging: LoggingConfig = Field(default=...)
    database: PostgresConfig = Field(default=...)
    jwt: JWTConfig = Field(default=...)
    smtp: SmtpConfig = Field(default=...)
    otp: OtpConfig = Field(default_factory=OtpConfig)
    kafka: KafkaConfig = Field(default_factory=KafkaConfig)

    class Config:
        env_file = BASE_DIR / ".env"
        env_file_encoding = "utf-8"
        env_nested_delimiter = "__"
