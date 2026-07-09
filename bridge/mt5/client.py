from __future__ import annotations

import time
from typing import Any

import httpx

from bridge.mt5.types import SymbolInfo
from bridge.mt5.volume import lots_to_mt5_volume

_RETRYABLE_STATUS = {502, 503, 504}
_RETRY_DELAYS = (1.0, 2.0, 5.0)


class Mt5HttpClient:
    def __init__(
        self,
        base_url: str,
        token: str,
        *,
        timeout: float = 45.0,
        connect_timeout: float = 5.0,
        max_retries: int = 3,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._max_retries = max(1, max_retries)
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        timeout_cfg = httpx.Timeout(timeout, connect=connect_timeout)
        self._client = httpx.Client(
            base_url=self.base_url,
            headers=headers,
            timeout=timeout_cfg,
        )

    def close(self) -> None:
        self._client.close()

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        last_exc: Exception | None = None
        for attempt in range(self._max_retries):
            try:
                response = self._client.request(method, path, **kwargs)
                if response.status_code in _RETRYABLE_STATUS and attempt < self._max_retries - 1:
                    time.sleep(_RETRY_DELAYS[min(attempt, len(_RETRY_DELAYS) - 1)])
                    continue
                response.raise_for_status()
                return response
            except (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError) as exc:
                last_exc = exc
                if attempt < self._max_retries - 1:
                    time.sleep(_RETRY_DELAYS[min(attempt, len(_RETRY_DELAYS) - 1)])
                    continue
                raise
        if last_exc:
            raise last_exc
        raise RuntimeError("mt5 request failed")

    def ping(self) -> dict[str, Any]:
        return self._request("GET", "/ping").json()

    def account(self) -> dict[str, Any]:
        return self._request("GET", "/account").json()

    def terminal(self) -> dict[str, Any]:
        return self._request("GET", "/terminal").json()

    def list_symbols(self) -> list[dict[str, Any]]:
        data = self._request("GET", "/symbols").json()
        return data if isinstance(data, list) else []

    def symbol_info(self, symbol: str) -> SymbolInfo:
        return SymbolInfo.from_api(self._request("GET", f"/symbols/{symbol}").json())

    def tick(self, symbol: str) -> dict[str, Any]:
        return self._request("GET", f"/symbols/{symbol}/tick").json()

    def positions(self, symbol: str | None = None) -> list[dict[str, Any]]:
        params = {"symbol": symbol} if symbol else None
        data = self._request("GET", "/positions", params=params).json()
        return data if isinstance(data, list) else []

    def get_rates(self, symbol: str, timeframe: str, count: int = 200) -> list[dict[str, Any]]:
        data = self._request(
            "GET",
            f"/symbols/{symbol}/rates",
            params={"timeframe": timeframe, "count": count},
        ).json()
        return data if isinstance(data, list) else []

    def get_deals(self, from_ts: int, to_ts: int) -> list[dict[str, Any]]:
        data = self._request(
            "GET",
            "/history/deals",
            params={"from": from_ts, "to": to_ts},
        ).json()
        return data if isinstance(data, list) else []

    def modify_position(self, ticket: int, *, sl: float | None = None, tp: float | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {}
        if sl is not None:
            body["sl"] = sl
        if tp is not None:
            body["tp"] = tp
        return self._request("PUT", f"/positions/{ticket}", json=body).json()

    def place_market_order(
        self,
        symbol: str,
        side: str,
        lots: float,
        *,
        sl: float | None = None,
        tp: float | None = None,
        magic: int | None = None,
        comment: str = "frxagents:v1",
    ) -> dict[str, Any]:
        info = self.symbol_info(symbol)
        volume = lots_to_mt5_volume(lots, info)
        body: dict[str, Any] = {
            "symbol": symbol,
            "type": side.upper(),
            "volume": volume,
            "deviation": 20,
            "magic": magic or 0,
            "comment": comment,
            "type_filling": "IOC",
            "type_time": "GTC",
        }
        if sl is not None:
            body["sl"] = sl
        if tp is not None:
            body["tp"] = tp
        return self._request("POST", "/orders", json=body).json()

    def close_position(self, ticket: int, volume: float | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {"deviation": 20}
        if volume is not None:
            body["volume"] = volume
        return self._request("DELETE", f"/positions/{ticket}", json=body).json()
