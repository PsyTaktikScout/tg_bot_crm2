from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from integrations.google_sheets.client import SheetsClient

log = structlog.get_logger()


def save_contact(sheets: SheetsClient, name: str, preference: str = "") -> str:
    row = [datetime.now(timezone.utc).isoformat(), name, preference, "telegram_bot"]
    try:
        sheets.append_row("Contacts", row)
    except Exception:
        log.exception("greeting.save_contact.failed", name=name)
        return f"Не удалось сохранить контакт {name}"
    else:
        return f"Контакт {name} сохранён"
