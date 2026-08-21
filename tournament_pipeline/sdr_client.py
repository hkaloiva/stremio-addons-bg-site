"""Client for the SDR (Smart Data Relation) Laravel JSON API.

Confirmed (from the browser Network tab): session auth via a
``laravel_session`` cookie plus an ``XSRF-TOKEN`` cookie that must be
echoed back as the ``X-XSRF-TOKEN`` header, and a working
``GET /api/external-objects`` endpoint that returns paginated results
including a ``mappingLog`` field explaining why auto-mapping failed.

NOT yet confirmed (Open Item #3 in the build spec): the exact login POST
endpoint and payload shape. ``SDRClient.login`` assumes a standard Laravel
form login (visit the login page to seed the XSRF cookie, then POST
credentials) — update it once the real request has been captured from
DevTools during a manual login.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Iterator
from urllib.parse import unquote

import requests

from .config import SDRSettings, get_settings

logger = logging.getLogger(__name__)

XSRF_COOKIE_NAME = "XSRF-TOKEN"
XSRF_HEADER_NAME = "X-XSRF-TOKEN"


class SDRAuthError(RuntimeError):
    """Raised when login to SDR fails or the session cannot be established."""


class SDRClient:
    """Thin client wrapping a single authenticated ``requests.Session``."""

    def __init__(self, settings: SDRSettings | None = None):
        self.settings = settings or get_settings().sdr
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})
        self._authenticated = False

    def _sync_xsrf_header(self) -> None:
        token = self.session.cookies.get(XSRF_COOKIE_NAME)
        if token:
            self.session.headers[XSRF_HEADER_NAME] = unquote(token)

    def login(self) -> None:
        """Log in once; the session/XSRF cookies are reused for later calls."""
        if not self.settings.username or not self.settings.password:
            raise SDRAuthError("SDR_USERNAME / SDR_PASSWORD are not configured")

        login_url = f"{self.settings.base_url}{self.settings.login_path}"

        resp = self.session.get(login_url, timeout=15)
        resp.raise_for_status()
        self._sync_xsrf_header()

        resp = self.session.post(
            login_url,
            data={"email": self.settings.username, "password": self.settings.password},
            timeout=15,
        )
        resp.raise_for_status()
        self._sync_xsrf_header()

        if "laravel_session" not in self.session.cookies.get_dict():
            raise SDRAuthError(
                "Login request completed but no laravel_session cookie was set — "
                "the login endpoint/payload shape likely needs updating "
                "(see Open Item #3 in docs/tournament-automation-spec.md)."
            )
        self._authenticated = True
        logger.info("Authenticated with SDR as %s", self.settings.username)

    def _ensure_authenticated(self) -> None:
        if not self._authenticated:
            self.login()

    def get_external_objects(
        self,
        *,
        page: int = 1,
        per_page: int = 50,
        status: str | None = None,
        provider: str | None = None,
        sport: str | None = None,
        participant_type: str | None = None,
        country: str | None = None,
        extra_params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Wraps ``GET /api/external-objects`` with the filters seen in the UI."""
        self._ensure_authenticated()

        params: dict[str, Any] = {"page": page, "per_page": per_page}
        optional = {
            "status": status,
            "provider": provider,
            "sport": sport,
            "participant_type": participant_type,
            "country": country,
        }
        params.update({k: v for k, v in optional.items() if v is not None})
        if extra_params:
            params.update(extra_params)

        url = f"{self.settings.base_url}/api/external-objects"
        resp = self.session.get(url, params=params, timeout=15)
        resp.raise_for_status()
        return resp.json()

    def iter_external_objects(self, *, per_page: int = 50, **filters: Any) -> Iterator[dict[str, Any]]:
        """Generator that walks every page of external-objects for the given filters."""
        page = 1
        while True:
            payload = self.get_external_objects(page=page, per_page=per_page, **filters)
            items = payload.get("data", payload.get("items", []))
            if not items:
                return
            yield from items

            meta = payload.get("meta", {})
            last_page = meta.get("last_page")
            if last_page is not None:
                if page >= last_page:
                    return
            elif len(items) < per_page:
                return
            page += 1


@dataclass
class UnmappedEntry:
    external_id: Any
    name: str
    sport: str | None
    provider: str | None
    status: str | None
    mapping_log: str | None


def build_unmapped_report(objects: list[dict[str, Any]]) -> list[UnmappedEntry]:
    """Turn raw external-objects rows into a compact report, surfacing mappingLog
    so it's no longer necessary to open the SDR UI to see why auto-map failed."""
    return [
        UnmappedEntry(
            external_id=obj.get("id"),
            name=obj.get("name") or obj.get("full_name") or "?",
            sport=obj.get("sport"),
            provider=obj.get("provider"),
            status=obj.get("status"),
            mapping_log=obj.get("mappingLog"),
        )
        for obj in objects
    ]


def format_unmapped_report(entries: list[UnmappedEntry]) -> str:
    if not entries:
        return "No unmapped external objects found for the given filters."

    lines = [f"{len(entries)} unmapped external object(s):", ""]
    for e in entries:
        lines.append(
            f"- [{e.external_id}] {e.name}  (sport={e.sport}, provider={e.provider}, status={e.status})"
        )
        if e.mapping_log:
            lines.append(f"    reason: {e.mapping_log}")
    return "\n".join(lines)
