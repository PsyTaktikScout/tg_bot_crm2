from __future__ import annotations

import structlog
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message

from core.config import Settings
from core.engine import ConversationEngine, DialogStates
from core.loader import load_modules
from core.types import CompanyInfo, DialogContext
from core.visualizer import Visualizer
from integrations.google_sheets.client import SheetsClient
from integrations.stripe.client import StripeClient
from llm.client import LLMClient

log = structlog.get_logger()


def setup_logging() -> None:
    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.CallsiteParameterAdder(
                parameters=[
                    structlog.processors.CallsiteParameter.FILENAME,
                    structlog.processors.CallsiteParameter.LINENO,
                    structlog.processors.CallsiteParameter.FUNC_NAME,
                ],
            ),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(ensure_ascii=False),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def build_company_info(settings: Settings) -> CompanyInfo:
    return CompanyInfo(
        name=settings.company_name,
        description=settings.company_description,
        tone=settings.company_tone,
    )


async def cmd_start(message: Message, state: FSMContext) -> None:
    if message.from_user is None:
        return
    await state.set_state(DialogStates.idle)
    await state.update_data(context=DialogContext(user_id=message.from_user.id))
    await message.answer(
        "Здравствуйте! Я виртуальный ассистент. Напишите мне, и я помогу.",
    )


async def handle_message(
    message: Message,
    state: FSMContext,
    bot: Bot,
    engine: ConversationEngine,
) -> None:
    if message.from_user is None:
        return
    data = await state.get_data()
    context: DialogContext = data.get(
        "context", DialogContext(user_id=message.from_user.id),
    )

    visualizer = Visualizer(message, bot)
    response_text, context = await engine.run_cycle(
        message.text or "", context, visualizer,
    )

    await state.update_data(context=context)

    if response_text:
        await message.answer(response_text)


def main() -> None:
    setup_logging()
    settings = Settings()
    log.info("bot.starting", company=settings.company_name)

    bot = Bot(token=settings.bot_token)
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    llm = LLMClient(
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
        model=settings.openai_model,
    )
    stripe_client = StripeClient(api_key=settings.stripe_api_key)
    sheets_client = SheetsClient(
        credentials_file=settings.google_credentials_file,
        spreadsheet_id=settings.google_sheets_id,
    )

    company_info = build_company_info(settings)

    modules = load_modules("modules")
    engine = ConversationEngine(
        registry=modules, llm=llm, company_info=company_info,
        stripe_client=stripe_client, sheets_client=sheets_client,
    )

    dp["engine"] = engine

    dp.startup.register(lambda: log.info("bot.started"))
    dp.shutdown.register(lambda: log.info("bot.stopped"))

    dp.message.register(cmd_start, Command("start"))
    dp.message.register(
        handle_message,
        F.text,
        StateFilter(DialogStates.idle, DialogStates.running),
    )

    log.info("bot.polling")
    dp.run_polling(bot)


if __name__ == "__main__":
    main()
