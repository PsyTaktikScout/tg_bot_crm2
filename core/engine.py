from __future__ import annotations

import inspect
import json
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    from core.loader import ModuleRegistry
    from core.visualizer import Visualizer
    from integrations.google_sheets.client import SheetsClient
    from integrations.stripe.client import StripeClient
    from llm.client import LLMClient

import structlog
from aiogram.fsm.state import State, StatesGroup

from core.types import CompanyInfo, DialogContext, RouterResult
from llm.schemas import LLMMessage

log = structlog.get_logger()

FALLBACK_SYSTEM_PROMPT = (
    "Ты дружелюбный ассистент компании. "
    "Поприветствуй пользователя, представься, "
    "кратко опиши что умеешь (помощь с выбором, консультация, ответы на вопросы). "
    "Спроси, чем можешь помочь."
)


class DialogStates(StatesGroup):
    idle = State()
    running = State()


class ConversationEngine:
    def __init__(
        self,
        registry: ModuleRegistry,
        llm: LLMClient,
        company_info: CompanyInfo,
        stripe_client: StripeClient | None = None,
        sheets_client: SheetsClient | None = None,
    ) -> None:
        self._registry = registry
        self._llm = llm
        self._company_info = company_info
        self._stripe = stripe_client
        self._sheets = sheets_client

    def build_company_block_list(self) -> str:
        blocks = []
        for mod in self._registry.get_modules():
            fields_strs = [f.name for t in mod.tasks for f in t.required_fields]
            tasks_desc = "; ".join(
                f"{t.name} (поля: {fields_strs})" for t in mod.tasks
            )
            blocks.append(
                f"- Блок '{mod.name}' (приоритет {mod.priority}): задачи: {tasks_desc}",
            )
        return "\n".join(blocks)

    async def run_cycle(
        self,
        last_message: str,
        context: DialogContext,
        visualizer: Visualizer,
    ) -> tuple[str, DialogContext]:
        await visualizer.show("🤔 Анализирую сообщение...")

        result, context = await self._step_router(last_message, context)
        if result.active_block:
            await visualizer.show(
                f"📂 Блок: {result.active_block}\n"
                f"🎯 Задачи: {result.tasks}\n"
                f"👤 Клиент: {result.client_info}",
            )

            context = await self._step_sufficiency(result, context)
            collected = f"{len(context.collected_info)}/{self._total_required(result.tasks)}"
            await visualizer.show(
                f"📂 Блок: {result.active_block}\n"
                f"📝 Собрано полей: {collected}",
            )

            if context.action_results:
                executed = "; ".join(context.action_results)
                await visualizer.show(f"✅ Выполнено: {executed}")

        script = await self._step_script(result, context)
        await visualizer.show("✍️ Генерирую ответ...")

        message_text, new_action_results = await self._step_response(result, context, script)
        context.action_results.extend(new_action_results)

        message_text = await self._step_validation_loop(
            message_text, result.language, context,
        )

        context.history.append({"role": "user", "content": last_message})
        context.history.append({"role": "assistant", "content": message_text})

        return message_text, context

    def _total_required(self, task_ids: list[str]) -> int:
        total = 0
        for mod in self._registry.get_modules():
            for t in mod.tasks:
                if t.id in task_ids:
                    total += len(t.required_fields)
        return total

    async def _step_router(
        self,
        last_message: str,
        context: DialogContext,
    ) -> tuple[RouterResult, DialogContext]:
        if not context.module_name:
            candidates = self._registry.get_modules()
            if not candidates:
                return RouterResult(), context

            modules_info = self.build_company_block_list()
            router_prompt = self._get_router_prompt(modules_info)

            user_msgs = [*context.history, {"role": "user", "content": last_message}]
            messages = [
                LLMMessage(role="system", content=router_prompt),
                *[LLMMessage(role=m["role"], content=m["content"]) for m in user_msgs],
            ]

            raw = await self._llm.chat_json(messages)
            log.info("router.raw_response", raw=json.dumps(raw, ensure_ascii=False))
            result = RouterResult(
                language=cast("str", raw.get("language", "")),
                active_block=cast("str", raw.get("active_block", "")),
                tasks=cast("list[str]", raw.get("tasks", [])),
                filled_fields=cast("dict[str, str]", raw.get("filled_fields", {})),
                client_info=cast("str", raw.get("client_info", "")),
            )
            context.collected_info.update(result.filled_fields)
            context.module_name = result.active_block
            context.active_tasks = result.tasks

            log.info("router.result", block=result.active_block, tasks=result.tasks)
            return result, context

        return RouterResult(
            active_block=context.module_name,
            tasks=context.active_tasks,
            filled_fields=context.collected_info,
        ), context

    async def _step_sufficiency(
        self,
        router: RouterResult,
        context: DialogContext,
    ) -> DialogContext:
        module = self._registry.get_module(router.active_block)
        if not module:
            return context

        for task in module.tasks:
            if task.id not in router.tasks:
                continue

            missing = [f for f in task.required_fields if f.name not in context.collected_info]
            if not missing:
                result = await self._execute_action(module, task.id, context.collected_info)
                context.action_results.append(result)

        return context

    async def _execute_action(
        self, module: Any, task_id: str, fields: dict[str, str],
    ) -> str:
        if module.actions_module is None:
            return f"Задача '{task_id}' принята к исполнению"

        action_func = getattr(module.actions_module, task_id, None)
        if action_func is None:
            action_func = getattr(module.actions_module, "default_action", None)

        if action_func:
            try:
                if callable(action_func):
                    extra: dict[str, object] = {}
                    sig = inspect.signature(action_func)
                    if "stripe" in sig.parameters:
                        extra["stripe"] = self._stripe
                    if "sheets" in sig.parameters:
                        extra["sheets"] = self._sheets
                    result = action_func(**fields, **extra)
                    return str(result)
            except Exception:
                log.exception("action.failed", module=module.name, task=task_id)
                return f"Ошибка при выполнении '{task_id}'"

        return f"Задача '{task_id}' выполнена"

    async def _step_script(
        self,
        router: RouterResult,
        context: DialogContext,
    ) -> str:
        module = self._registry.get_module(router.active_block)
        if not module:
            return ""

        prompt = module.get_prompt("script_generator")
        if not prompt:
            return ""

        tasks_info = self._build_tasks_info(router.tasks, context.collected_info)
        messages = [
            LLMMessage(
                role="system",
                content=prompt.format(
                    tasks_with_unfilled_fields=tasks_info,
                    client_info=router.client_info,
                    company_info=json.dumps(self._company_info.model_dump(), ensure_ascii=False),
                ),
            ),
            *[LLMMessage(role=m["role"], content=m["content"]) for m in context.history[-4:]],
        ]

        response = await self._llm.chat(messages)
        return response.content

    async def _step_response(
        self,
        router: RouterResult,
        context: DialogContext,
        script: str,
    ) -> tuple[str, list[str]]:
        module = self._registry.get_module(router.active_block) if router.active_block else None

        prompt = module.get_prompt("response_generator") if module else FALLBACK_SYSTEM_PROMPT

        tasks_info = self._build_tasks_info(router.tasks, context.collected_info)
        history_text = json.dumps(context.history[-6:], ensure_ascii=False)
        action_text = " | ".join(context.action_results) if context.action_results else ""

        system = prompt.format(
            tasks_with_unfilled_fields=tasks_info,
            script=script,
            language=router.language or "русский",
            company_info=json.dumps(self._company_info.model_dump(), ensure_ascii=False),
            history=history_text,
            action_result=action_text,
        )
        messages = [
            LLMMessage(role="system", content=system),
            *[LLMMessage(role=m["role"], content=m["content"]) for m in context.history[-4:]],
        ]

        response = await self._llm.chat(messages)
        return response.content, [f"response_generated for {router.active_block}"]

    async def _step_validation_loop(
        self,
        message: str,
        language: str,
        context: DialogContext,
    ) -> str:
        module = self._registry.get_module(context.module_name) if context.module_name else None
        if not module:
            return message

        validator_prompt = module.get_prompt("validator")
        editor_prompt = module.get_prompt("editor")
        if not validator_prompt or not editor_prompt:
            return message

        for _ in range(module.config.max_validation_attempts):
            result = await self._validate(message, language, validator_prompt)
            if not result:
                return message

            message = await self._edit(message, result, editor_prompt)

        log.warning("validation.max_attempts", module=module.name)
        return message + "\n\n⚠️ Сообщение не прошло полную проверку качества."

    async def _validate(
        self, message: str, language: str, prompt: str,
    ) -> list[dict[str, str]]:
        company_info_json = json.dumps(self._company_info.model_dump(), ensure_ascii=False)
        system = prompt.format(
            message=message, language=language, company_info=company_info_json,
        )
        messages = [LLMMessage(role="system", content=system)]
        response = await self._llm.chat(messages)
        raw = response.content.strip()

        try:
            data = json.loads(raw)
            inconsistencies = data if isinstance(data, list) else data.get("inconsistencies", [])
        except (json.JSONDecodeError, AttributeError):
            return []
        else:
            return inconsistencies or []

    async def _edit(
        self, message: str, inconsistencies: list[dict[str, str]], prompt: str,
    ) -> str:
        system = prompt.format(
            message=message,
            inconsistencies=json.dumps(inconsistencies, ensure_ascii=False),
        )
        messages = [LLMMessage(role="system", content=system)]
        response = await self._llm.chat(messages)
        return response.content or message

    def _get_router_prompt(self, modules_info: str) -> str:
        company_info_json = json.dumps(self._company_info.model_dump(), ensure_ascii=False)
        return (
            "Ты классификатор сообщений для бизнес-мессенджера.\n"
            f"Информация о компании: {company_info_json}\n\n"
            f"Доступные блоки и задачи:\n{modules_info}\n\n"
            "Определи JSON с полями:\n"
            "- language: язык сообщения (русский/english/...)\n"
            "- active_block: название подходящего блока или '' если не подходит ни один\n"
            "- tasks: список ID подходящих задач\n"
            "- filled_fields: словарь полей, которые можно уверенно заполнить из сообщения\n"
            "- client_info: краткая информация о клиенте (имя, что хочет)\n\n"
            "Если сообщение — просто приветствие без конкретного запроса — "
            "верни active_block='greeting'"
        )

    def _build_tasks_info(self, task_ids: list[str], filled: dict[str, str]) -> str:
        parts = []
        for mod in self._registry.get_modules():
            for task in mod.tasks:
                if task.id in task_ids:
                    missing = [f for f in task.required_fields if f.name not in filled]
                    parts.append(
                        f"- {task.name}: нужно {[f'{f.name} ({f.ask})' for f in missing]}",
                    )
        return "\n".join(parts) if parts else "Нет активных задач"
