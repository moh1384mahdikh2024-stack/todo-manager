import pytest
from django.core.exceptions import ValidationError

from apps.accounts.validators import validate_timezone,StrongPasswordValidator

def test_password_has_uppercases():
    with pytest.raises(ValidationError):
        StrongPasswordValidator().validate("mahdi1384")

def test_password_has_numbers():
    with pytest.raises(ValidationError):
        StrongPasswordValidator().validate("sdfsdfADFGHsddfgd")

def test_password_has_special_characters():
    with pytest.raises(ValidationError):
        StrongPasswordValidator().validate("Test2026test")

def test_password_validate_correct():

     assert StrongPasswordValidator().validate("StrongPassword1234!") is None

def test_timezone_validate():
    with pytest.raises(ValidationError):
        validate_timezone("test")
    assert validate_timezone("Asia/Tehran") is None