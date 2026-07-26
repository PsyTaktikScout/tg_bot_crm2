from aiogram import Bot
from aiogram.types import Message


class Visualizer:
    def __init__(self, message: Message, bot: Bot) -> None:
        self._chat_id = message.chat.id
        self._message_id: int | None = None
        self._bot = bot

    async def show(self, text: str) -> None:
        if self._message_id is None:
            sent = await self._bot.send_message(self._chat_id, text)
            self._message_id = sent.message_id
        else:
            await self._bot.edit_message_text(
                chat_id=self._chat_id,
                message_id=self._message_id,
                text=text,
            )
