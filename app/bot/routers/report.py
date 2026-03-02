from __future__ import annotations

import logging

import pendulum
from aiogram import Bot, Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.analytics.compute import compute_all_metrics
from app.bot.keyboards import build_report_action_keyboard
from app.config import get_settings
from app.db.models import Controller, User, UserSettings
from app.db.repo import Repo
from app.llm.openai_client import generate_report
from app.llm.prompts import INITIAL_REPORT_SYSTEM, QUICK_RECS_SYSTEM, build_initial_report_input
from app.utils.money import format_rub
from app.utils.pagination import md_to_tg_html, split_text
from app.utils.time import format_date

logger = logging.getLogger(__name__)
router = Router(name="report")


@router.message(Command("report"))
async def cmd_report(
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

    status_msg = await message.answer("📊 Пересобираю отчёт…")

    try:
        from app.smartvend.client import SmartVendClient
        from app.smartvend.sync import sync_sales_chunk

        tz = ctrl.timezone or "Europe/Moscow"
        now = pendulum.now(tz)
        from_ts = int(now.subtract(days=60).timestamp())
        to_ts = int(now.timestamp())

        client = SmartVendClient(get_settings().smartvend_base_url, auth.organization_key)
        try:
            await sync_sales_chunk(client, repo, ctrl.id, from_ts, to_ts)
        finally:
            await client.close()

        await generate_and_send_report(
            bot, session, user, ctrl, user_settings,
            period_days=60, report_type="initial",
        )
        await status_msg.delete()
    except Exception:
        logger.exception("Failed to regenerate report")
        await status_msg.edit_text("❌ Не удалось сформировать отчёт. Попробуйте позже.")


async def generate_and_send_report(
    bot: Bot,
    session: AsyncSession,
    user: User,
    ctrl: Controller,
    user_settings: UserSettings | None,
    period_days: int,
    report_type: str = "initial",
) -> None:
    repo = Repo(session)
    tz = ctrl.timezone or "Europe/Moscow"
    now = pendulum.now(tz)
    from_dt = now.subtract(days=period_days)
    from_ts = int(from_dt.timestamp())
    to_ts = int(now.timestamp())

    sales = await repo.get_sales(ctrl.id, from_ts, to_ts)

    if not sales:
        await bot.send_message(
            user.telegram_id,
            "📭 Нет данных о продажах за выбранный период.",
        )
        return

    metrics = compute_all_metrics(sales, tz, now)
    metrics_dict = metrics.model_dump()

    settings_dict = {
        "changes_per_day": user_settings.changes_per_day if user_settings else 1,
        "max_up_pct": user_settings.max_up_pct if user_settings else 10,
        "max_down_pct": user_settings.max_down_pct if user_settings else 10,
    }

    actual_from = metrics.revenue.data_from or format_date(from_ts, tz)
    actual_to = metrics.revenue.data_to or format_date(to_ts, tz)

    user_input = build_initial_report_input(
        controller_name=ctrl.human_name or "Без имени",
        controller_serial=ctrl.serial_number or "—",
        period_from=actual_from,
        period_to=actual_to,
        metrics=metrics_dict,
        settings=settings_dict,
    )

    try:
        raw_text = await generate_report(INITIAL_REPORT_SYSTEM, user_input)
        text = md_to_tg_html(raw_text)
    except Exception:
        logger.exception("OpenAI report generation failed")
        text = _fallback_report(ctrl, metrics, from_ts, to_ts, tz)

    report = await repo.save_report(
        user_id=user.id,
        controller_id=ctrl.id,
        type=report_type,
        period_from=from_ts,
        period_to=to_ts,
        metrics=metrics_dict,
        openai_text=text,
        sent_at=int(now.timestamp()),
    )
    await session.flush()

    kb = build_report_action_keyboard(report.id)
    chunks = split_text(text, max_len=4000)
    for i, chunk in enumerate(chunks):
        is_last = i == len(chunks) - 1
        await bot.send_message(
            user.telegram_id,
            chunk,
            reply_markup=kb if is_last else None,
            parse_mode="HTML",
        )


async def generate_and_send_recommendations(
    bot: Bot,
    session: AsyncSession,
    user: User,
    ctrl: Controller,
    user_settings: UserSettings | None,
    period_days: int,
) -> None:
    """Compact recommendations-only AI call (cheap). Used when user skips the full report."""
    repo = Repo(session)
    tz = ctrl.timezone or "Europe/Moscow"
    now = pendulum.now(tz)
    from_ts = int(now.subtract(days=period_days).timestamp())
    to_ts = int(now.timestamp())

    sales = await repo.get_sales(ctrl.id, from_ts, to_ts)
    if not sales:
        await bot.send_message(
            user.telegram_id,
            "📭 Нет данных о продажах за последние 2 месяца. Полный отчёт: /report",
        )
        return

    metrics = compute_all_metrics(sales, tz, now)
    metrics_dict = metrics.model_dump()

    settings_dict = {
        "changes_per_day": user_settings.changes_per_day if user_settings else 1,
        "max_up_pct": user_settings.max_up_pct if user_settings else 10,
        "max_down_pct": user_settings.max_down_pct if user_settings else 10,
    }

    actual_from = metrics.revenue.data_from or format_date(from_ts, tz)
    actual_to = metrics.revenue.data_to or format_date(to_ts, tz)

    user_input = build_initial_report_input(
        controller_name=ctrl.human_name or "Без имени",
        controller_serial=ctrl.serial_number or "—",
        period_from=actual_from,
        period_to=actual_to,
        metrics=metrics_dict,
        settings=settings_dict,
    )

    try:
        raw_text = await generate_report(QUICK_RECS_SYSTEM, user_input)
        text = md_to_tg_html(raw_text)
    except Exception:
        logger.exception("OpenAI recommendations generation failed")
        text = "Не удалось сформировать рекомендации. Попробуйте /report позже."

    await bot.send_message(
        user.telegram_id,
        f"🎯 <b>Рекомендации для {ctrl.human_name or ctrl.serial_number}</b>\n\n{text}",
        parse_mode="HTML",
    )


def _fallback_report(ctrl, metrics, from_ts, to_ts, tz):
    """Structured report when OpenAI is unavailable."""
    m = metrics
    r = m.revenue
    wh = m.work_hours

    actual_from = r.data_from or format_date(from_ts, tz)
    actual_to = r.data_to or format_date(to_ts, tz)

    lines = [
        f"📊 <b>{ctrl.human_name} ({ctrl.serial_number})</b>",
        f"Период: {actual_from}–{actual_to}",
        f"Рабочие часы: {wh.start_hour}:00–{wh.end_hour + 1}:00",
        "",
        "<b>1) Что происходит</b>",
        f"Всего: {m.total_sales} оплат, {m.total_quantity} игр, выручка {format_rub(int(r.total_rub * 100))}",
        _fmt_comparison("7 дней", r.last_7d_rub, r.prev_7d_rub, r.change_7d_pct, r.change_7d_note),
        _fmt_comparison("28 дней", r.last_28d_rub, r.prev_28d_rub, r.change_28d_pct, r.change_28d_note),
        "",
        "<b>2) Когда покупают</b> (в рабочие часы)",
    ]

    wd = m.demand.weekday
    we = m.demand.weekend
    if wd.top_2_revenue_hours:
        lines.append(f"Будни пик: {_fmt_hours(wd.top_2_revenue_hours)}, провал: {_fmt_hours(wd.bottom_2_hours)}")
    if we.top_2_revenue_hours:
        lines.append(f"Выходные пик: {_fmt_hours(we.top_2_revenue_hours)}, провал: {_fmt_hours(we.bottom_2_hours)}")

    s = m.sessions
    if s.total_sessions > 0:
        lines.append("")
        lines.append("<b>3) Серии игр</b>")
        lines.append(
            f"{s.pct_2plus:.0f}% играют 2+ раза, "
            f"{s.pct_3plus:.0f}% — 3+. "
            f"Среднее: {s.avg_per_session:.1f} игр за визит."
        )

    p = m.prices
    if p.pack_sizes:
        lines.append("")
        lines.append(f"Цена за игру: {format_rub(int(p.unit_price_rub * 100))}. ", )
        top = p.pack_sizes[0]
        lines.append(f"Якорный пакет: {format_rub(int(top.amount_rub * 100))} = {top.games} игр ({top.share_pct:.0f}% оплат).")

    return "\n".join(lines)


def _fmt_comparison(
    label: str,
    current_rub: float,
    prev_rub: float,
    pct: float | None,
    note: str | None,
) -> str:
    cur = format_rub(int(current_rub * 100))
    prev = format_rub(int(prev_rub * 100))
    if note:
        return f"За {label}: {cur} — {note}"
    if pct is not None:
        sign = "+" if pct > 0 else ""
        return f"За {label}: {cur} vs {prev} ({sign}{pct:.1f}%)"
    return f"За {label}: {cur} — нет данных для сравнения"


def _fmt_hours(hours: list[int]) -> str:
    return ", ".join(f"{h}:00–{h + 1}:00" for h in hours)
