from __future__ import annotations

import asyncio
import logging
from typing import Any

import pendulum

from app.db.repo import Repo
from app.smartvend.client import SmartVendClient

logger = logging.getLogger(__name__)

CHUNK_DAYS = 30


def _int(val: Any) -> int:
    """SmartVend returns money fields as strings."""
    if val is None:
        return 0
    try:
        return int(val)
    except (ValueError, TypeError):
        return 0


def _sale_to_row(sale: dict[str, Any], controller_id: str) -> dict[str, Any]:
    return {
        "sale_id": sale["saleId"],
        "controller_id": controller_id,
        "created_at": _int(sale.get("createdAt")),
        "total_price": _int(sale.get("totalPrice")),
        "income": _int(sale.get("income")),
        "inserted_money": _int(sale.get("insertedMoney")),
        "bill": _int(sale.get("bill")),
        "coin": _int(sale.get("coin")),
        "digital": _int(sale.get("digital")),
        "remote_payment": _int(sale.get("remotePayment")),
        "remote_deposit": _int(sale.get("remoteDeposit")),
        "quantity": _int(sale.get("quantity")),
        "payment_types": sale.get("paymentTypes"),
        "raw": sale,
    }


async def sync_sales_chunk(
    client: SmartVendClient,
    repo: Repo,
    controller_id: str,
    from_ts: int,
    to_ts: int,
) -> int:
    items = await client.get_all_sales(controller_id, from_ts, to_ts)
    if not items:
        return 0

    tz = items[0].get("controllerTimezone")
    if tz:
        ctrl = await repo.get_controller(controller_id)
        if ctrl and ctrl.timezone != tz:
            ctrl.timezone = tz
            await repo.session.flush()

    rows = [_sale_to_row(s, controller_id) for s in items]
    count = await repo.upsert_sales(rows)
    logger.info("Synced %d sales for chunk %d–%d", count, from_ts, to_ts)
    return count


async def backfill_sales(
    client: SmartVendClient,
    repo: Repo,
    controller_id: str,
    years: int = 2,
) -> int:
    now = pendulum.now("UTC")
    start = now.subtract(years=years)
    total = 0
    cursor = start
    while cursor < now:
        chunk_end = min(cursor.add(days=CHUNK_DAYS), now)
        count = await sync_sales_chunk(
            client,
            repo,
            controller_id,
            int(cursor.timestamp()),
            int(chunk_end.timestamp()),
        )
        total += count
        cursor = chunk_end
        await asyncio.sleep(0.2)
    logger.info("Backfill complete: %d total sales synced", total)
    return total


async def sync_yesterday(
    client: SmartVendClient,
    repo: Repo,
    controller_id: str,
    tz: str,
) -> int:
    now = pendulum.now(tz)
    yesterday_start = now.subtract(days=1).start_of("day")
    yesterday_end = yesterday_start.end_of("day")
    return await sync_sales_chunk(
        client,
        repo,
        controller_id,
        int(yesterday_start.timestamp()),
        int(yesterday_end.timestamp()),
    )


async def sync_comparison_window(
    client: SmartVendClient,
    repo: Repo,
    controller_id: str,
    tz: str,
    days_back: int = 8,
) -> int:
    """Sync last N days for baseline comparison in daily reports."""
    now = pendulum.now(tz)
    from_dt = now.subtract(days=days_back).start_of("day")
    return await sync_sales_chunk(
        client,
        repo,
        controller_id,
        int(from_dt.timestamp()),
        int(now.timestamp()),
    )
