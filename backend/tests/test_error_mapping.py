"""Tests for _map_broker_error: verify broker SDK exceptions map to correct HTTP status codes."""
import pytest
from unittest.mock import MagicMock

from fastapi import HTTPException


def test_alpaca_403_maps_to_400():
    """APIError with status_code=403 returns HTTP 400."""
    from services.portfolio import _map_broker_error
    from alpaca.common.exceptions import APIError

    err = MagicMock(spec=APIError)
    err.status_code = 403
    # Make isinstance check work — patch the class
    result = _map_broker_error(err)
    # _map_broker_error returns an HTTPException, not raises
    assert isinstance(result, HTTPException)
    assert result.status_code == 400


def test_alpaca_422_maps_to_400():
    """APIError with status_code=422 returns HTTP 400."""
    from services.portfolio import _map_broker_error
    from alpaca.common.exceptions import APIError

    err = MagicMock(spec=APIError)
    err.status_code = 422
    result = _map_broker_error(err)
    assert isinstance(result, HTTPException)
    assert result.status_code == 400


def test_alpaca_500_maps_to_503():
    """APIError with status_code=500 returns HTTP 503."""
    from services.portfolio import _map_broker_error
    from alpaca.common.exceptions import APIError

    err = MagicMock(spec=APIError)
    err.status_code = 500
    result = _map_broker_error(err)
    assert isinstance(result, HTTPException)
    assert result.status_code == 503


def test_binance_minus2010_maps_to_400():
    """BinanceAPIException with code=-2010 (insufficient balance) returns HTTP 400."""
    from services.portfolio import _map_broker_error
    from binance.exceptions import BinanceAPIException

    err = MagicMock(spec=BinanceAPIException)
    err.code = -2010
    err.message = "Account has insufficient balance"
    result = _map_broker_error(err)
    assert isinstance(result, HTTPException)
    assert result.status_code == 400


def test_binance_minus1121_maps_to_400():
    """BinanceAPIException with code=-1121 (invalid symbol) returns HTTP 400."""
    from services.portfolio import _map_broker_error
    from binance.exceptions import BinanceAPIException

    err = MagicMock(spec=BinanceAPIException)
    err.code = -1121
    err.message = "Invalid symbol"
    result = _map_broker_error(err)
    assert isinstance(result, HTTPException)
    assert result.status_code == 400


def test_binance_minus1013_maps_to_400():
    """BinanceAPIException with code=-1013 (filter failure) returns HTTP 400."""
    from services.portfolio import _map_broker_error
    from binance.exceptions import BinanceAPIException

    err = MagicMock(spec=BinanceAPIException)
    err.code = -1013
    err.message = "Filter failure"
    result = _map_broker_error(err)
    assert isinstance(result, HTTPException)
    assert result.status_code == 400


def test_binance_minus1021_maps_to_503():
    """BinanceAPIException with code=-1021 (timestamp out of recv window) returns HTTP 503."""
    from services.portfolio import _map_broker_error
    from binance.exceptions import BinanceAPIException

    err = MagicMock(spec=BinanceAPIException)
    err.code = -1021
    err.message = "Timestamp for this request is outside of the recvWindow"
    result = _map_broker_error(err)
    assert isinstance(result, HTTPException)
    assert result.status_code == 503


def test_unknown_exception_maps_to_503():
    """Unknown exception falls back to HTTP 503."""
    from services.portfolio import _map_broker_error

    err = RuntimeError("Unknown broker error")
    result = _map_broker_error(err)
    assert isinstance(result, HTTPException)
    assert result.status_code == 503


def test_error_detail_does_not_leak_stack_trace():
    """T-09-05: Error detail must be a string, not a raw exception with stack trace."""
    from services.portfolio import _map_broker_error
    from alpaca.common.exceptions import APIError

    err = MagicMock(spec=APIError)
    err.status_code = 500
    result = _map_broker_error(err)
    # detail should be a string, not an exception object
    assert isinstance(result.detail, str)
