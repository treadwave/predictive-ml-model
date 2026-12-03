from types import SimpleNamespace

import pytest

from app.core import circuit_breaker as module
from app.core.circuit_breaker import CircuitBreaker


@pytest.fixture
def clock(monkeypatch):
    now = SimpleNamespace(value=1000.0)
    monkeypatch.setattr(module, "time", SimpleNamespace(time=lambda: now.value))
    return now


def test_new_breaker_is_closed_and_allows_requests():
    breaker = CircuitBreaker(error_threesold=3, time=60)
    assert breaker.state == "closed"
    assert breaker.allow_request() is True


def test_errors_below_threshold_keep_it_closed(clock):
    breaker = CircuitBreaker(error_threesold=3, time=60)
    breaker.errors_counter()
    breaker.errors_counter()
    assert breaker.state == "closed"
    assert breaker.errors == 2
    assert breaker.allow_request() is True


def test_threshold_opens_and_blocks_requests(clock):
    breaker = CircuitBreaker(error_threesold=3, time=60)
    for _ in range(3):
        breaker.errors_counter()
    assert breaker.state == "open"
    assert breaker.errors == 0
    assert breaker.allow_request() is False


def test_still_open_before_timeout(clock):
    breaker = CircuitBreaker(error_threesold=3, time=60)
    for _ in range(3):
        breaker.errors_counter()
    clock.value += 59
    assert breaker.allow_request() is False
    assert breaker.state == "open"


def test_half_open_after_timeout(clock):
    breaker = CircuitBreaker(error_threesold=3, time=60)
    for _ in range(3):
        breaker.errors_counter()
    clock.value += 60
    assert breaker.allow_request() is True
    assert breaker.state == "half-open"


def test_failure_in_half_open_opens_again(clock):
    breaker = CircuitBreaker(error_threesold=3, time=60)
    breaker.half_open()
    breaker.check_half_open()
    assert breaker.state == "open"


def test_check_half_open_does_nothing_when_closed():
    breaker = CircuitBreaker(error_threesold=3, time=60)
    breaker.check_half_open()
    assert breaker.state == "closed"


def test_set_closed_resets_errors(clock):
    breaker = CircuitBreaker(error_threesold=3, time=60)
    breaker.errors_counter()
    breaker.half_open()
    breaker.set_closed()
    assert breaker.state == "closed"
    assert breaker.errors == 0


def test_reset_closes_open_breaker(clock):
    breaker = CircuitBreaker(error_threesold=1, time=60)
    breaker.errors_counter()
    breaker.reset()
    assert breaker.state == "closed"
    assert breaker.allow_request() is True


def test_global_breaker_matches_readme():
    assert module.circuit_breaker.error_threesold == 3
    assert module.circuit_breaker.time_to_wait == 60
