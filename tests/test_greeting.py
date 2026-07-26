from __future__ import annotations

import pytest

from core.types import DialogContext


@pytest.mark.asyncio
async def test_greeting_simple_hello(mock_llm_client, engine, mock_visualizer):
    context = DialogContext(user_id=123)
    mock_llm_client.chat_json.return_value = {
        "language": "русский",
        "active_block": "greeting",
        "tasks": ["presentation"],
        "filled_fields": {},
        "client_info": "пользователь поздоровался",
    }
    mock_llm_client.chat.return_value.content = (
        "Здравствуйте! Я виртуальный ассистент компании TestCompany. "
        "Чем могу помочь?"
    )

    _, new_context = await engine.run_cycle("Привет!", context, mock_visualizer)
    assert new_context.module_name == "greeting"
    assert new_context.active_tasks == ["presentation"]


@pytest.mark.asyncio
async def test_greeting_with_business_context(mock_llm_client, engine, mock_visualizer):
    context = DialogContext(user_id=123)
    mock_llm_client.chat_json.return_value = {
        "language": "русский",
        "active_block": "",
        "tasks": [],
        "filled_fields": {},
        "client_info": "",
    }
    mock_llm_client.chat.return_value.content = (
        "Здравствуйте! Чем могу помочь?"
    )

    _, new_context = await engine.run_cycle(
        "Привет, сколько стоит?", context, mock_visualizer,
    )
    assert new_context.module_name == ""
