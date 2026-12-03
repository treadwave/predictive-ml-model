import pytest
from pydantic import ValidationError

from app.schemas.auth import CreateUserIn, LoginIn, SetActiveIn


def test_login_normalization_preserves_password():
    credentials = LoginIn(login="  Engineer.Name  ", password="  Mixed case  ")

    assert credentials.login == "engineer.name"
    assert credentials.password == "  Mixed case  "


def test_creation_enforces_utf8_bcrypt_limit():
    assert CreateUserIn(login="engineer", password="я" * 36).password == "я" * 36

    with pytest.raises(ValidationError, match="Пароль слишком длинный"):
        CreateUserIn(login="engineer", password="я" * 37)


@pytest.mark.parametrize("value", ["false", 0, 1])
def test_account_status_requires_boolean(value):
    with pytest.raises(ValidationError, match="valid boolean"):
        SetActiveIn(is_active=value)
