from __future__ import annotations

import math
from collections import defaultdict
from statistics import median

import pendulum

from app.analytics.types import (
    AnalyticsResult,
    DailyMetrics,
    DemandMetrics,
    HourlyWindow,
    PackSize,
    PriceMetrics,
    RevenueMetrics,
    SessionMetrics,
    WorkHours,
)
from app.db.models import Sale
from app.utils.money import kopecks_to_rub


# ── Work hours (p5–p95) ────────────────────────────────────────────────


def compute_work_hours(sales: list[Sale], tz: str) -> WorkHours:
    if not sales:
        return WorkHours(timezone=tz, note="нет данных")
    hours = [pendulum.from_timestamp(s.created_at, tz=tz).hour for s in sales]
    hours.sort()
    n = len(hours)
    p5 = hours[int(n * 0.05)]
    p95 = hours[int(min(n * 0.95, n - 1))]
    return WorkHours(
        mode="observed",
        start_hour=p5,
        end_hour=p95,
        timezone=tz,
        note=f"по данным продаж (p5–p95), {p5}:00–{p95 + 1}:00",
    )


def _in_work_hours(hour: int, wh: WorkHours) -> bool:
    return wh.start_hour <= hour <= wh.end_hour


# ── Sessions ────────────────────────────────────────────────────────────


def compute_sessions(
    sales: list[Sale], gap_seconds: int = 120
) -> list[list[Sale]]:
    if not sales:
        return []
    sorted_sales = sorted(sales, key=lambda s: s.created_at)
    sessions: list[list[Sale]] = [[sorted_sales[0]]]
    for sale in sorted_sales[1:]:
        if sale.created_at - sessions[-1][-1].created_at <= gap_seconds:
            sessions[-1].append(sale)
        else:
            sessions.append([sale])
    return sessions


def _session_metrics(sales: list[Sale]) -> SessionMetrics:
    sessions = compute_sessions(sales)
    total = len(sessions)
    if total == 0:
        return SessionMetrics(
            total_sessions=0, pct_2plus=0, pct_3plus=0,
            pct_5plus=0, avg_per_session=0, median_per_session=0,
        )
    lengths = [len(s) for s in sessions]
    return SessionMetrics(
        total_sessions=total,
        pct_2plus=round(sum(1 for l in lengths if l >= 2) / total * 100, 1),
        pct_3plus=round(sum(1 for l in lengths if l >= 3) / total * 100, 1),
        pct_5plus=round(sum(1 for l in lengths if l >= 5) / total * 100, 1),
        avg_per_session=round(sum(lengths) / total, 2),
        median_per_session=median(lengths),
    )


# ── Hourly aggregates (work-hours aware) ───────────────────────────────


def compute_hourly_aggregates(
    sales: list[Sale], tz: str, wh: WorkHours | None = None,
) -> tuple[dict[int, dict[str, int]], dict[int, dict[str, int]]]:
    weekday: dict[int, dict[str, int]] = defaultdict(lambda: {"revenue": 0, "count": 0})
    weekend: dict[int, dict[str, int]] = defaultdict(lambda: {"revenue": 0, "count": 0})
    for s in sales:
        dt = pendulum.from_timestamp(s.created_at, tz=tz)
        hour = dt.hour
        if wh and not _in_work_hours(hour, wh):
            continue
        target = weekend if dt.day_of_week >= 5 else weekday
        target[hour]["revenue"] += s.total_price
        target[hour]["count"] += s.quantity
    return dict(weekday), dict(weekend)


def _top_bottom_hours(hourly: dict[int, dict[str, int]]) -> HourlyWindow:
    if not hourly:
        return HourlyWindow(top_2_revenue_hours=[], top_2_count_hours=[], bottom_2_hours=[])
    by_rev = sorted(hourly.items(), key=lambda x: x[1]["revenue"], reverse=True)
    by_cnt = sorted(hourly.items(), key=lambda x: x[1]["count"], reverse=True)
    bottom = [h for h, _ in by_rev[-2:]] if len(by_rev) >= 2 else [h for h, _ in by_rev]
    return HourlyWindow(
        top_2_revenue_hours=[h for h, _ in by_rev[:2]],
        top_2_count_hours=[h for h, _ in by_cnt[:2]],
        bottom_2_hours=bottom,
    )


# ── Pack sizes / unit price ────────────────────────────────────────────


def _compute_prices(sales: list[Sale]) -> PriceMetrics:
    total_rev = sum(s.total_price for s in sales)
    total_qty = sum(s.quantity for s in sales)
    unit_price = total_rev / total_qty if total_qty else 0

    amount_counts: dict[int, int] = defaultdict(int)
    for s in sales:
        if s.total_price > 0:
            amount_counts[s.total_price] += 1
    total_tx = sum(amount_counts.values())

    packs: list[PackSize] = []
    for amount, count in sorted(amount_counts.items(), key=lambda x: x[1], reverse=True)[:5]:
        games = max(1, round(amount / unit_price)) if unit_price > 0 else 1
        packs.append(PackSize(
            amount_rub=kopecks_to_rub(amount),
            games=games,
            share_pct=round(count / total_tx * 100, 1) if total_tx else 0,
        ))

    anchor = packs[0].amount_rub if packs else 0

    return PriceMetrics(
        unit_price_rub=round(kopecks_to_rub(int(unit_price)), 2) if unit_price else 0,
        anchor_amount_rub=anchor,
        pack_sizes=packs,
    )


# ── Full analytics ─────────────────────────────────────────────────────


def compute_all_metrics(
    sales: list[Sale],
    tz: str,
    now: pendulum.DateTime | None = None,
) -> AnalyticsResult:
    if now is None:
        now = pendulum.now(tz)

    now_ts = int(now.timestamp())
    d7 = int(now.subtract(days=7).timestamp())
    d14 = int(now.subtract(days=14).timestamp())
    d28 = int(now.subtract(days=28).timestamp())
    d56 = int(now.subtract(days=56).timestamp())

    min_ts = min(s.created_at for s in sales) if sales else now_ts
    max_ts = max(s.created_at for s in sales) if sales else now_ts
    data_span_days = (max_ts - min_ts) / 86400

    data_from = pendulum.from_timestamp(min_ts, tz=tz).format("DD.MM.YYYY")
    data_to = pendulum.from_timestamp(max_ts, tz=tz).format("DD.MM.YYYY")

    sales_7d = [s for s in sales if d7 <= s.created_at <= now_ts]
    sales_prev_7d = [s for s in sales if d14 <= s.created_at < d7]
    sales_28d = [s for s in sales if d28 <= s.created_at <= now_ts]
    sales_prev_28d = [s for s in sales if d56 <= s.created_at < d28]

    rev_7d = sum(s.total_price for s in sales_7d)
    rev_prev_7d = sum(s.total_price for s in sales_prev_7d)
    rev_28d = sum(s.total_price for s in sales_28d)
    rev_prev_28d = sum(s.total_price for s in sales_prev_28d)
    total_rev = sum(s.total_price for s in sales)

    has_enough_7d = data_span_days >= 14
    has_enough_28d = data_span_days >= 56

    if has_enough_7d and rev_prev_7d:
        change_7d_pct = round((rev_7d - rev_prev_7d) / rev_prev_7d * 100, 1)
        change_7d_note = None
    elif not has_enough_7d:
        change_7d_pct = None
        change_7d_note = f"н/д (нужно 14+ дней, есть {data_span_days:.0f})"
    else:
        change_7d_pct = None
        change_7d_note = "н/д (нет выручки в предыдущем периоде)"

    if has_enough_28d and rev_prev_28d:
        change_28d_pct = round((rev_28d - rev_prev_28d) / rev_prev_28d * 100, 1)
        change_28d_note = None
    elif not has_enough_28d:
        change_28d_pct = None
        change_28d_note = f"н/д (нужно 56+ дней, есть {data_span_days:.0f})"
    else:
        change_28d_pct = None
        change_28d_note = "н/д (нет выручки в предыдущем периоде)"

    revenue = RevenueMetrics(
        last_7d_rub=kopecks_to_rub(rev_7d),
        prev_7d_rub=kopecks_to_rub(rev_prev_7d),
        change_7d_pct=change_7d_pct,
        change_7d_note=change_7d_note,
        last_28d_rub=kopecks_to_rub(rev_28d),
        prev_28d_rub=kopecks_to_rub(rev_prev_28d),
        change_28d_pct=change_28d_pct,
        change_28d_note=change_28d_note,
        total_rub=kopecks_to_rub(total_rev),
        data_from=data_from,
        data_to=data_to,
    )

    prices = _compute_prices(sales)

    wh = compute_work_hours(sales, tz)
    wd_hourly, we_hourly = compute_hourly_aggregates(sales, tz, wh)
    demand = DemandMetrics(
        weekday=_top_bottom_hours(wd_hourly),
        weekend=_top_bottom_hours(we_hourly),
    )

    sessions = _session_metrics(sales)

    return AnalyticsResult(
        total_sales=len(sales),
        total_quantity=sum(s.quantity for s in sales),
        work_hours=wh,
        revenue=revenue,
        prices=prices,
        demand=demand,
        sessions=sessions,
    )


# ── Daily metrics ──────────────────────────────────────────────────────


def compute_daily_metrics(
    yesterday_sales: list[Sale],
    baseline_sales: list[Sale],
    tz: str,
    prev_recommendation: dict | None = None,
    wh: WorkHours | None = None,
) -> DailyMetrics:
    now = pendulum.now(tz)
    yesterday = now.subtract(days=1)

    if wh is None:
        wh = compute_work_hours(yesterday_sales, tz)

    hourly_rev: dict[int, int] = defaultdict(int)
    hourly_cnt: dict[int, int] = defaultdict(int)
    for s in yesterday_sales:
        dt = pendulum.from_timestamp(s.created_at, tz=tz)
        if not _in_work_hours(dt.hour, wh):
            continue
        hourly_rev[dt.hour] += s.total_price
        hourly_cnt[dt.hour] += s.quantity

    total_rev = sum(hourly_rev.values())
    total_qty = sum(hourly_cnt.values())

    best_3h: list[int] = []
    best_3h_rev = 0
    for start_h in range(wh.start_hour, min(wh.end_hour - 1, 22)):
        window = [h for h in (start_h, start_h + 1, start_h + 2) if _in_work_hours(h, wh)]
        w_rev = sum(hourly_rev.get(h, 0) for h in window)
        if w_rev > best_3h_rev:
            best_3h_rev = w_rev
            best_3h = window

    work_range = range(wh.start_hour, wh.end_hour + 1)
    worst_hour = min(work_range, key=lambda h: hourly_rev.get(h, 0)) if hourly_rev else wh.start_hour
    worst_rev = hourly_rev.get(worst_hour, 0)

    fact_check = _check_execution(
        prev_recommendation, yesterday_sales, baseline_sales, tz
    )

    return DailyMetrics(
        date=yesterday.format("DD.MM.YYYY"),
        total_revenue_rub=kopecks_to_rub(total_rev),
        total_quantity=total_qty,
        peak_3h_window=best_3h,
        peak_3h_revenue_rub=kopecks_to_rub(best_3h_rev),
        weakest_hour=worst_hour,
        weakest_hour_revenue_rub=kopecks_to_rub(worst_rev),
        fact_check=fact_check,
        work_hours=wh,
    )


def _check_execution(
    prev_recommendation: dict | None,
    yesterday_sales: list[Sale],
    baseline_sales: list[Sale],
    tz: str,
) -> str:
    if not prev_recommendation:
        return "н/д (предыдущая рекомендация отсутствует)"

    rec_hours = prev_recommendation.get("hours", [])
    if not rec_hours:
        return "н/д (в предыдущей рекомендации не указаны целевые часы)"

    rec_sales = [
        s for s in yesterday_sales
        if pendulum.from_timestamp(s.created_at, tz=tz).hour in rec_hours and s.quantity > 0
    ]
    base_sales = [
        s for s in baseline_sales
        if pendulum.from_timestamp(s.created_at, tz=tz).hour in rec_hours and s.quantity > 0
    ]

    if not rec_sales:
        return "н/д (нет продаж в рекомендованном окне вчера)"

    rec_unit = median([s.total_price / s.quantity for s in rec_sales])
    base_unit = (
        median([s.total_price / s.quantity for s in base_sales])
        if base_sales else rec_unit
    )

    rec_rub = kopecks_to_rub(int(rec_unit))
    base_rub = kopecks_to_rub(int(base_unit))

    if not base_sales:
        return f"рекомендация активна; цена/игра {rec_rub:.2f} ₽, нет базы для сравнения"

    delta_pct = (rec_unit - base_unit) / base_unit * 100 if base_unit else 0

    if abs(delta_pct) < 2:
        return (
            f"рекомендация не применялась; цена/игра "
            f"{rec_rub:.2f} ₽ ≈ база {base_rub:.2f} ₽ — изменений нет"
        )

    direction = "выросла" if delta_pct > 0 else "снизилась"
    return (
        f"рекомендация применена; цена/игра {direction} "
        f"с {base_rub:.2f} ₽ до {rec_rub:.2f} ₽ ({delta_pct:+.1f}%)"
    )
