"""Application-level configuration via pydantic-settings."""

import sys
from enum import Enum

from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings


class LogLevel(str, Enum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class AppConfig(BaseSettings):
    log_level: LogLevel = Field(default=LogLevel.INFO, alias="TECH_DEMO_LOG_LEVEL")
    default_display: str = Field(default=":0", alias="TECH_DEMO_DISPLAY")
    ffmpeg_path: str = Field(default="ffmpeg", alias="TECH_DEMO_FFMPEG_PATH")
    xdotool_path: str = Field(default="xdotool", alias="TECH_DEMO_XDOTOOL_PATH")
    tmux_path: str = Field(default="tmux", alias="TECH_DEMO_TMUX_PATH")

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


def load_config() -> AppConfig:
    try:
        return AppConfig()
    except ValidationError as e:
        print(f"Configuration error:\n{e}")
        sys.exit(1)
