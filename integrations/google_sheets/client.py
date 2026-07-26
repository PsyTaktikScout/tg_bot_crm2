from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import structlog
from google.auth.transport.requests import Request as AuthRequest
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

from core.exceptions import ActionError

log = structlog.get_logger()

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


class SheetsClient:
    def __init__(self, credentials_file: str, spreadsheet_id: str) -> None:
        self._spreadsheet_id = spreadsheet_id
        self._credentials_file = credentials_file
        self._service = self._build_service()

    def _build_service(self) -> Any:
        creds_path = Path(self._credentials_file)
        if not creds_path.exists():
            log.warning("sheets.credentials_not_found", path=self._credentials_file)
            return None

        try:
            creds = Credentials.from_service_account_file(
                str(creds_path), scopes=SCOPES,
            )
            if not creds.valid:
                creds.refresh(AuthRequest())
            return build("sheets", "v4", credentials=creds)
        except Exception:
            log.exception("sheets.auth.failed")
            return None

    def append_row(self, sheet_name: str, row: list[str]) -> None:
        if self._service is None:
            log.warning("sheets.append_row.skipped_no_service")
            return

        try:
            body: dict[str, Any] = {"values": [row]}
            self._service.spreadsheets().values().append(
                spreadsheetId=self._spreadsheet_id,
                range=sheet_name,
                valueInputOption="RAW",
                body=body,
            ).execute()
            log.info("sheets.row.appended", sheet=sheet_name, row=row)
        except Exception as e:
            log.exception("sheets.append_row.failed", sheet=sheet_name)
            raise ActionError("Sheets append failed") from e

    def read_rows(self, sheet_name: str, range_str: str) -> list[list[str]]:
        if self._service is None:
            log.warning("sheets.read_rows.skipped_no_service")
            return []

        try:
            result: dict[str, Any] = self._service.spreadsheets().values().get(
                spreadsheetId=self._spreadsheet_id,
                range=f"{sheet_name}!{range_str}",
            ).execute()
            return cast("list[list[str]]", result.get("values", []))
        except Exception as e:
            log.exception("sheets.read_rows.failed", sheet=sheet_name)
            raise ActionError("Sheets read failed") from e
