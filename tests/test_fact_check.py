from __future__ import annotations

from app.analytics.compute import _check_execution
from app.db.models import Sale

TZ = "Europe/Moscow"


def _sale(sale_id: str, created_at: int, total_price: int, quantity: int) -> Sale:
    return Sale(
        sale_id=sale_id,
        controller_id="ctrl-1",
        created_at=created_at,
        total_price=total_price,
        quantity=quantity,
        income=0,
        inserted_money=0,
        bill=0,
        coin=0,
        digital=0,
        remote_payment=0,
        remote_deposit=0,
    )


def test_no_recommendation_returns_string():
    result = _check_execution(None, [], [], TZ)
    assert isinstance(result, str)
    assert "н/д" in result


def test_empty_hours_returns_string():
    result = _check_execution({"hours": []}, [], [], TZ)
    assert isinstance(result, str)
    assert "н/д" in result


def test_no_sales_in_window_returns_string():
    rec = {"hours": [14, 15, 16]}
    result = _check_execution(rec, [], [], TZ)
    assert isinstance(result, str)
    assert "н/д" in result


def test_recommendation_applied_detected():
    import pendulum

    base_day = pendulum.datetime(2026, 2, 26, 14, 30, tz=TZ)
    yesterday = pendulum.datetime(2026, 2, 27, 14, 30, tz=TZ)

    baseline = [_sale("b1", int(base_day.timestamp()), 5000, 1)]
    yesterday_sales = [_sale("y1", int(yesterday.timestamp()), 5500, 1)]

    rec = {"hours": [14]}
    result = _check_execution(rec, yesterday_sales, baseline, TZ)
    assert isinstance(result, str)
    assert "применена" in result or "выросла" in result or "снизилась" in result


def test_no_change_detected():
    import pendulum

    base_day = pendulum.datetime(2026, 2, 26, 14, 30, tz=TZ)
    yesterday = pendulum.datetime(2026, 2, 27, 14, 30, tz=TZ)

    baseline = [_sale("b1", int(base_day.timestamp()), 5000, 1)]
    yesterday_sales = [_sale("y1", int(yesterday.timestamp()), 5000, 1)]

    rec = {"hours": [14]}
    result = _check_execution(rec, yesterday_sales, baseline, TZ)
    assert isinstance(result, str)
    assert "не применялась" in result


def test_never_returns_none():
    """_check_execution must return str in all code paths."""
    cases = [
        (None, [], []),
        ({}, [], []),
        ({"hours": []}, [], []),
        ({"hours": [10]}, [], []),
    ]
    for rec, y, b in cases:
        result = _check_execution(rec, y, b, TZ)
        assert result is not None, f"Got None for rec={rec}"
        assert isinstance(result, str), f"Got {type(result)} for rec={rec}"
