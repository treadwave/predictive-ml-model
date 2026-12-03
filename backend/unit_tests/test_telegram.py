import asyncio

import httpx
import pytest

from app.core.circuit_breaker import CircuitBreaker
from app.integrations import telegram
from app.integrations.telegram import Alert, format_message, send_telegram_alert

REAL_ASYNC_CLIENT = httpx.AsyncClient


@pytest.fixture
def breaker(monkeypatch):
    fresh = CircuitBreaker(error_threesold=3, time=60)
    monkeypatch.setattr(telegram, "circuit_breaker", fresh)
    return fresh


@pytest.fixture
def telegram_api(monkeypatch):
    calls = []
    state = {"handler": lambda request: httpx.Response(200, json={"ok": True})}

    def transport_handler(request):
        calls.append(request)
        return state["handler"](request)

    def client_factory(*args, **kwargs):
        return REAL_ASYNC_CLIENT(transport=httpx.MockTransport(transport_handler))

    monkeypatch.setattr(telegram.httpx, "AsyncClient", client_factory)
    state["calls"] = calls
    return state


def send(alert=None):
    return asyncio.run(send_telegram_alert("TOKEN", "CHAT", alert or Alert("t", "m", "warning")))


@pytest.mark.parametrize("severity, emoji", [("info", "ℹ️"), ("warning", "⚠️"), ("critical", "🚨")])
def test_format_message_uses_emoji_by_severity(severity, emoji):
    text = format_message(Alert("Turbofan №81", "RUL 25", severity))
    assert text.startswith(emoji)
    assert "Turbofan №81" in text
    assert "RUL 25" in text


def test_format_message_unknown_severity_falls_back_to_info():
    assert format_message(Alert("t", "m", "unknown")).startswith("ℹ️")


def test_success_returns_true_and_sends_payload(breaker, telegram_api):
    assert send(Alert("Title", "Body", "critical")) is True
    request = telegram_api["calls"][0]
    assert request.url.path == "/botTOKEN/sendMessage"
    body = request.read().decode()
    assert '"chat_id":"CHAT"' in body.replace(" ", "")
    assert breaker.state == "closed"


def test_client_error_returns_false_without_counting(breaker, telegram_api):
    telegram_api["handler"] = lambda request: httpx.Response(400, text="bad request")
    assert send() is False
    assert breaker.errors == 0
    assert breaker.state == "closed"


@pytest.mark.parametrize("status", [500, 503, 429])
def test_server_error_and_429_are_counted(breaker, telegram_api, status):
    telegram_api["handler"] = lambda request: httpx.Response(status, text="error")
    assert send() is False
    assert breaker.errors == 1


def test_transport_error_is_counted(breaker, telegram_api):
    def fail(request):
        raise httpx.ConnectError("no network", request=request)

    telegram_api["handler"] = fail
    assert send() is False
    assert breaker.errors == 1


def test_three_failures_open_breaker_and_stop_requests(breaker, telegram_api):
    telegram_api["handler"] = lambda request: httpx.Response(500, text="error")
    for _ in range(3):
        send()
    assert breaker.state == "open"

    telegram_api["handler"] = lambda request: httpx.Response(200, json={"ok": True})
    sent_before = len(telegram_api["calls"])
    assert send() is False
    assert len(telegram_api["calls"]) == sent_before


def test_failure_in_half_open_reopens(breaker, telegram_api):
    breaker.half_open()
    telegram_api["handler"] = lambda request: httpx.Response(500, text="error")
    assert send() is False
    assert breaker.state == "open"


def test_success_in_half_open_closes(breaker, telegram_api):
    breaker.half_open()
    assert send() is True
    assert breaker.state == "closed"
