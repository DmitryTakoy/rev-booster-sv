from __future__ import annotations

from app.analytics.compute import compute_sessions
from app.db.models import Sale


def _sale(sale_id: str, created_at: int, **kwargs) -> Sale:
    return Sale(
        sale_id=sale_id,
        controller_id="ctrl-1",
        created_at=created_at,
        total_price=kwargs.get("total_price", 5000),
        quantity=kwargs.get("quantity", 1),
        income=0,
        inserted_money=0,
        bill=0,
        coin=0,
        digital=0,
        remote_payment=0,
        remote_deposit=0,
    )


def test_single_sale_is_one_session():
    sales = [_sale("s1", 1000)]
    sessions = compute_sessions(sales)
    assert len(sessions) == 1
    assert len(sessions[0]) == 1


def test_two_sales_within_gap_are_one_session():
    sales = [_sale("s1", 1000), _sale("s2", 1100)]
    sessions = compute_sessions(sales, gap_seconds=120)
    assert len(sessions) == 1
    assert len(sessions[0]) == 2


def test_two_sales_beyond_gap_are_two_sessions():
    sales = [_sale("s1", 1000), _sale("s2", 1200)]
    sessions = compute_sessions(sales, gap_seconds=120)
    assert len(sessions) == 2


def test_boundary_exactly_120_seconds():
    sales = [_sale("s1", 1000), _sale("s2", 1120)]
    sessions = compute_sessions(sales, gap_seconds=120)
    assert len(sessions) == 1


def test_boundary_121_seconds():
    sales = [_sale("s1", 1000), _sale("s2", 1121)]
    sessions = compute_sessions(sales, gap_seconds=120)
    assert len(sessions) == 2


def test_empty_sales():
    assert compute_sessions([]) == []


def test_complex_session_chain():
    sales = [
        _sale("s1", 1000),
        _sale("s2", 1050),
        _sale("s3", 1100),
        _sale("s4", 1500),
        _sale("s5", 1550),
        _sale("s6", 2000),
    ]
    sessions = compute_sessions(sales, gap_seconds=120)
    assert len(sessions) == 3
    assert len(sessions[0]) == 3
    assert len(sessions[1]) == 2
    assert len(sessions[2]) == 1


def test_unsorted_input_is_handled():
    sales = [_sale("s3", 1100), _sale("s1", 1000), _sale("s2", 1050)]
    sessions = compute_sessions(sales, gap_seconds=120)
    assert len(sessions) == 1
    assert len(sessions[0]) == 3
    assert sessions[0][0].sale_id == "s1"
