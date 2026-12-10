# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
from __future__ import annotations

from collections.abc import Awaitable, Callable

import httpx

BINANCE_SPOT_URL = "https://api.binance.com/api/v3/ticker/price"
BINANCE_FUTURES_URL = "https://fapi.binance.com/fapi/v1/ticker/price"
BITGET_FUTURES_URL = "https://api.bitget.com/api/v2/mix/market/ticker"
BITGET_SPOT_URL = "https://api.bitget.com/api/v2/spot/market/tickers"
GATE_FUTURES_URL = "https://api.gateio.ws/api/v4/futures/usdt/tickers"
GATE_SPOT_URL = "https://api.gateio.ws/api/v4/spot/tickers"


def normalize_symbol(symbol: str) -> str:
    clean = symbol.upper().replace("/", "").replace("_", "").replace("-", "")
    if clean.endswith(".P"):
        clean = clean[:-2]
    if not clean.endswith("USDT") and len(clean) <= 5:
        clean = f"{clean}USDT"
    return clean


def gate_pair(symbol: str) -> str:
    clean = normalize_symbol(symbol)
    if clean.endswith("USDT"):
        return f"{clean[:-4]}_USDT"
    return clean


async def _fetch_bitget_futures(client: httpx.AsyncClient, symbol: str) -> float:
    r = await client.get(
        BITGET_FUTURES_URL,
        params={"productType": "USDT-FUTURES", "symbol": normalize_symbol(symbol)},
    )
    r.raise_for_status()
    data = r.json()
    rows = data.get("data") or []
    if not rows:
        raise RuntimeError(f"Bitget futures returned no ticker for {symbol}")
    return float(rows[0]["lastPr"])


async def _fetch_gate_futures(client: httpx.AsyncClient, symbol: str) -> float:
    r = await client.get(GATE_FUTURES_URL, params={"contract": gate_pair(symbol)})
    r.raise_for_status()
    data = r.json()
    if not data:
        raise RuntimeError(f"Gate futures returned no ticker for {symbol}")
    return float(data[0]["last"])


async def _fetch_binance_futures(client: httpx.AsyncClient, symbol: str) -> float:
    r = await client.get(BINANCE_FUTURES_URL, params={"symbol": normalize_symbol(symbol)})
    r.raise_for_status()
    data = r.json()
    return float(data["price"])


async def _fetch_bitget_spot(client: httpx.AsyncClient, symbol: str) -> float:
    r = await client.get(BITGET_SPOT_URL, params={"symbol": normalize_symbol(symbol)})
    r.raise_for_status()
    data = r.json()
    rows = data.get("data") or []
    if not rows:
        raise RuntimeError(f"Bitget spot returned no ticker for {symbol}")
    return float(rows[0]["lastPr"])


async def _fetch_gate_spot(client: httpx.AsyncClient, symbol: str) -> float:
    r = await client.get(GATE_SPOT_URL, params={"currency_pair": gate_pair(symbol)})
    r.raise_for_status()
    data = r.json()
    if not data:
        raise RuntimeError(f"Gate spot returned no ticker for {symbol}")
    return float(data[0]["last"])


async def _fetch_binance_spot(client: httpx.AsyncClient, symbol: str) -> float:
    r = await client.get(BINANCE_SPOT_URL, params={"symbol": normalize_symbol(symbol)})
    r.raise_for_status()
    data = r.json()
    return float(data["price"])


PRICE_SOURCES: tuple[Callable[[httpx.AsyncClient, str], Awaitable[float]], ...] = (
    _fetch_gate_futures,
    _fetch_gate_spot,
    _fetch_bitget_futures,
    _fetch_bitget_spot,
    _fetch_binance_futures,
    _fetch_binance_spot,
)


async def get_price(symbol: str) -> float:
    errors: list[str] = []
    async with httpx.AsyncClient(timeout=10) as client:
        for source in PRICE_SOURCES:
            try:
                return await source(client, symbol)
            except Exception as exc:
                errors.append(f"{source.__name__}: {exc}")
    raise RuntimeError(f"all price sources failed for {symbol}: {'; '.join(errors)}")


def is_near_level(price: float, target: float, tolerance_percent: float) -> bool:
    distance_percent = abs(price - target) / target * 100
    return distance_percent <= tolerance_percent


def distance_percent(price: float, target: float) -> float:
    return abs(price - target) / target * 100
