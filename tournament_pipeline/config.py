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
class SDRSettings:
    base_url: str = field(default_factory=lambda: _env("SDR_BASE_URL", "https://sdr.enetpulse.com"))
    username: str | None = field(default_factory=lambda: _env("SDR_USERNAME"))
    password: str | None = field(default_factory=lambda: _env("SDR_PASSWORD"))
    # Open item #3 in the spec: exact login endpoint/payload not yet confirmed.
    # Override once captured from DevTools during a manual login.
    login_path: str = field(default_factory=lambda: _env("SDR_LOGIN_PATH", "/login"))


@dataclass(frozen=True)
class SDCSettings:
    base_url: str = field(default_factory=lambda: _env("SDC_BASE_URL", "https://sdc.enetpulse.com"))
    username: str | None = field(default_factory=lambda: _env("SDC_USERNAME"))
    password: str | None = field(default_factory=lambda: _env("SDC_PASSWORD"))
    # Open item #2: unconfirmed whether SDC shares SDR's Laravel session/XSRF
    # pattern. Defaults to the same login path pending confirmation.
    login_path: str = field(default_factory=lambda: _env("SDC_LOGIN_PATH", "/login"))


@dataclass(frozen=True)
class SpocotoSettings:
    base_url: str = field(default_factory=lambda: _env("SPOCOTO_BASE_URL", "https://spocoto.enetpulse.com"))
    username: str | None = field(default_factory=lambda: _env("SPOCOTO_USERNAME"))
    password: str | None = field(default_factory=lambda: _env("SPOCOTO_PASSWORD"))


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
class Settings:
    sdr: SDRSettings = field(default_factory=SDRSettings)
    sdc: SDCSettings = field(default_factory=SDCSettings)
    spocoto: SpocotoSettings = field(default_factory=SpocotoSettings)
    sheets: SheetsSettings = field(default_factory=SheetsSettings)
    enrichment: EnrichmentSettings = field(default_factory=EnrichmentSettings)
    output_dir: Path = field(default_factory=lambda: Path(_env("OUTPUT_DIR", "./output")))


def get_settings() -> Settings:
    return Settings()
