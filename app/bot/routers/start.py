from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards import build_controller_keyboard
from app.bot.states import OnboardingState
from app.config import get_settings
from app.db.repo import Repo
from app.smartvend.client import SmartVendClient, SmartVendSubscriptionError

logger = logging.getLogger(__name__)
router = Router(name="start")

WELCOME_TEXT = (
    "👋 <b>Добро пожаловать в SmartVend Analytics Trial!</b>\n\n"
    "Я помогу проанализировать продажи вашего вендингового автомата "
    "и дам рекомендации по улучшению.\n\n"
    "🔑 <b>Для начала мне нужен ваш SmartVend public key.</b>\n\n"
    "Где его найти:\n"
    "SmartVend → Настройки → Интеграции → API → столбец <b>public key</b> → Копирование.\n"
    "Если ключа нет — <b>Сгенерировать ключ</b> → скопировать public key.\n\n"
    "Отправьте ключ сообщением 👇"
)

HELP_TEXT = (
    "📖 <b>Справка SmartVend Analytics Trial</b>\n\n"
    "/start — подключение + выбор автомата\n"
    "/controller — сменить автомат\n"
    "/settings — настройки рекомендаций\n"
    "/report — пересобрать стартовый отчёт (2 года)\n"
    "/daily — daily-отчёт за вчера\n"
    "/delete — удалить все мои данные\n"
    "/help — эта справка\n\n"
    "Trial — бесплатно, без обязательств. Только польза 🎯"
)


@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext, session: AsyncSession) -> None:
    repo = Repo(session)
    user = await repo.get_or_create_user(message.from_user.id)
    auth = await repo.get_auth(user.id)

    if auth and auth.organization_key:
        await message.answer(
            "🔑 У вас уже сохранён ключ. Отправьте новый, чтобы обновить, "
            "или используйте /controller для выбора автомата."
        )

    await state.set_state(OnboardingState.waiting_for_key)
    await message.answer(WELCOME_TEXT, parse_mode="HTML")


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(HELP_TEXT, parse_mode="HTML")


@router.message(Command("delete"))
async def cmd_delete(message: Message) -> None:
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🗑 Да, удалить всё", callback_data="del:yes"),
                InlineKeyboardButton(text="Отмена", callback_data="del:no"),
            ]
        ]
    )
    await message.answer(
        "⚠️ <b>Удалить все ваши данные?</b>\n\n"
        "Будут удалены: ключ SmartVend, настройки, привязки контроллеров, "
        "история отчётов и фидбек.\n\n"
        "Это действие необратимо.",
        parse_mode="HTML",
        reply_markup=kb,
    )


@router.callback_query(F.data == "del:yes")
async def on_delete_confirm(
    callback: CallbackQuery, session: AsyncSession, state: FSMContext
) -> None:
    repo = Repo(session)
    user = await repo.get_or_create_user(callback.from_user.id)
    await repo.delete_user_data(user.id)
    await state.clear()
    await callback.message.edit_text("✅ Все ваши данные удалены. Для повторного подключения — /start")
    await callback.answer()


@router.callback_query(F.data == "del:no")
async def on_delete_cancel(callback: CallbackQuery) -> None:
    await callback.message.edit_text("Отменено. Данные на месте 👌")
    await callback.answer()


@router.message(OnboardingState.waiting_for_key, F.text)
async def handle_public_key(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    key = message.text.strip()

    if len(key) < 20:
        await message.answer(
            "⚠️ Ключ слишком короткий (минимум 20 символов). Проверьте и отправьте ещё раз."
        )
        return

    await message.answer("🔄 Проверяю ключ…")

    client = SmartVendClient(get_settings().smartvend_base_url, key)
    try:
        controllers = await client.get_controllers()
    except SmartVendSubscriptionError:
        await message.answer(
            "⚠️ Ключ действителен, но ваш тариф SmartVend не поддерживает доступ к API.\n\n"
            "Бот работает только на тарифе <b>Премиум (Pro / Extended)</b>.\n"
            "Смените тариф в личном кабинете SmartVend и попробуйте снова.",
            parse_mode="HTML",
        )
        return
    except Exception:
        logger.exception("SmartVend API error during key validation")
        await message.answer(
            "❌ Не удалось подключиться к SmartVend. Проверьте ключ и попробуйте снова."
        )
        return
    finally:
        await client.close()

    if not controllers:
        await message.answer(
            "⚠️ Ключ принят, но контроллеры не найдены. "
            "Убедитесь, что в SmartVend есть хотя бы один контроллер."
        )
        return

    repo = Repo(session)
    user = await repo.get_or_create_user(message.from_user.id)
    await repo.save_auth(user.id, key)
    # TODO: encrypt org key at rest
    await repo.upsert_controllers(controllers)

    await state.update_data(controllers=controllers)
    await state.set_state(None)

    await message.answer(
        f"✅ Ключ принят! Найдено контроллеров: {len(controllers)}\n\n"
        "Выберите автомат:",
        reply_markup=build_controller_keyboard(controllers, page=1),
    )
