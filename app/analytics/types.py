from __future__ import annotations

from pydantic import BaseModel


class WorkHours(BaseModel):
    mode: str = "observed"
    start_hour: int = 0
    end_hour: int = 23
    timezone: str = "Europe/Moscow"
    note: str = ""


class RevenueMetrics(BaseModel):
    last_7d_rub: float
    prev_7d_rub: float
    change_7d_pct: float | None
    change_7d_note: str | None = None
    last_28d_rub: float
    prev_28d_rub: float
    change_28d_pct: float | None
    change_28d_note: str | None = None
    total_rub: float
    data_from: str = ""
    data_to: str = ""


class PackSize(BaseModel):
    amount_rub: float
    games: int
    share_pct: float


class PriceMetrics(BaseModel):
    unit_price_rub: float
    anchor_amount_rub: float
    pack_sizes: list[PackSize]


class HourlyWindow(BaseModel):
    top_2_revenue_hours: list[int]
    top_2_count_hours: list[int]
    bottom_2_hours: list[int]


class DemandMetrics(BaseModel):
    weekday: HourlyWindow
    weekend: HourlyWindow


class SessionMetrics(BaseModel):
    total_sessions: int
    pct_2plus: float
    pct_3plus: float
    pct_5plus: float
    avg_per_session: float
    median_per_session: float


class AnalyticsResult(BaseModel):
    total_sales: int
    total_quantity: int
    work_hours: WorkHours
    revenue: RevenueMetrics
    prices: PriceMetrics
    demand: DemandMetrics
    sessions: SessionMetrics


class DailyMetrics(BaseModel):
    date: str
    total_revenue_rub: float
    total_quantity: int
    peak_3h_window: list[int]
    peak_3h_revenue_rub: float
    weakest_hour: int
    weakest_hour_revenue_rub: float
    fact_check: str
    work_hours: WorkHours | None = None
