import pytest
from main import _validate_trading_config

_LIVE_KEYS = ["ALPACA_API_KEY", "ALPACA_API_SECRET", "BINANCE_API_KEY", "BINANCE_API_SECRET"]


def _set_all_live_keys(monkeypatch):
    for k in _LIVE_KEYS:
        monkeypatch.setenv(k, "test_value")


def test_paper_mode_no_keys_passes(monkeypatch):
    monkeypatch.delenv("TRADING_MODE", raising=False)
    for k in _LIVE_KEYS:
        monkeypatch.delenv(k, raising=False)
    _validate_trading_config()  # must not raise


def test_paper_mode_explicit_passes(monkeypatch):
    monkeypatch.setenv("TRADING_MODE", "paper")
    _validate_trading_config()  # must not raise


def test_live_mode_all_keys_passes(monkeypatch):
    monkeypatch.setenv("TRADING_MODE", "live")
    _set_all_live_keys(monkeypatch)
    _validate_trading_config()  # must not raise


def test_live_mode_missing_alpaca_key_raises(monkeypatch):
    monkeypatch.setenv("TRADING_MODE", "live")
    _set_all_live_keys(monkeypatch)
    monkeypatch.delenv("ALPACA_API_KEY")
    with pytest.raises(ValueError, match="ALPACA_API_KEY"):
        _validate_trading_config()


def test_live_mode_missing_binance_secret_raises(monkeypatch):
    monkeypatch.setenv("TRADING_MODE", "live")
    _set_all_live_keys(monkeypatch)
    monkeypatch.delenv("BINANCE_API_SECRET")
    with pytest.raises(ValueError, match="BINANCE_API_SECRET"):
        _validate_trading_config()


def test_invalid_mode_raises(monkeypatch):
    monkeypatch.setenv("TRADING_MODE", "staging")
    with pytest.raises(ValueError, match="must be"):
        _validate_trading_config()
