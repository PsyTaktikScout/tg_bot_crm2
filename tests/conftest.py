from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from core.engine import ConversationEngine
from core.loader import load_modules
from core.types import CompanyInfo, DialogContext


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_llm_client():
    client = MagicMock()
    client.chat_json = AsyncMock()
    client.chat = AsyncMock()
    return client


@pytest.fixture
def mock_stripe_client():
    client = MagicMock()
    client.create_payment_link = MagicMock(return_value="https://checkout.stripe.com/test")
    stripe_return = {"id": "pi_test", "client_secret": "secret_test", "url": "https://checkout.stripe.com/test"}
    client.create_payment_intent = MagicMock(return_value=stripe_return)
    return client


@pytest.fixture
def mock_sheets_client():
    client = MagicMock()
    client.append_row = MagicMock()
    client.read_rows = MagicMock(return_value=[])
    return client


@pytest.fixture
def mock_visualizer():
    viz = MagicMock()
    viz.show = AsyncMock()
    return viz


@pytest.fixture
def company_info():
    return CompanyInfo(
        name="TestCompany",
        description="Test description",
        tone="friendly",
    )


@pytest.fixture
def modules():
    root = Path(__file__).resolve().parent.parent
    return load_modules(str(root / "modules"))


@pytest.fixture
def engine(modules, mock_llm_client, company_info, mock_stripe_client, mock_sheets_client):
    return ConversationEngine(
        registry=modules,
        llm=mock_llm_client,
        company_info=company_info,
        stripe_client=mock_stripe_client,
        sheets_client=mock_sheets_client,
    )


@pytest.fixture
def context():
    return DialogContext(user_id=123)
