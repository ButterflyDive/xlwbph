# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    bot_token: str
    database_path: str = "tradebot.sqlite"
    database_url: str | None = None
    alert_poll_seconds: int = 45
    owner_user_id: int | None = None
    access_mode: str = "owner"


def load_settings() -> Settings:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN env var is required")
    owner_raw = os.getenv("OWNER_USER_ID", "").strip()
    access_mode = os.getenv("ACCESS_MODE", "owner").strip().lower() or "owner"
    if access_mode not in {"owner", "public"}:
        raise RuntimeError("ACCESS_MODE must be either 'owner' or 'public'")
    return Settings(
        bot_token=token,
        database_path=os.getenv("DATABASE_PATH", "tradebot.sqlite").strip() or "tradebot.sqlite",
        database_url=os.getenv("DATABASE_URL", "").strip() or None,
        alert_poll_seconds=max(15, int(os.getenv("ALERT_POLL_SECONDS", "45"))),
        owner_user_id=int(owner_raw) if owner_raw else None,
        access_mode=access_mode,
    )
