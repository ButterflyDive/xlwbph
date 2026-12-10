# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
import pytest

from app.storage import SetupDraft, Store


@pytest.mark.asyncio
async def test_store_setup_alert_stats(tmp_path):
    store = Store(str(tmp_path / "test.sqlite"))
    await store.init()
    setup_id = await store.add_setup(
        SetupDraft(
            user_id=1,
            symbol="btcusdt",
            market="futures",
            direction="long",
            timeframe="1h",
            setup_type="retest",
            entry_plan=100.0,
            stop_loss=98.0,
            take_profit=104.0,
            risk_percent=1.0,
            reasoning="breakout retest with volume",
            invalidation="close below level",
            checklist_score=7,
        )
    )
    assert setup_id == 1
    assert await store.close_setup(1, setup_id, 2.0)
    stats = await store.stats(1)
    assert stats["trades"] == 1
    assert stats["wins"] == 1
    assert stats["net_r"] == 2.0

    alert_id = await store.add_alert(1, "BTCUSDT", 100.0, 0.25, "long", "test")
    alerts = await store.active_alerts()
    assert alert_id == 1
    assert alerts[0]["symbol"] == "BTCUSDT"
    await store.trigger_alert(alert_id, 100.1)
    assert await store.active_alerts() == []
