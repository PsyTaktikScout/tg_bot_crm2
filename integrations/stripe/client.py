from __future__ import annotations

from typing import Any

import stripe
import structlog

from core.exceptions import ActionError

log = structlog.get_logger()

STRIPE_TEST_KEY_PREFIX = "sk_test_"


class StripeClient:
    def __init__(self, api_key: str) -> None:
        if not api_key.startswith(STRIPE_TEST_KEY_PREFIX):
            log.warning("stripe.not_test_key", prefix=api_key[:7])
        stripe.api_key = api_key
        self._stripe = stripe

    def create_payment_link(self, amount: int, currency: str, description: str) -> str:
        intent = self.create_payment_intent(amount, currency, {"description": description})
        return str(intent["url"])

    def create_payment_intent(
        self, amount: int, currency: str, metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        try:
            intent = self._stripe.PaymentIntent.create(
                amount=amount,
                currency=currency,
                automatic_payment_methods={"enabled": True},
                metadata=metadata or {},
            )
            return {
                "id": intent.id,
                "client_secret": intent.client_secret,
                "url": getattr(intent, "url", ""),
            }
        except Exception as e:
            log.exception("stripe.payment_intent.failed", amount=amount, currency=currency)
            raise ActionError("Stripe payment failed") from e
