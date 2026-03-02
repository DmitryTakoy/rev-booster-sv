from __future__ import annotations

import logging

import pendulum
from aiogram import Bot, Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.analytics.compute import compute_daily_metrics
from app.bot.keyboards import build_daily_feedback_keyboard
from app.config import get_settings
from app.db.models import Controller, SmartvendAuth, User, UserSettings
from app.db.repo import Repo
from app.llm.openai_client import generate_report
from app.llm.prompts import DAILY_REPORT_SYSTEM, build_daily_report_input
from app.smartvend.client import SmartVendClient
from app.smartvend.sync import sync_comparison_window
from app.utils.pagination import md_to_tg_html, split_text

logger = logging.getLogger(__name__)
router = Router(name="daily")


@router.message(Command("daily"))
async def cmd_daily(
    message: Message, session: AsyncSession, bot: Bot
) -> None:
    repo = Repo(session)
    user = await repo.get_or_create_user(message.from_user.id)
    result = await repo.get_active_controller(user.id)

    if not result:
        await message.answer("⚠️ Сначала выберите автомат — /controller")
        return

    uc, ctrl = result
    auth = await repo.get_auth(user.id)
    if not auth:
        await message.answer("🔑 Отправьте SmartVend public key через /start")
        return

    user_settings = await repo.get_or_create_settings(user.id)

    status_msg = await message.answer("⏳ Готовлю daily-отчёт…")
    try:
        await send_daily_for_user(bot, session, user, ctrl, auth, user_settings)
        await status_msg.delete()
    except Exception:
        logger.exception("Failed to generate daily report")
        await status_msg.edit_text("❌ Не удалось сформировать daily. Попробуйте позже.")


async def send_daily_for_user(
    bot: Bot,
    session: AsyncSession,
    user: User,
    ctrl: Controller,
    auth: SmartvendAuth,
    user_settings: UserSettings | None,
) -> None:
    repo = Repo(session)
    tz = ctrl.timezone or "Europe/Moscow"
    now = pendulum.now(tz)

    client = SmartVendClient(get_settings().smartvend_base_url, auth.organization_key)
    try:
        await sync_comparison_window(client, repo, ctrl.id, tz, days_back=8)
    finally:
        await client.close()

    yesterday_start = now.subtract(days=1).start_of("day")
    yesterday_end = yesterday_start.end_of("day")
    yesterday_sales = await repo.get_sales(
        ctrl.id, int(yesterday_start.timestamp()), int(yesterday_end.timestamp())
    )

    base_start = now.subtract(days=8).start_of("day")
    base_end = now.subtract(days=2).end_of("day")
    baseline_sales = await repo.get_sales(
        ctrl.id, int(base_start.timestamp()), int(base_end.timestamp())
    )

    prev_report = await repo.get_latest_report(user.id, ctrl.id, "daily")
    prev_recommendation = prev_report.recommendation if prev_report else None

    daily_metrics = compute_daily_metrics(
        yesterday_sales, baseline_sales, tz, prev_recommendation
    )
    daily_dict = daily_metrics.model_dump()

    settings_dict = {
        "changes_per_day": user_settings.changes_per_day if user_settings else 1,
        "max_up_pct": user_settings.max_up_pct if user_settings else 10,
        "max_down_pct": user_settings.max_down_pct if user_settings else 10,
    }

    user_input = build_daily_report_input(
        controller_name=ctrl.human_name or "Без имени",
        daily_metrics=daily_dict,
        settings=settings_dict,
    )

    try:
        raw_text = await generate_report(DAILY_REPORT_SYSTEM, user_input)
        text = md_to_tg_html(raw_text)
    except Exception:
        logger.exception("OpenAI daily generation failed")
        text = _fallback_daily(daily_metrics)

    report = await repo.save_report(
        user_id=user.id,
        controller_id=ctrl.id,
        type="daily",
        period_from=int(yesterday_start.timestamp()),
        period_to=int(yesterday_end.timestamp()),
        metrics=daily_dict,
        openai_text=text,
        sent_at=int(now.timestamp()),
        recommendation=_extract_recommendation(daily_metrics),
    )
    await session.flush()

    kb = build_daily_feedback_keyboard(report.id)
    chunks = split_text(text, max_len=4000)
    for i, chunk in enumerate(chunks):
        is_last = i == len(chunks) - 1
        await bot.send_message(
            user.telegram_id,
            chunk,
            reply_markup=kb if is_last else None,
            parse_mode="HTML",
        )


def _fallback_daily(dm) -> str:
    peak = ", ".join(f"{h}:00–{h + 1}:00" for h in dm.peak_3h_window)
    return (
        f"📅 Daily-отчёт за {dm.date}\n\n"
        f"Выручка: {dm.total_revenue_rub:.2f} ₽ | Продаж: {dm.total_quantity}\n"
        f"⏰ Пик: {peak} → {dm.peak_3h_revenue_rub:.2f} ₽\n"
        f"📉 Слабый час: {dm.weakest_hour}:00 → {dm.weakest_hour_revenue_rub:.2f} ₽\n"
        f"📋 Факт: {dm.fact_check}\n"
    )


def _extract_recommendation(dm) -> dict:
    return {
        "hours": dm.peak_3h_window,
        "weakest_hour": dm.weakest_hour,
    }
