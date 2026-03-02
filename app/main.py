from __future__ import annotations

import asyncio
import logging

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from app.bot.dispatcher import create_dispatcher
from app.bot.middlewares import DbSessionMiddleware
from app.config import get_settings
from app.db.base import async_session_factory, engine
from app.jobs.scheduler import daily_scheduler
from app.logging_config import setup_logging


async def main() -> None:
    settings = get_settings()
    setup_logging(settings.log_level)
    logger = logging.getLogger(__name__)

    if not settings.bot_token:
        raise SystemExit("BOT_TOKEN is required")
    if not settings.openai_api_key:
        raise SystemExit("OPENAI_API_KEY is required")

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = create_dispatcher()
    dp.update.middleware(DbSessionMiddleware(async_session_factory))

    scheduler_task = asyncio.create_task(daily_scheduler(bot, async_session_factory))

    try:
        logger.info("Bot starting…")
        await dp.start_polling(bot)
    finally:
        scheduler_task.cancel()
        try:
            await scheduler_task
        except asyncio.CancelledError:
            pass
        await bot.session.close()
        await engine.dispose()
        logger.info("Bot stopped")


if __name__ == "__main__":
    asyncio.run(main())
