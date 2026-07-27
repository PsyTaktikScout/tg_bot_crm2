from __future__ import annotations

from typing import Any

import stripe
import structlog

from core.exceptions import StripeError

log = structlog.get_logger()

STRIPE_TEST_KEY_PREFIX = "sk_test_"


class StripeClient:
    def __init__(self, api_key: str) -> None:
        if not api_key.startswith(STRIPE_TEST_KEY_PREFIX):
            log.warning("stripe.not_test_key", prefix=api_key[:7])
        stripe.api_key = api_key
        self._stripe = stripe

    def create_payment_link(self, amount: int, currency: str, description: str) -> str:
        try:
            session = self._stripe.checkout.Session.create(
                line_items=[{
                    "price_data": {
                        "currency": currency,
                        "product_data": {"name": description},
                        "unit_amount": amount,
                    },
                    "quantity": 1,
                }],
                mode="payment",
                success_url="https://example.com/success",
                cancel_url="https://example.com/cancel",
            )
            return str(session.url)
        except Exception as e:
            log.exception("stripe.payment_link.failed", amount=amount, currency=currency)
            raise StripeError("Stripe payment link creation failed") from e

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
            raise StripeError("Stripe payment failed") from e
