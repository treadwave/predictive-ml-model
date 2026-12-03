import pytest
from pydantic import ValidationError

from app.schemas.auth import CreateUserIn, LoginIn, ResetPasswordIn, SetActiveIn
from app.schemas.equipment import StatusOut
from app.schemas.predict import PredictIn

GOOD_PASSWORD = "Long password 1!"


def test_login_is_trimmed_and_lowercased():
    assert LoginIn(login="  Ivan.Petrov ", password="x").login == "ivan.petrov"


@pytest.mark.parametrize("login", ["ab", "иван", "ivan petrov", "ivan@mail", "a" * 65])
def test_invalid_logins_are_rejected(login):
    with pytest.raises(ValidationError):
        LoginIn(login=login, password="x")


def test_new_password_must_have_12_characters():
    with pytest.raises(ValidationError):
        CreateUserIn(login="ivan", password="short")
    assert CreateUserIn(login="ivan", password="a" * 12).password == "a" * 12


def test_password_keeps_spaces_and_case():
    assert CreateUserIn(login="ivan", password=" Pass Word 12 ").password == " Pass Word 12 "


def test_password_over_72_bytes_reports_character_limit():
    with pytest.raises(ValidationError) as error:
        ResetPasswordIn(password="я" * 40)
    assert "36" in str(error.value)


def test_extra_fields_are_forbidden():
    with pytest.raises(ValidationError):
        CreateUserIn(login="ivan", password=GOOD_PASSWORD, role="admin")


def test_set_active_is_strict_bool():
    assert SetActiveIn(is_active=False).is_active is False
    with pytest.raises(ValidationError):
        SetActiveIn(is_active="false")


@pytest.mark.parametrize("equipment_id", [0, -1])
def test_predict_requires_positive_id(equipment_id):
    with pytest.raises(ValidationError):
        PredictIn(equipment_id=equipment_id)


@pytest.mark.parametrize("probability", [-0.1, 1.1])
def test_status_probability_between_0_and_1(probability):
    with pytest.raises(ValidationError):
        StatusOut(equipment_id=1, status="normal", current_cycle=1, predicted_rul=100,
                  defect_probability=probability, residual=0)


def test_status_rejects_unknown_status():
    with pytest.raises(ValidationError):
        StatusOut(equipment_id=1, status="broken", current_cycle=1, predicted_rul=100,
                  defect_probability=0, residual=0)
