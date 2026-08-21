"""Google Sheets ("MDE sheet") reader/writer.

Confirmed schema: 4 columns — ``Rank | Participant | Points | Comment``.
``Comment`` holds ``Q`` for qualifiers at non-final events; final events use
medals instead (see ``tournament_pipeline.spocoto``). Row colors carry no
semantic meaning and are ignored.

Requires a Google Cloud service account JSON key (see .env.example /
README for the one-time setup) shared with edit access on the target
sheet.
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
    """Thin wrapper around gspread for the MDE sheet's fixed 4-column schema."""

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

    def open_worksheet(self, sheet_id: str | None = None, worksheet_name: str | None = None):
        sheet_id = sheet_id or self.settings.default_sheet_id
        if not sheet_id:
            raise RuntimeError("No sheet_id given and MDE_SHEET_ID is not configured")
        spreadsheet = self._client().open_by_key(sheet_id)
        return spreadsheet.worksheet(worksheet_name) if worksheet_name else spreadsheet.sheet1

    def read_rows(self, sheet_id: str | None = None, worksheet_name: str | None = None) -> list[dict[str, str]]:
        """Read the sheet back as a list of dicts keyed by the header row.

        Used after a human has manually reviewed/edited the sheet (e.g.
        resolved ambiguous mappings) so the pipeline can pick up the result.
        """
        ws = self.open_worksheet(sheet_id, worksheet_name)
        return ws.get_all_records()

    def write_rows(
        self,
        rows: Iterable[dict[str, Any]],
        sheet_id: str | None = None,
        worksheet_name: str | None = None,
        columns: list[str] = MDE_COLUMNS,
        clear_first: bool = True,
    ) -> None:
        """Populate the sheet from a normalized list of dicts.

        Each dict is expected to have keys matching ``columns`` (case-
        insensitively): rank, participant, points, comment.
        """
        ws = self.open_worksheet(sheet_id, worksheet_name)
        rows = list(rows)

        lower_columns = [c.lower() for c in columns]
        values = [columns]
        for row in rows:
            lower_row = {k.lower(): v for k, v in row.items()}
            values.append([lower_row.get(col, "") for col in lower_columns])

        if clear_first:
            ws.clear()
        ws.update(values, value_input_option="USER_ENTERED")
