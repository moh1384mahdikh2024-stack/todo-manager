import pytest

from apps.accounts.models import User, Profile
from apps.accounts.services import RegisterUser


@pytest.mark.django_db
def test_register_user_successfully():
    validated_data = {
        "email": "ali@example.com",
        "password": "StrongPassword123!",
        "first_name": "Ali",
        "last_name": "Ahmadi",
    }

    user = RegisterUser.register(
        validated_data=validated_data.copy()
    )

    assert isinstance(user, User)
    assert user.email == "ali@example.com"
    assert user.first_name == "Ali"
    assert user.last_name == "Ahmadi"
    assert user.check_password("StrongPassword123!")
    assert User.objects.filter(email="ali@example.com").exists()


@pytest.mark.django_db
def test_register_user_password_is_hashed():
    password = "StrongPassword123!"

    user = RegisterUser.register(
        validated_data={
            "email": "ali@example.com",
            "password": password,
            "first_name": "Ali",
        }
    )

    assert user.password != password
    assert user.check_password(password)


@pytest.mark.django_db
def test_register_user_creates_profile():
    user = RegisterUser.register(
        validated_data={
            "email": "ali@example.com",
            "password": "StrongPassword123!",
            "first_name": "Ali",
        }
    )

    assert Profile.objects.filter(user=user).exists()
    assert Profile.objects.filter(user=user).count() == 1


@pytest.mark.django_db
def test_register_user_returns_created_user():
    user = RegisterUser.register(
        validated_data={
            "email": "ali@example.com",
            "password": "StrongPassword123!",
            "first_name": "Ali",
        }
    )

    saved_user = User.objects.get(email="ali@example.com")

    assert user.pk == saved_user.pk


@pytest.mark.django_db
def test_register_user_does_not_leave_partial_data_on_failure():
    initial_count = User.objects.count()

    with pytest.raises(Exception):
        RegisterUser.register(
            validated_data={
                "email": "ali@example.com",
                "password": "StrongPassword123!",
                "invalid_field": "invalid",
            }
        )

    assert User.objects.count() == initial_count
