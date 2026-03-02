from __future__ import annotations

import logging

import pendulum
from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards import (
    CtrlPageCD,
    CtrlResetCD,
    CtrlSearchCD,
    CtrlSelectCD,
    SendReportCD,
    build_controller_keyboard,
    build_send_report_keyboard,
    build_settings_cpd_keyboard,
)
from app.bot.states import ControllerState
from app.config import get_settings
from app.db.repo import Repo
from app.smartvend.client import SmartVendClient
from app.smartvend.sync import sync_sales_chunk

logger = logging.getLogger(__name__)
router = Router(name="controllers")


@router.message(Command("controller"))
async def cmd_controller(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    repo = Repo(session)
    user = await repo.get_or_create_user(message.from_user.id)
    auth = await repo.get_auth(user.id)

    if not auth:
        await message.answer("🔑 Сначала отправьте SmartVend public key через /start")
        return

    client = SmartVendClient(get_settings().smartvend_base_url, auth.organization_key)
    try:
        controllers = await client.get_controllers()
    except Exception:
        logger.exception("Failed to fetch controllers")
        await message.answer("❌ Ошибка при загрузке контроллеров. Попробуйте позже.")
        return
    finally:
        await client.close()

    if not controllers:
        await message.answer("⚠️ Контроллеры не найдены.")
        return

    await repo.upsert_controllers(controllers)
    await state.update_data(controllers=controllers, search_query=None)
    await message.answer(
        "Выберите автомат:",
        reply_markup=build_controller_keyboard(controllers, page=1),
    )


# ── Pagination ──────────────────────────────────────────────────────────


@router.callback_query(CtrlPageCD.filter())
async def on_ctrl_page(
    callback: CallbackQuery, callback_data: CtrlPageCD, state: FSMContext
) -> None:
    data = await state.get_data()
    controllers = data.get("controllers", [])
    query = data.get("search_query")

    if query:
        controllers = _filter_controllers(controllers, query)

    await callback.message.edit_reply_markup(
        reply_markup=build_controller_keyboard(controllers, page=callback_data.page)
    )
    await callback.answer()


# ── Search ──────────────────────────────────────────────────────────────


@router.callback_query(CtrlSearchCD.filter())
async def on_ctrl_search(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ControllerState.searching)
    await callback.message.answer("🔎 Введите название или серийный номер для поиска:")
    await callback.answer()


@router.message(ControllerState.searching, F.text)
async def handle_search_query(
    message: Message, state: FSMContext
) -> None:
    query = message.text.strip().lower()
    data = await state.get_data()
    controllers = data.get("controllers", [])

    filtered = _filter_controllers(controllers, query)
    await state.update_data(search_query=query)
    await state.set_state(None)

    if not filtered:
        await message.answer(
            f"Ничего не найдено по запросу «{message.text.strip()}». "
            "Попробуйте другой запрос или нажмите ✖️ Сброс."
        )
        return

    await message.answer(
        f"Найдено: {len(filtered)}",
        reply_markup=build_controller_keyboard(filtered, page=1),
    )


@router.callback_query(CtrlResetCD.filter())
async def on_ctrl_reset(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    controllers = data.get("controllers", [])
    await state.update_data(search_query=None)
    await callback.message.edit_reply_markup(
        reply_markup=build_controller_keyboard(controllers, page=1)
    )
    await callback.answer("Фильтр сброшен")


# ── Selection ───────────────────────────────────────────────────────────


@router.callback_query(CtrlSelectCD.filter())
async def on_ctrl_select(
    callback: CallbackQuery,
    callback_data: CtrlSelectCD,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
) -> None:
    controller_id = callback_data.id
    repo = Repo(session)
    user = await repo.get_or_create_user(callback.from_user.id)
    await repo.set_active_controller(user.id, controller_id)
    auth = await repo.get_auth(user.id)
    ctrl = await repo.get_controller(controller_id)

    if not ctrl or not auth:
        await callback.answer("Ошибка: контроллер или ключ не найден", show_alert=True)
        return

    await callback.answer()
    await callback.message.edit_text(
        f"✅ Выбран: <b>{ctrl.human_name}</b> ({ctrl.serial_number})",
        parse_mode="HTML",
    )

    user_settings = await repo.get_or_create_settings(user.id)
    has_custom = user_settings.changes_per_day != 1 or user_settings.max_up_pct != 10.0

    if not has_custom:
        await callback.message.answer(
            "⚙️ <b>Быстрая настройка</b>\n\n"
            "Сколько изменений в день вы готовы вносить?",
            parse_mode="HTML",
            reply_markup=build_settings_cpd_keyboard(),
        )
        return

    await _start_report_generation(bot, session, user, ctrl, auth, user_settings)


QUICK_REPORT_DAYS = 60


async def _start_report_generation(bot, session, user, ctrl, auth, user_settings):
    """Sync recent sales and ask the user whether to send the full report."""
    tz = ctrl.timezone or "Europe/Moscow"
    repo = Repo(session)

    status_msg = await bot.send_message(
        user.telegram_id, "⏳ Загружаю данные о продажах…"
    )

    client = SmartVendClient(get_settings().smartvend_base_url, auth.organization_key)
    try:
        now = pendulum.now(tz)
        from_ts = int(now.subtract(days=QUICK_REPORT_DAYS).timestamp())
        to_ts = int(now.timestamp())
        await sync_sales_chunk(client, repo, ctrl.id, from_ts, to_ts)
    except Exception:
        logger.exception("Failed to sync initial sales")
        await status_msg.edit_text("❌ Не удалось загрузить продажи. Попробуйте /report позже.")
        return
    finally:
        await client.close()

    await status_msg.edit_text(
        "✅ Данные за последние 2 месяца загружены.\n\n"
        "📊 Прислать полный отчёт с анализом?",
        reply_markup=build_send_report_keyboard(ctrl.id),
    )


@router.callback_query(SendReportCD.filter())
async def on_send_report_choice(
    callback: CallbackQuery,
    callback_data: SendReportCD,
    session: AsyncSession,
    bot: Bot,
) -> None:
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer()

    repo = Repo(session)
    user = await repo.get_or_create_user(callback.from_user.id)
    ctrl = await repo.get_controller(callback_data.controller_id)
    if not ctrl:
        await callback.message.answer("❌ Автомат не найден. Попробуйте /controller")
        return

    user_settings = await repo.get_or_create_settings(user.id)

    if callback_data.action == "yes":
        status_msg = await callback.message.answer("📊 Формирую отчёт…")
        try:
            from app.bot.routers.report import generate_and_send_report
            await generate_and_send_report(
                bot, session, user, ctrl, user_settings,
                period_days=QUICK_REPORT_DAYS, report_type="initial",
            )
            await status_msg.delete()
        except Exception:
            logger.exception("Failed to generate report after user choice")
            await status_msg.edit_text("❌ Ошибка при формировании отчёта. Попробуйте /report")
    else:
        status_msg = await callback.message.answer("⏳ Анализирую данные и формирую рекомендации…")
        try:
            from app.bot.routers.report import generate_and_send_recommendations
            await generate_and_send_recommendations(
                bot, session, user, ctrl, user_settings,
                period_days=QUICK_REPORT_DAYS,
            )
            await status_msg.delete()
        except Exception:
            logger.exception("Failed to generate recommendations after user choice")
            await status_msg.edit_text("❌ Ошибка. Попробуйте /report позже.")


def _filter_controllers(controllers: list[dict], query: str) -> list[dict]:
    q = query.lower()
    return [
        c
        for c in controllers
        if q in c.get("humanName", "").lower()
        or q in c.get("serialNumber", "").lower()
    ]
