from __future__ import annotations

from app.analytics.compute import _compute_prices
from app.db.models import Sale


def _sale(sale_id: str, total_price: int, quantity: int) -> Sale:
    return Sale(
        sale_id=sale_id, controller_id="c1", created_at=1700000000,
        total_price=total_price, quantity=quantity, income=0,
        inserted_money=0, bill=0, coin=0, digital=0,
        remote_payment=0, remote_deposit=0,
    )


def test_unit_price_is_revenue_over_units():
    sales = [
        _sale("s1", 10000, 4),
        _sale("s2", 10000, 4),
        _sale("s3", 5000, 2),
    ]
    prices = _compute_prices(sales)
    assert prices.unit_price_rub == 25.0


def test_pack_sizes_games_calculation():
    sales = [_sale(f"s{i}", 10000, 4) for i in range(97)]
    sales += [_sale(f"x{i}", 20000, 8) for i in range(3)]
    prices = _compute_prices(sales)
    assert len(prices.pack_sizes) >= 1
    top = prices.pack_sizes[0]
    assert top.amount_rub == 100.0
    assert top.games == 4
    assert top.share_pct > 95


def test_anchor_amount():
    sales = [_sale(f"s{i}", 10000, 4) for i in range(50)]
    prices = _compute_prices(sales)
    assert prices.anchor_amount_rub == 100.0


def test_empty_sales():
    prices = _compute_prices([])
    assert prices.unit_price_rub == 0
    assert prices.pack_sizes == []
