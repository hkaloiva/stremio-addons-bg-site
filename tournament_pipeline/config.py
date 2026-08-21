"""Environment-based settings for the tournament pipeline.

All values are read from environment variables (optionally loaded from a
``.env`` file via python-dotenv). See ``.env.example`` for the full list.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _env(name: str, default: str | None = None) -> str | None:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class SheetsSettings:
    service_account_file: str | None = field(
        default_factory=lambda: _env("GOOGLE_SERVICE_ACCOUNT_FILE")
    )
    default_sheet_id: str | None = field(default_factory=lambda: _env("MDE_SHEET_ID"))


@dataclass(frozen=True)
class EnrichmentSettings:
    whoranked_base_url: str = field(
        default_factory=lambda: _env("WHORANKED_BASE_URL", "https://whoranked.com")
    )
    request_timeout: float = field(default_factory=lambda: float(_env("HTTP_TIMEOUT", "15")))


@dataclass(frozen=True)
class SearchSettings:
    # No-API-key default. Swap in a paid provider (Bing/Google Custom
    # Search/SerpAPI) here if this gets rate-limited/blocked.
    provider: str = field(default_factory=lambda: _env("SEARCH_PROVIDER", "duckduckgo"))
    max_results: int = field(default_factory=lambda: int(_env("SEARCH_MAX_RESULTS", "10")))
    request_timeout: float = field(default_factory=lambda: float(_env("HTTP_TIMEOUT", "15")))


@dataclass(frozen=True)
class Settings:
    sheets: SheetsSettings = field(default_factory=SheetsSettings)
    enrichment: EnrichmentSettings = field(default_factory=EnrichmentSettings)
    search: SearchSettings = field(default_factory=SearchSettings)
    output_dir: Path = field(default_factory=lambda: Path(_env("OUTPUT_DIR", "./output")))


def get_settings() -> Settings:
    return Settings()
