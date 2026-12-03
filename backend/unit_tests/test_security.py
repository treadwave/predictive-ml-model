from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core import security
from app.core.security import (
    ALGORITHM,
    create_token,
    hash_password,
    identity_from_token,
    throttle_key,
    verify_password,
)


def make_token(**claims):
    now = datetime.now(UTC)
    payload = {"sub": "7", "ver": 0, "iat": now, "exp": now + timedelta(minutes=5)}
    payload.update(claims)
    payload = {key: value for key, value in payload.items() if value is not None}
    return jwt.encode(payload, security.JWT_SECRET, algorithm=ALGORITHM)


def test_hash_is_salted_and_verifiable():
    first = hash_password("correct horse battery")
    second = hash_password("correct horse battery")
    assert first != second
    assert verify_password("correct horse battery", first)
    assert verify_password("correct horse battery", second)


def test_wrong_password_is_rejected():
    assert not verify_password("wrong password!", hash_password("correct horse battery"))


def test_broken_hash_is_rejected_without_exception():
    assert verify_password("anything", "not-a-bcrypt-hash") is False


def test_dummy_hash_never_matches_empty_password():
    assert verify_password("", security.DUMMY_HASH) is False


def test_token_roundtrip():
    assert identity_from_token(create_token(42, 3)) == (42, 3)


def test_token_with_other_secret_is_rejected():
    token = jwt.encode({"sub": "1", "ver": 0, "iat": datetime.now(UTC),
                        "exp": datetime.now(UTC) + timedelta(minutes=5)},
                       "another-secret-another-secret-another", algorithm=ALGORITHM)
    assert identity_from_token(token) is None


def test_tampered_token_is_rejected():
    token = create_token(1)
    assert identity_from_token(token[:-2] + ("AA" if token[-2:] != "AA" else "BB")) is None


def test_expired_token_is_rejected():
    past = datetime.now(UTC) - timedelta(hours=2)
    assert identity_from_token(make_token(iat=past, exp=past + timedelta(minutes=1))) is None


@pytest.mark.parametrize("missing", ["sub", "ver", "iat", "exp"])
def test_token_without_required_claim_is_rejected(missing):
    assert identity_from_token(make_token(**{missing: None})) is None


@pytest.mark.parametrize("ver", [-1, "0", 1.5, True])
def test_token_version_must_be_non_negative_int(ver):
    assert identity_from_token(make_token(ver=ver)) is None


def test_non_numeric_subject_is_rejected():
    assert identity_from_token(make_token(sub="admin")) is None


def test_garbage_is_rejected():
    assert identity_from_token("not.a.token") is None


def test_throttle_key_is_stable_and_separates_kinds():
    assert throttle_key("login", "ivan") == throttle_key("login", "ivan")
    assert throttle_key("login", "ivan") != throttle_key("ip", "ivan")
    assert throttle_key("login", "ivan") != throttle_key("login", "petr")
    assert "ivan" not in throttle_key("login", "ivan")
