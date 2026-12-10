# free signals: https://194-242-56-10.sslip.io/m/gh
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import aiosqlite
import asyncpg

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS setups (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  symbol TEXT NOT NULL,
  market TEXT NOT NULL,
  direction TEXT NOT NULL,
  timeframe TEXT NOT NULL,
  setup_type TEXT NOT NULL,
  entry_plan REAL NOT NULL,
  stop_loss REAL NOT NULL,
  take_profit REAL NOT NULL,
  risk_percent REAL,
  reasoning TEXT NOT NULL,
  invalidation TEXT NOT NULL,
  checklist_score INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'planned',
  result_r REAL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS alerts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  symbol TEXT NOT NULL,
  target_price REAL NOT NULL,
  tolerance_percent REAL NOT NULL,
  direction TEXT NOT NULL,
  note TEXT,
  status TEXT NOT NULL DEFAULT 'active',
  last_price REAL,
  triggered_at TEXT,
  created_at TEXT NOT NULL
);
"""

POSTGRES_SCHEMA = """
CREATE TABLE IF NOT EXISTS setups (
  id SERIAL PRIMARY KEY,
  user_id BIGINT NOT NULL,
  symbol TEXT NOT NULL,
  market TEXT NOT NULL,
  direction TEXT NOT NULL,
  timeframe TEXT NOT NULL,
  setup_type TEXT NOT NULL,
  entry_plan DOUBLE PRECISION NOT NULL,
  stop_loss DOUBLE PRECISION NOT NULL,
  take_profit DOUBLE PRECISION NOT NULL,
  risk_percent DOUBLE PRECISION,
  reasoning TEXT NOT NULL,
  invalidation TEXT NOT NULL,
  checklist_score INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'planned',
  result_r DOUBLE PRECISION,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS alerts (
  id SERIAL PRIMARY KEY,
  user_id BIGINT NOT NULL,
  symbol TEXT NOT NULL,
  target_price DOUBLE PRECISION NOT NULL,
  tolerance_percent DOUBLE PRECISION NOT NULL,
  direction TEXT NOT NULL,
  note TEXT,
  status TEXT NOT NULL DEFAULT 'active',
  last_price DOUBLE PRECISION,
  triggered_at TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_alerts_status_created ON alerts(status, created_at);
CREATE INDEX IF NOT EXISTS idx_setups_user_created ON setups(user_id, created_at DESC);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class SetupDraft:
    user_id: int
    symbol: str
    market: str
    direction: str
    timeframe: str
    setup_type: str
    entry_plan: float
    stop_loss: float
    take_profit: float
    risk_percent: float | None
    reasoning: str
    invalidation: str
    checklist_score: int


class Store:
    def __init__(self, database_path: str = "tradebot.sqlite", database_url: str | None = None):
        self.database_path = database_path
        self.database_url = database_url.strip() if database_url else None
        self.is_postgres = bool(self.database_url)

    async def init(self) -> None:
        if self.is_postgres:
            conn = await asyncpg.connect(self.database_url)
            try:
                await conn.execute(POSTGRES_SCHEMA)
            finally:
                await conn.close()
            return
        async with aiosqlite.connect(self.database_path) as db:
            await db.executescript(SQLITE_SCHEMA)
            await db.commit()

    async def add_setup(self, draft: SetupDraft) -> int:
        ts = now_iso()
        values = (
            draft.user_id,
            draft.symbol.upper(),
            draft.market,
            draft.direction,
            draft.timeframe,
            draft.setup_type,
            draft.entry_plan,
            draft.stop_loss,
            draft.take_profit,
            draft.risk_percent,
            draft.reasoning,
            draft.invalidation,
            draft.checklist_score,
            ts,
            ts,
        )
        if self.is_postgres:
            conn = await asyncpg.connect(self.database_url)
            try:
                setup_id = await conn.fetchval(
                    """
                    INSERT INTO setups (
                      user_id, symbol, market, direction, timeframe, setup_type,
                      entry_plan, stop_loss, take_profit, risk_percent, reasoning,
                      invalidation, checklist_score, created_at, updated_at
                    ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15)
                    RETURNING id
                    """,
                    *values,
                )
            finally:
                await conn.close()
            if setup_id is None:
                raise RuntimeError("failed to create setup")
            return int(setup_id)

        async with aiosqlite.connect(self.database_path) as db:
            cur = await db.execute(
                """
                INSERT INTO setups (
                  user_id, symbol, market, direction, timeframe, setup_type,
                  entry_plan, stop_loss, take_profit, risk_percent, reasoning,
                  invalidation, checklist_score, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                values,
            )
            await db.commit()
            if cur.lastrowid is None:
                raise RuntimeError("failed to create setup")
            return int(cur.lastrowid)

    async def add_alert(
        self,
        user_id: int,
        symbol: str,
        target_price: float,
        tolerance_percent: float,
        direction: str,
        note: str | None,
    ) -> int:
        values = (user_id, symbol.upper(), target_price, tolerance_percent, direction, note, now_iso())
        if self.is_postgres:
            conn = await asyncpg.connect(self.database_url)
            try:
                alert_id = await conn.fetchval(
                    """
                    INSERT INTO alerts (user_id, symbol, target_price, tolerance_percent, direction, note, created_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                    RETURNING id
                    """,
                    *values,
                )
            finally:
                await conn.close()
            if alert_id is None:
                raise RuntimeError("failed to create alert")
            return int(alert_id)

        async with aiosqlite.connect(self.database_path) as db:
            cur = await db.execute(
                """
                INSERT INTO alerts (user_id, symbol, target_price, tolerance_percent, direction, note, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                values,
            )
            await db.commit()
            if cur.lastrowid is None:
                raise RuntimeError("failed to create alert")
            return int(cur.lastrowid)

    async def active_alerts(self) -> list[dict[str, Any]]:
        if self.is_postgres:
            conn = await asyncpg.connect(self.database_url)
            try:
                rows = await conn.fetch("SELECT * FROM alerts WHERE status = 'active' ORDER BY created_at ASC")
                return [dict(r) for r in rows]
            finally:
                await conn.close()
        async with aiosqlite.connect(self.database_path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute("SELECT * FROM alerts WHERE status = 'active' ORDER BY created_at ASC")
            rows = await cur.fetchall()
            return [dict(r) for r in rows]

    async def trigger_alert(self, alert_id: int, last_price: float) -> None:
        if self.is_postgres:
            conn = await asyncpg.connect(self.database_url)
            try:
                await conn.execute(
                    "UPDATE alerts SET status='triggered', last_price=$1, triggered_at=$2 WHERE id=$3",
                    last_price,
                    now_iso(),
                    alert_id,
                )
            finally:
                await conn.close()
            return
        async with aiosqlite.connect(self.database_path) as db:
            await db.execute(
                "UPDATE alerts SET status='triggered', last_price=?, triggered_at=? WHERE id=?",
                (last_price, now_iso(), alert_id),
            )
            await db.commit()

    async def cancel_alert(self, user_id: int, alert_id: int) -> bool:
        if self.is_postgres:
            conn = await asyncpg.connect(self.database_url)
            try:
                result = await conn.execute(
                    "UPDATE alerts SET status='cancelled' WHERE id=$1 AND user_id=$2 AND status='active'",
                    alert_id,
                    user_id,
                )
                return result.endswith(" 1")
            finally:
                await conn.close()
        async with aiosqlite.connect(self.database_path) as db:
            cur = await db.execute(
                "UPDATE alerts SET status='cancelled' WHERE id=? AND user_id=? AND status='active'",
                (alert_id, user_id),
            )
            await db.commit()
            return cur.rowcount > 0

    async def recent_setups(self, user_id: int, limit: int = 5) -> list[dict[str, Any]]:
        if self.is_postgres:
            conn = await asyncpg.connect(self.database_url)
            try:
                rows = await conn.fetch(
                    "SELECT * FROM setups WHERE user_id=$1 ORDER BY created_at DESC LIMIT $2",
                    user_id,
                    limit,
                )
                return [dict(r) for r in rows]
            finally:
                await conn.close()
        async with aiosqlite.connect(self.database_path) as db:
            db.row_factory = aiosqlite.Row
            cur = await db.execute(
                "SELECT * FROM setups WHERE user_id=? ORDER BY created_at DESC LIMIT ?",
                (user_id, limit),
            )
            return [dict(r) for r in await cur.fetchall()]

    async def close_setup(self, user_id: int, setup_id: int, result_r: float) -> bool:
        if self.is_postgres:
            conn = await asyncpg.connect(self.database_url)
            try:
                result = await conn.execute(
                    "UPDATE setups SET status='closed', result_r=$1, updated_at=$2 WHERE id=$3 AND user_id=$4",
                    result_r,
                    now_iso(),
                    setup_id,
                    user_id,
                )
                return result.endswith(" 1")
            finally:
                await conn.close()
        async with aiosqlite.connect(self.database_path) as db:
            cur = await db.execute(
                "UPDATE setups SET status='closed', result_r=?, updated_at=? WHERE id=? AND user_id=?",
                (result_r, now_iso(), setup_id, user_id),
            )
            await db.commit()
            return cur.rowcount > 0

    async def stats(self, user_id: int) -> dict[str, float | int]:
        if self.is_postgres:
            conn = await asyncpg.connect(self.database_url)
            try:
                rows = await conn.fetch(
                    "SELECT result_r FROM setups WHERE user_id=$1 AND status='closed' AND result_r IS NOT NULL",
                    user_id,
                )
                values = [float(r["result_r"]) for r in rows]
            finally:
                await conn.close()
        else:
            async with aiosqlite.connect(self.database_path) as db:
                db.row_factory = aiosqlite.Row
                cur = await db.execute(
                    "SELECT result_r FROM setups WHERE user_id=? AND status='closed' AND result_r IS NOT NULL",
                    (user_id,),
                )
                values = [float(r["result_r"]) for r in await cur.fetchall()]
        wins = [v for v in values if v > 0]
        losses = [v for v in values if v < 0]
        return {
            "trades": len(values),
            "wins": len(wins),
            "losses": len(losses),
            "winrate": (len(wins) / len(values) * 100) if values else 0.0,
            "net_r": sum(values),
            "avg_r": (sum(values) / len(values)) if values else 0.0,
        }
