from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_sales_price_inquiry(mock_llm_client, engine, context):
    mock_llm_client.chat_json.return_value = {
        "language": "русский",
        "active_block": "sales",
        "tasks": ["send_quote"],
        "filled_fields": {"product_interest": "ваш продукт"},
        "client_info": "клиент спрашивает цену",
    }
    result, _ = await engine._step_router("Сколько стоит ваш продукт?", context)
    assert result.active_block == "sales"
    assert "send_quote" in result.tasks


@pytest.mark.asyncio
async def test_sales_availability(mock_llm_client, engine, context):
    mock_llm_client.chat_json.return_value = {
        "language": "русский",
        "active_block": "sales",
        "tasks": ["send_quote"],
        "filled_fields": {},
        "client_info": "клиент спрашивает наличие",
    }
    result, _ = await engine._step_router("Есть ли у вас товар X в наличии?", context)
    assert result.active_block == "sales"


@pytest.mark.asyncio
async def test_sales_demo_request(mock_llm_client, engine, context):
    mock_llm_client.chat_json.return_value = {
        "language": "русский",
        "active_block": "sales",
        "tasks": ["schedule_consultation"],
        "filled_fields": {},
        "client_info": "клиент хочет демо",
    }
    result, _ = await engine._step_router("Хочу записаться на демо", context)
    assert result.active_block == "sales"
    assert "schedule_consultation" in result.tasks


@pytest.mark.asyncio
async def test_sales_delivery(mock_llm_client, engine, context):
    mock_llm_client.chat_json.return_value = {
        "language": "русский",
        "active_block": "sales",
        "tasks": ["send_quote"],
        "filled_fields": {},
        "client_info": "клиент спрашивает доставку",
    }
    result, _ = await engine._step_router("Как быстро доставка?", context)
    assert result.active_block == "sales"


@pytest.mark.asyncio
async def test_sales_custom_quote(mock_llm_client, engine, context):
    mock_llm_client.chat_json.return_value = {
        "language": "русский",
        "active_block": "sales",
        "tasks": ["send_quote"],
        "filled_fields": {"client_name": "Иван"},
        "client_info": "клиент хочет индивидуальный расчёт",
    }
    result, _ = await engine._step_router("Мне нужен индивидуальный расчёт", context)
    assert result.active_block == "sales"


@pytest.mark.asyncio
async def test_greeting_simple_hello(mock_llm_client, engine, context):
    mock_llm_client.chat_json.return_value = {
        "language": "русский",
        "active_block": "greeting",
        "tasks": ["presentation"],
        "filled_fields": {},
        "client_info": "пользователь поздоровался",
    }
    result, _ = await engine._step_router("Привет!", context)
    assert result.active_block == "greeting"


@pytest.mark.asyncio
async def test_greeting_hello_with_name(mock_llm_client, engine, context):
    mock_llm_client.chat_json.return_value = {
        "language": "русский",
        "active_block": "greeting",
        "tasks": ["presentation"],
        "filled_fields": {"client_name": "Анна"},
        "client_info": "Анна представилась",
    }
    result, _ = await engine._step_router("Здравствуйте, меня зовут Анна", context)
    assert result.active_block == "greeting"
    assert result.filled_fields.get("client_name") == "Анна"


@pytest.mark.asyncio
async def test_greeting_evening_hello(mock_llm_client, engine, context):
    mock_llm_client.chat_json.return_value = {
        "language": "русский",
        "active_block": "greeting",
        "tasks": ["presentation"],
        "filled_fields": {},
        "client_info": "пользователь поздоровался",
    }
    result, _ = await engine._step_router("Добрый вечер!", context)
    assert result.active_block == "greeting"


@pytest.mark.asyncio
async def test_greeting_english_hello(mock_llm_client, engine, context):
    mock_llm_client.chat_json.return_value = {
        "language": "english",
        "active_block": "greeting",
        "tasks": ["presentation"],
        "filled_fields": {},
        "client_info": "user said hello",
    }
    result, _ = await engine._step_router("Hello!", context)
    assert result.active_block == "greeting"
    assert result.language == "english"


@pytest.mark.asyncio
async def test_greeting_hi(mock_llm_client, engine, context):
    mock_llm_client.chat_json.return_value = {
        "language": "русский",
        "active_block": "greeting",
        "tasks": ["presentation"],
        "filled_fields": {},
        "client_info": "пользователь поздоровался",
    }
    result, _ = await engine._step_router("Хай", context)
    assert result.active_block == "greeting"
    assert result.tasks == ["presentation"]
