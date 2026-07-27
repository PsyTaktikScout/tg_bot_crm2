from __future__ import annotations

import pytest

from core.types import DialogContext


@pytest.mark.asyncio
async def test_sales_classification(mock_llm_client, engine, context, mock_visualizer):
    mock_llm_client.chat_json.return_value = {
        "language": "русский",
        "active_block": "sales",
        "tasks": ["send_quote"],
        "filled_fields": {"product_interest": "ваш продукт"},
        "client_info": "клиент спрашивает цену",
    }
    mock_llm_client.chat.return_value.content = (
        "Здравствуйте! Спасибо за интерес к нашему продукту. "
        "Как я могу к вам обращаться?"
    )

    _, new_context = await engine.run_cycle(
        "Сколько стоит ваш продукт?", context, mock_visualizer,
    )
    assert new_context.module_name == "sales"
    assert new_context.active_tasks == ["send_quote"]
    assert "product_interest" in new_context.collected_info


@pytest.mark.asyncio
async def test_sales_full_cycle(
    mock_llm_client, engine, mock_stripe_client, mock_visualizer,
):
    context = DialogContext(user_id=123)

    mock_llm_client.chat_json.return_value = {
        "language": "русский",
        "active_block": "sales",
        "tasks": ["send_quote"],
        "filled_fields": {
            "product_interest": "консультация",
            "client_name": "Иван",
            "email": "ivan@test.com",
        },
        "client_info": "клиент хочет консультацию",
    }
    mock_llm_client.chat.return_value.content = "Введите ваше имя и email для отправки предложения."

    message, _ = await engine.run_cycle(
        "Хочу консультацию, меня зовут Иван, email ivan@test.com",
        context, mock_visualizer,
    )
    assert "имя" in message.lower() or "email" in message.lower()
    mock_stripe_client.create_payment_link.assert_called_once()


@pytest.mark.asyncio
async def test_sales_missing_fields(mock_llm_client, engine, context, mock_visualizer):
    mock_llm_client.chat_json.return_value = {
        "language": "русский",
        "active_block": "sales",
        "tasks": ["send_quote"],
        "filled_fields": {"product_interest": "товар X"},
        "client_info": "клиент спрашивает цену товара X",
    }
    mock_llm_client.chat.return_value.content = (
        "Подскажите, пожалуйста, ваше имя и email, "
        "чтобы я мог отправить коммерческое предложение."
    )

    _, new_context = await engine.run_cycle(
        "Привет, сколько стоит товар X?", context, mock_visualizer,
    )
    assert "client_name" not in new_context.collected_info
    assert "email" not in new_context.collected_info
    assert "product_interest" in new_context.collected_info
