from __future__ import annotations

import logging
from typing import Any

import httpx
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)


class SmartVendSubscriptionError(Exception):
    """Raised when the API key is valid but the plan does not include API access."""


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in (429, 500, 502, 503, 504)
    return isinstance(exc, (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.ConnectError))


class SmartVendClient:
    def __init__(self, base_url: str, org_key: str) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            headers={
                "x-organization-key": org_key,
                "Content-Type": "application/json",
            },
            timeout=30.0,
        )

    async def close(self) -> None:
        await self._client.aclose()

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=1, max=30),
        retry=retry_if_exception(_is_retryable),
        reraise=True,
    )
    async def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        resp = await self._client.post(path, json=body)
        if resp.status_code == 403:
            try:
                payload = resp.json()
                error_type = (
                    payload.get("result", {})
                    .get("failure", {})
                    .get("data", {})
                    .get("type", "")
                )
            except Exception:
                error_type = ""
            if error_type == "permission_error":
                raise SmartVendSubscriptionError()
        resp.raise_for_status()
        return resp.json()

    async def get_controllers(self) -> list[dict[str, Any]]:
        data = await self._post("/v1/get-list-of-controllers", {})
        return data.get("result", {}).get("success", [])

    async def get_sales_page(
        self,
        controller_id: str,
        from_ts: int,
        to_ts: int,
        page: int = 1,
        per_page: int = 1000,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "pagination": {"currentPage": page, "perPage": per_page},
            "dateRange": {"from": from_ts, "to": to_ts},
            "filters": {"controllerIds": [controller_id]},
            "sort": {"field": "createdAt", "direction": -1},
        }
        return await self._post("/v1/get-list-of-sales", body)

    async def get_all_sales(
        self, controller_id: str, from_ts: int, to_ts: int
    ) -> list[dict[str, Any]]:
        all_items: list[dict[str, Any]] = []
        page = 1
        while True:
            data = await self.get_sales_page(controller_id, from_ts, to_ts, page=page)
            success = data.get("result", {}).get("success", {})
            items = success.get("items", [])
            total = success.get("total", 0)
            all_items.extend(items)
            logger.debug("Page %d: got %d items, total=%d", page, len(items), total)
            if len(all_items) >= total or not items:
                break
            page += 1
        return all_items
