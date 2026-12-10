# free signals: https://194-242-56-10.sslip.io/m/gh
from __future__ import annotations

import logging
from typing import Final

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

from app.config import Settings, load_settings
from app.price import distance_percent, get_price, is_near_level
from app.storage import SetupDraft, Store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)

ASK_SETUP, ASK_CHECKLIST = range(2)
SETUP_FIELDS: Final[list[str]] = [
    "symbol",
    "market",
    "direction",
    "timeframe",
    "setup_type",
    "entry_plan",
    "stop_loss",
    "take_profit",
    "risk_percent",
    "reasoning",
    "invalidation",
]
CHECKLIST: Final[list[str]] = [
    "Market structure jelas",
    "Level support/resistance valid",
    "Volume mendukung",
    "MA/EMA mendukung atau minimal tidak kontra keras",
    "RR minimal layak",
    "Ada invalidation jelas",
    "Tidak FOMO / revenge trade",
    "Siap menerima loss sesuai risk",
]


def allowed(update: Update, settings: Settings) -> bool:
    if settings.access_mode == "public":
        return True
    if settings.owner_user_id is None:
        return True
    return bool(update.effective_user and update.effective_user.id == settings.owner_user_id)


async def guard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    settings: Settings = context.application.bot_data["settings"]
    if not allowed(update, settings):
        return False
    return True


async def cancel_conversation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.effective_message.reply_text("Input setup dibatalkan.")
    return ConversationHandler.END


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard(update, context):
        return
    settings: Settings = context.application.bot_data["settings"]
    mode_text = "public beta" if settings.access_mode == "public" else "private"
    await update.effective_message.reply_text(
        "Trade Journal Alert Bot aktif.\n\n"
        f"Mode: {mode_text}. Data setup/statistik dipisahkan per Telegram user.\n"
        "Bot ini bukan sinyal buy/sell dan tidak mengeksekusi order.\n\n"
        "Commands:\n"
        "/newsetup - catat setup + checklist\n"
        "/alert BTCUSDT 104200 0.25 long catatan opsional\n"
        "/alerts - lihat alert aktif\n"
        "/cancelalert ID - batalkan alert\n"
        "/recent - setup terakhir\n"
        "/close ID RESULT_R - tutup setup, contoh /close 3 2\n"
        "/stats - statistik closed setup"
    )


async def newsetup(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not await guard(update, context):
        return ConversationHandler.END
    context.user_data["setup_draft"] = {}
    context.user_data["setup_field_index"] = 0
    await update.effective_message.reply_text(
        "Mulai setup baru. Jawab satu per satu.\n\nSymbol? Contoh: BTCUSDT"
    )
    return ASK_SETUP


async def ask_setup_field(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.effective_message.text.strip()
    idx = int(context.user_data.get("setup_field_index", 0))
    field = SETUP_FIELDS[idx]
    context.user_data["setup_draft"][field] = text
    idx += 1
    if idx < len(SETUP_FIELDS):
        context.user_data["setup_field_index"] = idx
        prompts = {
            "market": "Market? Spot/Futures",
            "direction": "Direction? Long/Short",
            "timeframe": "Timeframe? Contoh: 1H / 4H",
            "setup_type": "Setup type? Breakout/Retest/Trend continuation/Range",
            "entry_plan": "Entry plan price?",
            "stop_loss": "Stop loss price?",
            "take_profit": "Take profit price?",
            "risk_percent": "Risk percent? Contoh 1 atau 0.5. Jika tidak ada, ketik 0",
            "reasoning": "Reasoning setup? Jelaskan singkat kenapa setup ini valid.",
            "invalidation": "Invalidation? Kondisi apa yang membuat setup batal?",
        }
        await update.effective_message.reply_text(prompts[SETUP_FIELDS[idx]])
        return ASK_SETUP

    checklist_text = "Checklist. Balas angka item yang valid dipisah koma. Contoh: 1,2,3,5,6,7,8\n\n"
    checklist_text += "\n".join(f"{i+1}. {item}" for i, item in enumerate(CHECKLIST))
    await update.effective_message.reply_text(checklist_text)
    return ASK_CHECKLIST


async def finish_checklist(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    store: Store = context.application.bot_data["store"]
    raw = update.effective_message.text.strip()
    checked = {int(x.strip()) for x in raw.split(",") if x.strip().isdigit()}
    draft = context.user_data["setup_draft"]
    setup = SetupDraft(
        user_id=update.effective_user.id,
        symbol=draft["symbol"],
        market=draft["market"],
        direction=draft["direction"],
        timeframe=draft["timeframe"],
        setup_type=draft["setup_type"],
        entry_plan=float(draft["entry_plan"]),
        stop_loss=float(draft["stop_loss"]),
        take_profit=float(draft["take_profit"]),
        risk_percent=float(draft["risk_percent"]) if float(draft["risk_percent"]) > 0 else None,
        reasoning=draft["reasoning"],
        invalidation=draft["invalidation"],
        checklist_score=len(checked),
    )
    setup_id = await store.add_setup(setup)
    verdict = "Layak dipantau" if len(checked) >= 6 else "Belum layak entry, simpan sebagai watchlist"
    await update.effective_message.reply_text(
        f"Setup tersimpan #{setup_id}.\nChecklist: {len(checked)}/8\nVerdict: {verdict}"
    )
    return ConversationHandler.END


async def set_alert(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard(update, context):
        return
    if len(context.args) < 4:
        await update.effective_message.reply_text(
            "Format: /alert SYMBOL TARGET TOLERANCE_PERCENT DIRECTION note opsional\n"
            "Contoh: /alert BTCUSDT 104200 0.25 long retest area"
        )
        return
    symbol, target, tolerance, direction, *note = context.args
    store: Store = context.application.bot_data["store"]
    alert_id = await store.add_alert(
        update.effective_user.id,
        symbol,
        float(target),
        float(tolerance),
        direction.lower(),
        " ".join(note) if note else None,
    )
    await update.effective_message.reply_text(
        f"Alert #{alert_id} aktif: {symbol.upper()} dekat {float(target):g} toleransi {float(tolerance):g}%"
    )


async def list_alerts(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard(update, context):
        return
    store: Store = context.application.bot_data["store"]
    rows = [r for r in await store.active_alerts() if r["user_id"] == update.effective_user.id]
    if not rows:
        await update.effective_message.reply_text("Tidak ada alert aktif.")
        return
    msg = "Alert aktif:\n" + "\n".join(
        f"#{r['id']} {r['symbol']} target {r['target_price']:g} tol {r['tolerance_percent']:g}% {r['direction']}"
        for r in rows
    )
    await update.effective_message.reply_text(msg)


async def cancel_alert(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard(update, context):
        return
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("Format: /cancelalert ID")
        return
    store: Store = context.application.bot_data["store"]
    ok = await store.cancel_alert(update.effective_user.id, int(context.args[0]))
    await update.effective_message.reply_text("Alert dibatalkan." if ok else "Alert tidak ditemukan/aktif.")


async def recent(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard(update, context):
        return
    store: Store = context.application.bot_data["store"]
    rows = await store.recent_setups(update.effective_user.id)
    if not rows:
        await update.effective_message.reply_text("Belum ada setup.")
        return
    await update.effective_message.reply_text(
        "Setup terakhir:\n"
        + "\n".join(
            f"#{r['id']} {r['symbol']} {r['direction']} {r['timeframe']} status={r['status']} score={r['checklist_score']}/8"
            for r in rows
        )
    )


async def close(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard(update, context):
        return
    if len(context.args) != 2:
        await update.effective_message.reply_text("Format: /close SETUP_ID RESULT_R, contoh /close 3 2")
        return
    store: Store = context.application.bot_data["store"]
    ok = await store.close_setup(update.effective_user.id, int(context.args[0]), float(context.args[1]))
    await update.effective_message.reply_text("Setup ditutup." if ok else "Setup tidak ditemukan.")


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await guard(update, context):
        return
    store: Store = context.application.bot_data["store"]
    s = await store.stats(update.effective_user.id)
    await update.effective_message.reply_text(
        f"Stats closed setup:\nTrades: {s['trades']}\nWin: {s['wins']}\nLoss: {s['losses']}\n"
        f"Winrate: {s['winrate']:.2f}%\nNet R: {s['net_r']:.2f}R\nAvg R: {s['avg_r']:.2f}R"
    )


async def poll_alerts(context: ContextTypes.DEFAULT_TYPE) -> None:
    store: Store = context.application.bot_data["store"]
    for alert in await store.active_alerts():
        try:
            price = await get_price(alert["symbol"])
        except Exception as exc:
            log.warning("price fetch failed for %s: %s", alert["symbol"], exc)
            continue
        if is_near_level(price, float(alert["target_price"]), float(alert["tolerance_percent"])):
            dist = distance_percent(price, float(alert["target_price"]))
            try:
                await context.bot.send_message(
                    chat_id=int(alert["user_id"]),
                    text=(
                        f"{alert['symbol']} dekat area entry.\n"
                        f"Current: {price:g}\nTarget: {alert['target_price']:g}\nDistance: {dist:.3f}%\n\n"
                        "Checklist dulu sebelum entry. Bot ini bukan sinyal buy/sell."
                    ),
                )
            except Exception as exc:
                log.warning("alert send failed for #%s %s: %s", alert["id"], alert["symbol"], exc)
                continue
            await store.trigger_alert(int(alert["id"]), price)


async def post_init(app: Application) -> None:
    store: Store = app.bot_data["store"]
    await store.init()
    backend = "postgres" if store.is_postgres else "sqlite"
    log.info("storage backend initialized: %s", backend)


def build_app(settings: Settings) -> Application:
    store = Store(settings.database_path, settings.database_url)
    app = Application.builder().token(settings.bot_token).post_init(post_init).build()
    app.bot_data["settings"] = settings
    app.bot_data["store"] = store
    conv = ConversationHandler(
        entry_points=[CommandHandler("newsetup", newsetup)],
        states={
            ASK_SETUP: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_setup_field)],
            ASK_CHECKLIST: [MessageHandler(filters.TEXT & ~filters.COMMAND, finish_checklist)],
        },
        fallbacks=[CommandHandler("cancel", cancel_conversation)],
    )
    app.add_handler(CommandHandler("start", start))
    app.add_handler(conv)
    app.add_handler(CommandHandler("alert", set_alert))
    app.add_handler(CommandHandler("alerts", list_alerts))
    app.add_handler(CommandHandler("cancelalert", cancel_alert))
    app.add_handler(CommandHandler("recent", recent))
    app.add_handler(CommandHandler("close", close))
    app.add_handler(CommandHandler("stats", stats))
    app.job_queue.run_repeating(poll_alerts, interval=settings.alert_poll_seconds, first=5)
    return app


def main() -> None:
    settings = load_settings()
    app = build_app(settings)
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
