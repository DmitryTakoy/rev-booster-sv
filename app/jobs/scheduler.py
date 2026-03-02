from __future__ import annotations

import asyncio
import logging

import pendulum
from aiogram import Bot
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.bot.routers.daily import send_daily_for_user
from app.db.repo import Repo

logger = logging.getLogger(__name__)

TICK_SECONDS = 60
DEFAULT_SEND_HOUR = 10
DEFAULT_SEND_MINUTE = 5


async def daily_scheduler(
    bot: Bot,
    session_factory: async_sessionmaker,
) -> None:
    """Runs forever; every TICK_SECONDS checks who needs a daily report."""
    logger.info("Daily scheduler started")
    while True:
        try:
            await _tick(bot, session_factory)
        except asyncio.CancelledError:
            logger.info("Scheduler cancelled")
            return
        except Exception:
            logger.exception("Scheduler tick error")
        await asyncio.sleep(TICK_SECONDS)


async def _tick(bot: Bot, session_factory: async_sessionmaker) -> None:
    async with session_factory() as session:
        repo = Repo(session)
        rows = await repo.get_users_for_daily()

        for user, uc, ctrl, auth, user_settings in rows:
            tz = ctrl.timezone or "Europe/Moscow"
            now = pendulum.now(tz)

            send_hour, send_minute = _get_send_time(user_settings)
            if now.hour != send_hour or now.minute < send_minute:
                continue

            latest = await repo.get_latest_report(user.id, ctrl.id, "daily")
            today_start = now.start_of("day")
            if (
                latest
                and latest.sent_at
                and latest.sent_at >= int(today_start.timestamp())
            ):
                continue

            logger.info(
                "Sending daily to user telegram_id=%d, controller=%s",
                user.telegram_id,
                ctrl.id,
            )
            try:
                await send_daily_for_user(
                    bot, session, user, ctrl, auth, user_settings
                )
                await session.commit()
            except Exception:
                logger.exception(
                    "Failed daily for telegram_id=%d", user.telegram_id
                )
                await session.rollback()


def _get_send_time(settings) -> tuple[int, int]:
    if settings and settings.preferred_times:
        try:
            first = settings.preferred_times[0]
            parts = str(first).split(":")
            return int(parts[0]), int(parts[1])
        except (IndexError, ValueError):
            pass
    return DEFAULT_SEND_HOUR, DEFAULT_SEND_MINUTE
