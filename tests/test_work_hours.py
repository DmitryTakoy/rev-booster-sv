from __future__ import annotations

import pendulum

from app.analytics.compute import (
    compute_hourly_aggregates,
    compute_work_hours,
    _in_work_hours,
)
from app.analytics.types import WorkHours
from app.db.models import Sale


def _sale_at(sale_id: str, dt: pendulum.DateTime, total_price: int = 5000, quantity: int = 1) -> Sale:
    return Sale(
        sale_id=sale_id, controller_id="c1", created_at=int(dt.timestamp()),
        total_price=total_price, quantity=quantity, income=0,
        inserted_money=0, bill=0, coin=0, digital=0,
        remote_payment=0, remote_deposit=0,
    )


TZ = "Europe/Moscow"


def test_work_hours_p5_p95():
    base = pendulum.datetime(2026, 2, 23, tz=TZ)
    sales = []
    for h in range(8, 22):
        for i in range(10):
            sales.append(_sale_at(f"s{h}_{i}", base.at(h, i * 5)))
    sales.append(_sale_at("outlier_early", base.at(3, 0)))
    sales.append(_sale_at("outlier_late", base.at(23, 50)))

    wh = compute_work_hours(sales, TZ)
    assert wh.start_hour >= 7
    assert wh.end_hour <= 22
    assert wh.mode == "observed"
    assert 3 < wh.start_hour
    assert wh.end_hour < 23


def test_hourly_filters_non_work_hours():
    wh = WorkHours(start_hour=9, end_hour=21, timezone=TZ)
    base = pendulum.datetime(2026, 2, 23, tz=TZ)
    sales = [
        _sale_at("s1", base.at(5, 0), 1000),
        _sale_at("s2", base.at(12, 0), 2000),
        _sale_at("s3", base.at(23, 0), 3000),
    ]

    weekday, _ = compute_hourly_aggregates(sales, TZ, wh)
    assert 5 not in weekday
    assert 23 not in weekday
    assert 12 in weekday
    assert weekday[12]["revenue"] == 2000


def test_weak_hour_not_outside_work_hours():
    """Bottom hours should only be within work hours, not 3 AM."""
    wh = WorkHours(start_hour=9, end_hour=21, timezone=TZ)
    base = pendulum.datetime(2026, 2, 23, tz=TZ)
    sales = [
        _sale_at("s1", base.at(10, 0), 5000),
        _sale_at("s2", base.at(14, 0), 3000),
        _sale_at("s3", base.at(20, 0), 1000),
    ]
    weekday, _ = compute_hourly_aggregates(sales, TZ, wh)
    hours_in_result = list(weekday.keys())
    for h in hours_in_result:
        assert _in_work_hours(h, wh), f"Hour {h} is outside work hours"


def test_in_work_hours():
    wh = WorkHours(start_hour=8, end_hour=22)
    assert _in_work_hours(8, wh)
    assert _in_work_hours(22, wh)
    assert not _in_work_hours(7, wh)
    assert not _in_work_hours(23, wh)


def test_empty_sales_work_hours():
    wh = compute_work_hours([], TZ)
    assert "нет данных" in wh.note
