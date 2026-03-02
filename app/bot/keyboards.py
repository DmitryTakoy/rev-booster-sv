from __future__ import annotations

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.utils.pagination import DEFAULT_PAGE_SIZE, paginate, total_pages

COLUMNS = 2


# ── Callback data factories ────────────────────────────────────────────


class CtrlSelectCD(CallbackData, prefix="cs"):
    id: str


class CtrlPageCD(CallbackData, prefix="cp"):
    page: int


class CtrlSearchCD(CallbackData, prefix="csr"):
    pass


class CtrlResetCD(CallbackData, prefix="crst"):
    pass


class SettingsWizardCD(CallbackData, prefix="sw"):
    step: str
    value: int


class DailyFeedbackCD(CallbackData, prefix="df"):
    action: str
    report_id: int


class DailyReasonCD(CallbackData, prefix="dr"):
    report_id: int
    reason: int


class TrialFeedbackCD(CallbackData, prefix="tf"):
    action: str
    report_id: int


class ReportActionCD(CallbackData, prefix="ra"):
    action: str


class SendReportCD(CallbackData, prefix="sr"):
    action: str  # "yes" | "no"
    controller_id: str


# ── Keyboard builders ──────────────────────────────────────────────────


def build_controller_keyboard(
    controllers: list[dict],
    page: int = 1,
    page_size: int = DEFAULT_PAGE_SIZE,
) -> InlineKeyboardMarkup:
    page_items = paginate(controllers, page, page_size)
    pages = total_pages(len(controllers), page_size)

    rows: list[list[InlineKeyboardButton]] = []
    for i in range(0, len(page_items), COLUMNS):
        row_items = page_items[i : i + COLUMNS]
        row = [
            InlineKeyboardButton(
                text=f"{c.get('humanName', '?')} • {c.get('serialNumber', '')}",
                callback_data=CtrlSelectCD(id=c["id"]).pack(),
            )
            for c in row_items
        ]
        rows.append(row)

    nav_row: list[InlineKeyboardButton] = []
    if page > 1:
        nav_row.append(
            InlineKeyboardButton(text="◀️", callback_data=CtrlPageCD(page=page - 1).pack())
        )
    nav_row.append(InlineKeyboardButton(text=f"{page}/{pages}", callback_data="noop"))
    if page < pages:
        nav_row.append(
            InlineKeyboardButton(text="▶️", callback_data=CtrlPageCD(page=page + 1).pack())
        )
    rows.append(nav_row)

    util_row = [
        InlineKeyboardButton(text="🔎 Поиск", callback_data=CtrlSearchCD().pack()),
        InlineKeyboardButton(text="✖️ Сброс", callback_data=CtrlResetCD().pack()),
    ]
    rows.append(util_row)

    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_settings_cpd_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=str(v), callback_data=SettingsWizardCD(step="cpd", value=v).pack()
                )
                for v in (0, 1, 2, 3)
            ]
        ]
    )


def build_settings_pct_keyboard(step: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"{v}%", callback_data=SettingsWizardCD(step=step, value=v).pack()
                )
                for v in (5, 10, 15, 20)
            ]
        ]
    )


def build_report_action_keyboard(report_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📋 План на завтра", callback_data=ReportActionCD(action="plan").pack()
                ),
                InlineKeyboardButton(
                    text="⚙️ Настройки", callback_data=ReportActionCD(action="set").pack()
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🔄 Сменить автомат",
                    callback_data=ReportActionCD(action="ctrl").pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text="👍 полезно",
                    callback_data=TrialFeedbackCD(action="g", report_id=report_id).pack(),
                ),
                InlineKeyboardButton(
                    text="🤷 так себе",
                    callback_data=TrialFeedbackCD(action="m", report_id=report_id).pack(),
                ),
                InlineKeyboardButton(
                    text="👎 нет",
                    callback_data=TrialFeedbackCD(action="b", report_id=report_id).pack(),
                ),
            ],
        ]
    )


def build_send_report_keyboard(controller_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Да, прислать отчёт",
                    callback_data=SendReportCD(action="yes", controller_id=controller_id).pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text="⏭ Нет, только рекомендации",
                    callback_data=SendReportCD(action="no", controller_id=controller_id).pack(),
                ),
            ],
        ]
    )


def build_daily_feedback_keyboard(report_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Сделал",
                    callback_data=DailyFeedbackCD(
                        action="y", report_id=report_id
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text="❌ Не сделал",
                    callback_data=DailyFeedbackCD(
                        action="n", report_id=report_id
                    ).pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🤔 Почему не сделал?",
                    callback_data=DailyFeedbackCD(
                        action="w", report_id=report_id
                    ).pack(),
                ),
            ],
        ]
    )


def build_why_reasons_keyboard(report_id: int) -> InlineKeyboardMarkup:
    reasons = [
        (1, "Не успел"),
        (2, "Не знаю где менять"),
        (3, "Страшно"),
        (4, "Другое"),
    ]
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=label,
                    callback_data=DailyReasonCD(report_id=report_id, reason=code).pack(),
                )
                for code, label in reasons
            ]
        ]
    )
