from __future__ import annotations

import pendulum

from app.analytics.compute import compute_hourly_aggregates
from app.db.models import Sale


def _sale_at(sale_id: str, dt: pendulum.DateTime, total_price: int, quantity: int) -> Sale:
    return Sale(
        sale_id=sale_id,
        controller_id="ctrl-1",
        created_at=int(dt.timestamp()),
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


def test_weekday_vs_weekend_split():
    tz = "Europe/Moscow"
    monday = pendulum.datetime(2026, 2, 23, 14, 0, tz=tz)  # Monday
    saturday = pendulum.datetime(2026, 2, 28, 14, 0, tz=tz)  # Saturday

    sales = [
        _sale_at("s1", monday, 5000, 1),
        _sale_at("s2", saturday, 3000, 2),
    ]

    weekday, weekend = compute_hourly_aggregates(sales, tz)

    assert 14 in weekday
    assert weekday[14]["revenue"] == 5000
    assert weekday[14]["count"] == 1

    assert 14 in weekend
    assert weekend[14]["revenue"] == 3000
    assert weekend[14]["count"] == 2


def test_multiple_hours_aggregation():
    tz = "Europe/Moscow"
    base = pendulum.datetime(2026, 2, 23, tz=tz)  # Monday

    sales = [
        _sale_at("s1", base.at(10, 0), 1000, 1),
        _sale_at("s2", base.at(10, 30), 2000, 2),
        _sale_at("s3", base.at(14, 0), 3000, 1),
    ]

    weekday, weekend = compute_hourly_aggregates(sales, tz)

    assert weekday[10]["revenue"] == 3000
    assert weekday[10]["count"] == 3
    assert weekday[14]["revenue"] == 3000
    assert weekday[14]["count"] == 1
    assert len(weekend) == 0


def test_empty_sales():
    weekday, weekend = compute_hourly_aggregates([], "Europe/Moscow")
    assert weekday == {}
    assert weekend == {}


def test_timezone_matters():
    tz_msk = "Europe/Moscow"
    tz_utc = "UTC"
    dt_utc = pendulum.datetime(2026, 2, 23, 22, 0, tz="UTC")  # Monday 22:00 UTC = 01:00+3 Tuesday

    sale = _sale_at("s1", dt_utc, 5000, 1)

    wd_msk, _ = compute_hourly_aggregates([sale], tz_msk)
    wd_utc, _ = compute_hourly_aggregates([sale], tz_utc)

    assert 1 in wd_msk  # 01:00 MSK (Tuesday)
    assert 22 in wd_utc  # 22:00 UTC (Monday)
