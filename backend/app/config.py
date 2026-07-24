from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    database_path: Path = Path(
        os.getenv("LEARNING_ASSISTANT_DB", ROOT / "data" / "learning_assistant.db")
    )
    max_upload_bytes: int = 12 * 1024 * 1024
    max_web_bytes: int = 4 * 1024 * 1024


settings = Settings()
