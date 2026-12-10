"""Settings from environment variables (or .env). See .env.example."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

ROOT = Path(__file__).resolve().parents[2]


def _env(name: str, default: str = "") -> str:
    value = os.getenv(name)
    return value if value not in (None, "") else default


@dataclass
class Settings:
    db_path: Path
    output_dir: Path
    max_rows: int  # hard cap on rows a query may return
    display_rows: int  # rows shown to the LLM per query
    query_timeout_s: float
    max_steps: int  # tool calls before the agent is stopped
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    price_input_per_m: float
    price_output_per_m: float

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            db_path=Path(_env("DB_PATH", str(ROOT / "data" / "shop.db"))),
            output_dir=Path(_env("OUTPUT_DIR", str(ROOT / "outputs"))),
            max_rows=int(_env("MAX_ROWS", "10000")),
            display_rows=int(_env("DISPLAY_ROWS", "50")),
            query_timeout_s=float(_env("QUERY_TIMEOUT_S", "5")),
            max_steps=int(_env("MAX_STEPS", "8")),
            llm_base_url=_env("LLM_BASE_URL"),
            llm_api_key=_env("LLM_API_KEY"),
            llm_model=_env("LLM_MODEL"),
            price_input_per_m=float(_env("LLM_PRICE_INPUT_PER_M", "0")),
            price_output_per_m=float(_env("LLM_PRICE_OUTPUT_PER_M", "0")),
        )

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_model and (self.llm_api_key or self.llm_base_url))
