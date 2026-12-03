from types import SimpleNamespace

import httpx
import pytest

from app.core import circuit_breaker
from app.integrations import telegram


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["http_503", "timeout"])
async def test_telegram_breaker_opens_after_three_failures_and_recovers(monkeypatch, failure):
    clock = SimpleNamespace(now=100.0)
    monkeypatch.setattr(circuit_breaker, "time", SimpleNamespace(time=lambda: clock.now))
    breaker = circuit_breaker.CircuitBreaker(error_threesold=3, time=60)
    monkeypatch.setattr(telegram, "circuit_breaker", breaker)

    attempts = []

    def respond(request):
        attempts.append(request)
        if len(attempts) <= 3:
            if failure == "timeout":
                raise httpx.ReadTimeout("Telegram unavailable", request=request)
            return httpx.Response(503)
        return httpx.Response(200)

    client_class = httpx.AsyncClient
    transport = httpx.MockTransport(respond)
    monkeypatch.setattr(telegram.httpx, "AsyncClient", lambda: client_class(transport=transport))
    alert = telegram.Alert("Температура", "Датчик превысил предел", "critical")

    for _ in range(3):
        assert await telegram.send_telegram_alert("test", "1", alert) is False
    assert len(attempts) == 3
    assert breaker.state == "open"

    clock.now += 59
    assert await telegram.send_telegram_alert("test", "1", alert) is False
    assert len(attempts) == 3

    clock.now += 1
    assert await telegram.send_telegram_alert("test", "1", alert) is True
    assert len(attempts) == 4
    assert breaker.state == "closed"
