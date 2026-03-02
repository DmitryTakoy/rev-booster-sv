from __future__ import annotations

from app.utils.money import format_rub, kopecks_to_rub, rub_to_kopecks


def test_kopecks_to_rub_whole():
    assert kopecks_to_rub(10000) == 100.0


def test_kopecks_to_rub_fractional():
    assert kopecks_to_rub(10050) == 100.50


def test_kopecks_to_rub_zero():
    assert kopecks_to_rub(0) == 0.0


def test_rub_to_kopecks():
    assert rub_to_kopecks(100.0) == 10000


def test_rub_to_kopecks_fractional():
    assert rub_to_kopecks(99.99) == 9999


def test_rub_to_kopecks_rounding():
    assert rub_to_kopecks(1.005) == 100


def test_format_rub_whole():
    assert format_rub(10000) == "100 ₽"


def test_format_rub_fractional():
    result = format_rub(10050)
    assert "100" in result
    assert "50" in result
    assert "₽" in result


def test_format_rub_zero():
    assert format_rub(0) == "0 ₽"


def test_format_rub_large():
    result = format_rub(1_000_000)
    assert "₽" in result
    assert "10" in result
