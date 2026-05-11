from functools import lru_cache
from pathlib import Path
from pydantic import BaseModel


class Settings(BaseModel):
    """Runtime settings kept small for a personal MVP deployment."""

    database_path: Path = Path("data/app.db")


@lru_cache
def get_settings() -> Settings:
    return Settings()

