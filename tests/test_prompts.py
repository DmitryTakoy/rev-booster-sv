from __future__ import annotations

import re

from app.llm.prompts import (
    DAILY_REPORT_SYSTEM,
    INITIAL_REPORT_SYSTEM,
    build_daily_report_input,
)

FORBIDDEN_MANUAL_CHECK = [
    "посмотрите",
    "проверьте",
    "сравните",
    "оцените",
    "как проверить",
    "проверить результат завтра",
]


# ── INITIAL_REPORT_SYSTEM ──────────────────────────────────────────────


def test_initial_no_manual_check_instructions():
    """INITIAL_REPORT_SYSTEM must not instruct the LLM to ask the user to verify."""
    lower = INITIAL_REPORT_SYSTEM.lower()
    assert "как проверить результат" not in lower
    assert "укажи, как проверить" not in lower


def test_initial_has_auto_fact_rule():
    lower = INITIAL_REPORT_SYSTEM.lower()
    assert "бот" in lower or "сами" in lower


def test_initial_bans_sku_products():
    lower = INITIAL_REPORT_SYSTEM.lower()
    assert "не пиши" in lower
    assert "sku" in lower or "продукт" in lower


def test_initial_has_work_hours():
    lower = INITIAL_REPORT_SYSTEM.lower()
    assert "рабочие часы" in lower
    assert "work_hours" in lower


def test_initial_has_pack_sizes():
    lower = INITIAL_REPORT_SYSTEM.lower()
    assert "pack_sizes" in lower or "пакет" in lower


def test_initial_has_series_section():
    lower = INITIAL_REPORT_SYSTEM.lower()
    assert "серии" in lower or "сери" in lower


# ── DAILY_REPORT_SYSTEM ────────────────────────────────────────────────


def test_daily_requires_fact_line():
    lower = DAILY_REPORT_SYSTEM.lower()
    assert "факт" in lower
    assert "обязательно" in lower or "обязательна" in lower


def test_daily_handles_missing_fact_check():
    lower = DAILY_REPORT_SYSTEM.lower()
    assert "н/д" in lower


def test_daily_bans_manual_phrases_in_prompt():
    lower = DAILY_REPORT_SYSTEM.lower()
    assert "запрещено" in lower
    for phrase in FORBIDDEN_MANUAL_CHECK:
        context_ban = f"«{phrase}»" in lower or f"'{phrase}'" in lower or phrase in lower
        if context_ban:
            surrounding = lower[max(0, lower.index(phrase) - 30) : lower.index(phrase) + 50]
            assert "запрещено" in lower or "не " in surrounding or "никаких" in surrounding, (
                f"'{phrase}' appears in DAILY_REPORT_SYSTEM without being banned"
            )


def test_daily_does_not_instruct_user_to_check():
    """The prompt must tell LLM NOT to ask user to check, not ask them to."""
    lines = DAILY_REPORT_SYSTEM.split("\n")
    for line in lines:
        lower_line = line.lower().strip()
        if lower_line.startswith("запрещено") or lower_line.startswith("-"):
            continue
        for phrase in FORBIDDEN_MANUAL_CHECK:
            if phrase in lower_line:
                assert (
                    "запрещено" in lower_line
                    or "не " in lower_line
                    or "никаких" in lower_line
                ), f"Line contains '{phrase}' without negation: {line}"


# ── build_daily_report_input ───────────────────────────────────────────


def test_daily_input_includes_fact_check():
    import json

    result = build_daily_report_input(
        controller_name="Test",
        daily_metrics={
            "date": "27.02.2026",
            "total_revenue_rub": 100.0,
            "fact_check": "рекомендация применена; +6.2%",
        },
        settings={"changes_per_day": 1},
    )
    data = json.loads(result)
    assert data["daily"]["fact_check"] == "рекомендация применена; +6.2%"


def test_daily_input_null_fact_check():
    import json

    result = build_daily_report_input(
        controller_name="Test",
        daily_metrics={
            "date": "27.02.2026",
            "total_revenue_rub": 100.0,
            "fact_check": "н/д (предыдущая рекомендация отсутствует)",
        },
        settings={"changes_per_day": 1},
    )
    data = json.loads(result)
    assert "н/д" in data["daily"]["fact_check"]


# ── No forbidden phrases in bot response templates ─────────────────────


def test_no_forbidden_phrases_in_bot_code():
    """Scan key bot router files for forbidden manual-check phrases
    that would be sent directly to users (not in prompt ban-lists)."""
    import pathlib

    routers_dir = pathlib.Path(__file__).parent.parent / "app" / "bot" / "routers"
    banned = re.compile(
        r"(?<!не )(?<!никаких )(?<!«)(проверим результат завтра|завтра проверим)",
        re.IGNORECASE,
    )
    for py_file in routers_dir.glob("*.py"):
        content = py_file.read_text()
        matches = banned.findall(content)
        assert not matches, f"{py_file.name} contains forbidden phrase: {matches}"
