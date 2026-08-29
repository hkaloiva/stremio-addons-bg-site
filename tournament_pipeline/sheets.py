"""Google Sheets writer — convenience-only review output.

The CSV file is the actual deliverable (see ``tournament_pipeline.output``);
writing to a sheet tab is optional and purely for human review. Every run
creates a *new* tab — an existing tab is never overwritten, since it might
hold another tournament's data or in-progress manual edits.

Requires a Google Cloud service account JSON key (see .env.example /
README for the one-time setup) shared with edit access on the target
spreadsheet.
"""

from __future__ import annotations

from typing import Any, Iterable

import gspread
from google.oauth2.service_account import Credentials

from .config import SheetsSettings, get_settings

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.readonly",
]

MDE_COLUMNS = ["Rank", "Participant", "Points", "Comment"]


class SheetsClient:
    """Thin wrapper around gspread that only ever adds new tabs."""

    def __init__(self, settings: SheetsSettings | None = None):
        self.settings = settings or get_settings().sheets
        self._gc: gspread.Client | None = None

    def _client(self) -> gspread.Client:
        if self._gc is None:
            if not self.settings.service_account_file:
                raise RuntimeError("GOOGLE_SERVICE_ACCOUNT_FILE is not configured")
            creds = Credentials.from_service_account_file(
                self.settings.service_account_file, scopes=SCOPES
            )
            self._gc = gspread.authorize(creds)
        return self._gc

    def _unique_title(self, spreadsheet: gspread.Spreadsheet, desired_title: str) -> str:
        existing = {ws.title for ws in spreadsheet.worksheets()}
        if desired_title not in existing:
            return desired_title
        n = 2
        while f"{desired_title} ({n})" in existing:
            n += 1
        return f"{desired_title} ({n})"

    def write_new_tab(
        self,
        rows: Iterable[dict[str, Any]],
        tab_name: str,
        sheet_id: str | None = None,
        columns: list[str] = MDE_COLUMNS,
    ) -> str:
        """Create a brand-new tab named ``tab_name`` (auto-suffixed if that
        name is already taken) and populate it. Never touches existing tabs.

        Returns the actual tab title used.
        """
        sheet_id = sheet_id or self.settings.default_sheet_id
        if not sheet_id:
            raise RuntimeError("No sheet_id given and MDE_SHEET_ID is not configured")

        rows = list(rows)
        spreadsheet = self._client().open_by_key(sheet_id)
        title = self._unique_title(spreadsheet, tab_name)
        ws = spreadsheet.add_worksheet(title=title, rows=max(len(rows) + 1, 10), cols=len(columns))

        lower_columns = [c.lower() for c in columns]
        values = [columns]
        for row in rows:
            lower_row = {k.lower(): v for k, v in row.items()}
            values.append([lower_row.get(col, "") for col in lower_columns])

        ws.update(values, value_input_option="USER_ENTERED")
        return title
