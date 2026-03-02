from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards import (
    DailyFeedbackCD,
    DailyReasonCD,
    ReportActionCD,
    TrialFeedbackCD,
    build_why_reasons_keyboard,
)
from app.bot.states import FeedbackState
from app.db.repo import Repo

logger = logging.getLogger(__name__)
router = Router(name="callbacks")

_REASON_LABELS = {
    1: "не успел",
    2: "не знаю где менять",
    3: "страшно",
    4: "другое",
}


# ── Report action buttons ──────────────────────────────────────────────


@router.callback_query(ReportActionCD.filter())
async def on_report_action(
    callback: CallbackQuery, callback_data: ReportActionCD
) -> None:
    action = callback_data.action
    if action == "plan":
        await callback.message.answer(
            "📋 Используйте рекомендации из отчёта выше. "
            "Бот автоматически отследит эффект в ближайшем daily-отчёте."
        )
    elif action == "set":
        await callback.message.answer("Откройте настройки: /settings")
    elif action == "ctrl":
        await callback.message.answer("Выберите автомат: /controller")
    await callback.answer()


# ── Trial feedback ─────────────────────────────────────────────────────


@router.callback_query(TrialFeedbackCD.filter())
async def on_trial_feedback(
    callback: CallbackQuery,
    callback_data: TrialFeedbackCD,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    repo = Repo(session)
    label_map = {"g": "positive", "m": "neutral", "b": "negative"}
    emoji_map = {"g": "👍", "m": "🤷", "b": "👎"}

    feedback = label_map.get(callback_data.action, "unknown")
    await repo.update_report_feedback(callback_data.report_id, feedback)

    await callback.answer(f"Спасибо за отзыв {emoji_map.get(callback_data.action, '')}!")

    await state.update_data(feedback_report_id=callback_data.report_id)
    await state.set_state(FeedbackState.waiting_useful_phrase)
    await callback.message.answer(
        "💬 Одной фразой: что было полезно (или чего не хватило)?",
    )


@router.message(FeedbackState.waiting_useful_phrase, F.text)
async def handle_useful_phrase(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    data = await state.get_data()
    report_id = data.get("feedback_report_id")
    if report_id:
        repo = Repo(session)
        report = await repo.get_report(report_id)
        if report:
            await repo.update_report_feedback(
                report_id, report.feedback or "unknown", message.text.strip()
            )
    await state.set_state(None)
    await message.answer("✅ Спасибо! Ваш отзыв учтён.")


# ── Daily feedback ─────────────────────────────────────────────────────


@router.callback_query(DailyFeedbackCD.filter())
async def on_daily_feedback(
    callback: CallbackQuery,
    callback_data: DailyFeedbackCD,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    repo = Repo(session)
    action = callback_data.action
    report_id = callback_data.report_id

    if action == "y":
        await repo.update_report_feedback(report_id, "done")
        await callback.answer("✅ Отлично! Эффект отразится в следующем daily.")
    elif action == "n":
        await repo.update_report_feedback(report_id, "not_done")
        await callback.answer("Понятно, учтём.")
    elif action == "w":
        await callback.message.answer(
            "Почему не получилось?",
            reply_markup=build_why_reasons_keyboard(report_id),
        )
        await callback.answer()


@router.callback_query(DailyReasonCD.filter())
async def on_daily_reason(
    callback: CallbackQuery,
    callback_data: DailyReasonCD,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    repo = Repo(session)
    reason = callback_data.reason
    report_id = callback_data.report_id

    if reason == 4:
        await state.update_data(feedback_report_id=report_id)
        await state.set_state(FeedbackState.waiting_why_text)
        await callback.message.answer("Напишите причину:")
        await callback.answer()
        return

    label = _REASON_LABELS.get(reason, "другое")
    await repo.update_report_feedback(report_id, f"not_done:{label}")
    await callback.answer(f"Записано: {label}")


@router.message(FeedbackState.waiting_why_text, F.text)
async def handle_why_text(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    data = await state.get_data()
    report_id = data.get("feedback_report_id")
    if report_id:
        repo = Repo(session)
        await repo.update_report_feedback(
            report_id, "not_done:другое", message.text.strip()
        )
    await state.set_state(None)
    await message.answer("✅ Спасибо за обратную связь!")


# ── noop callback for pagination counter ───────────────────────────────


@router.callback_query(F.data == "noop")
async def on_noop(callback: CallbackQuery) -> None:
    await callback.answer()
