from __future__ import annotations

import logging

from aiogram import Bot, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards import (
    SettingsWizardCD,
    build_settings_cpd_keyboard,
    build_settings_pct_keyboard,
)
from app.db.repo import Repo

logger = logging.getLogger(__name__)
router = Router(name="settings")


@router.message(Command("settings"))
async def cmd_settings(message: Message, session: AsyncSession) -> None:
    repo = Repo(session)
    user = await repo.get_or_create_user(message.from_user.id)
    s = await repo.get_or_create_settings(user.id)

    text = (
        "⚙️ <b>Текущие настройки</b>\n\n"
        f"Изменений в день: <b>{s.changes_per_day}</b>\n"
        f"Макс. повышение: <b>{s.max_up_pct}%</b>\n"
        f"Макс. снижение: <b>{s.max_down_pct}%</b>\n\n"
        "Чтобы изменить — нажмите нужную кнопку ниже.\n\n"
        "<b>Изменений в день:</b>"
    )
    await message.answer(
        text,
        parse_mode="HTML",
        reply_markup=build_settings_cpd_keyboard(),
    )


# ── Wizard callbacks ───────────────────────────────────────────────────


@router.callback_query(SettingsWizardCD.filter())
async def on_settings_wizard(
    callback: CallbackQuery,
    callback_data: SettingsWizardCD,
    session: AsyncSession,
    bot: Bot,
) -> None:
    repo = Repo(session)
    user = await repo.get_or_create_user(callback.from_user.id)
    step = callback_data.step
    value = callback_data.value

    if step == "cpd":
        await repo.update_settings(user.id, changes_per_day=value)
        await callback.message.edit_text(
            f"✅ Изменений в день: <b>{value}</b>\n\n"
            "Максимальное повышение цены за раз (%):",
            parse_mode="HTML",
            reply_markup=build_settings_pct_keyboard("up"),
        )
    elif step == "up":
        await repo.update_settings(user.id, max_up_pct=float(value))
        await callback.message.edit_text(
            f"✅ Макс. повышение: <b>{value}%</b>\n\n"
            "Максимальное снижение цены за раз (%):",
            parse_mode="HTML",
            reply_markup=build_settings_pct_keyboard("dn"),
        )
    elif step == "dn":
        await repo.update_settings(user.id, max_down_pct=float(value))
        await callback.message.edit_text(
            f"✅ Макс. снижение: <b>{value}%</b>\n\n"
            "Настройки сохранены! 🎯",
            parse_mode="HTML",
        )
        await _after_wizard(bot, session, user)

    await callback.answer()


async def _after_wizard(bot: Bot, session: AsyncSession, user) -> None:
    """After settings wizard, start report generation if controller is active."""
    from app.bot.routers.controllers import _start_report_generation

    repo = Repo(session)
    result = await repo.get_active_controller(user.id)
    if not result:
        await bot.send_message(
            user.telegram_id,
            "Теперь выберите автомат — /controller",
        )
        return

    uc, ctrl = result
    auth = await repo.get_auth(user.id)
    if not auth:
        return

    user_settings = await repo.get_or_create_settings(user.id)
    await _start_report_generation(bot, session, user, ctrl, auth, user_settings)
