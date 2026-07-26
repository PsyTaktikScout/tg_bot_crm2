from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from integrations.google_sheets.client import SheetsClient
    from integrations.stripe.client import StripeClient

log = structlog.get_logger()


def send_stripe_payment_link(
    stripe: StripeClient, client_name: str, email: str, product_interest: str,
) -> str:
    try:
        link = stripe.create_payment_link(
            amount=1000, currency="usd", description=product_interest,
        )
        log.info("sales.payment_link.created", client=client_name, link=link)
    except Exception:
        log.exception("sales.payment_link.failed", client=client_name)
        return "Не удалось создать ссылку на оплату. Пожалуйста, попробуйте позже."
    else:
        return (
            f"{client_name}, ссылка на оплату готова!\n"
            f"Товар: {product_interest}\n"
            f"Ссылка: {link}\n\n"
            f"После оплаты мы свяжемся с вами на {email}."
        )


def save_lead_to_sheets(
    sheets: SheetsClient, client_name: str, email: str,
    product_interest: str, payment_link: str = "",
) -> str:
    row = [
        datetime.now(timezone.utc).isoformat(),
        client_name,
        email,
        product_interest,
        payment_link,
        "telegram_bot",
    ]
    try:
        sheets.append_row("Leads", row)
    except Exception:
        log.exception("sales.save_lead.failed", client=client_name)
        return "Не удалось сохранить лид"
    else:
        return "Лид сохранён в Google Sheets"


def schedule_consultation(
    sheets: SheetsClient, client_name: str, phone: str, preferred_time: str,
) -> str:
    row = [
        datetime.now(timezone.utc).isoformat(),
        client_name,
        phone,
        preferred_time,
        "telegram_bot",
    ]
    try:
        sheets.append_row("Consultations", row)
    except Exception:
        log.exception("sales.schedule_consultation.failed", client=client_name)
        return "Не удалось запланировать консультацию. Попробуйте позже."
    else:
        return (
            f"{client_name}, консультация запланирована на {preferred_time}.\n"
            f"Мы свяжемся с вами по телефону {phone}."
        )
