from __future__ import annotations

from aiogram import Dispatcher

from app.bot.routers import callbacks, controllers, daily, report, settings, start


def create_dispatcher() -> Dispatcher:
    dp = Dispatcher()
    dp.include_routers(
        start.router,
        controllers.router,
        settings.router,
        report.router,
        daily.router,
        callbacks.router,
    )
    return dp
