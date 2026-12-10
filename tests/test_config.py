import pytest

from app.config import load_settings


def test_access_mode_public(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "123:test")
    monkeypatch.setenv("ACCESS_MODE", "public")
    monkeypatch.setenv("OWNER_USER_ID", "12345")

    settings = load_settings()

    assert settings.access_mode == "public"
    assert settings.owner_user_id == 12345


def test_invalid_access_mode(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "123:test")
    monkeypatch.setenv("ACCESS_MODE", "friends")

    with pytest.raises(RuntimeError, match="ACCESS_MODE"):
        load_settings()
