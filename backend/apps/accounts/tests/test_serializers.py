import pytest
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.tokens import RefreshToken
from django.test import override_settings
from rest_framework.test import APIRequestFactory, force_authenticate
from apps.accounts.models import User, Profile
from apps.accounts.serializers import RegisterSerializer, LoginSerializer, UserTokenBlacklistSerializer
from types import SimpleNamespace

# @pytest.mark.django_db
def get_valid_registration_data(**overrides):
    data = {
        "email": "ali@example.com",
        "password": "StrongPassword123!",
        "confirm_password": "StrongPassword123!",
        "first_name": "Ali",
        "last_name": "Ahmadi",
    }
    data.update(overrides)
    return data


@pytest.mark.django_db
def test_register_serializer_accepts_valid_data():
    serializer = RegisterSerializer(
        data=get_valid_registration_data()
    )

    assert serializer.is_valid(), serializer.errors


@pytest.mark.django_db
def test_register_serializer_rejects_invalid_email():
    serializer = RegisterSerializer(
        data=get_valid_registration_data(email="invalid-email")
    )

    assert not serializer.is_valid()
    assert "email" in serializer.errors


@pytest.mark.django_db
def test_register_serializer_rejects_short_password():
    serializer = RegisterSerializer(
        data=get_valid_registration_data(
            password="Short1!",
            confirm_password="Short1!",
        )
    )

    assert not serializer.is_valid()
    assert "password" in serializer.errors


@pytest.mark.django_db
def test_register_serializer_requires_first_name():
    data = get_valid_registration_data()
    data.pop("first_name")

    serializer = RegisterSerializer(data=data)

    assert not serializer.is_valid()
    assert "first_name" in serializer.errors


@pytest.mark.django_db
def test_register_serializer_rejects_mismatched_passwords():
    serializer = RegisterSerializer(
        data=get_valid_registration_data(
            confirm_password="DifferentPassword123!"
        )
    )

    assert not serializer.is_valid()
    assert "confirm_password" in serializer.errors


@pytest.mark.django_db
def test_register_serializer_removes_confirm_password():
    serializer = RegisterSerializer(
        data=get_valid_registration_data()
    )

    assert serializer.is_valid(), serializer.errors
    assert "confirm_password" not in serializer.validated_data


@pytest.mark.django_db
def test_register_serializer_creates_user():
    data = get_valid_registration_data()

    serializer = RegisterSerializer(data=data)

    assert serializer.is_valid(), serializer.errors

    user = serializer.save()

    assert isinstance(user, User)
    assert user.email == data["email"]
    assert user.first_name == data["first_name"]
    assert user.last_name == data["last_name"]
    assert user.check_password(data["password"])
    assert User.objects.filter(email=data["email"]).exists()


@pytest.mark.django_db
def test_register_serializer_creates_profile_for_user():
    serializer = RegisterSerializer(
        data=get_valid_registration_data()
    )

    assert serializer.is_valid(), serializer.errors

    user = serializer.save()

    assert Profile.objects.filter(user=user).count() == 1


@pytest.mark.django_db
def test_register_serializer_rejects_email_inside_password():
    data = get_valid_registration_data(
        email="ali@example.com",
        password="LongPassword123!ali@example.com",
        confirm_password="LongPassword123!ali@example.com",
    )

    # این تست روی اعتبارسنجی اختصاصی Serializer تمرکز می‌کند؛
    # اعتبارسنج‌های عمومی رمز عبور جنگو را موقتاً غیرفعال می‌کنیم.
    with override_settings(AUTH_PASSWORD_VALIDATORS=[]):
        serializer = RegisterSerializer(data=data)

        assert not serializer.is_valid()
        assert "password" in serializer.errors


@pytest.mark.django_db
class TestLoginSerializer:

    def test_login_success(self, user, caplog):
        with caplog.at_level("INFO"):
            serializer = LoginSerializer(
                data={
                    "email": user.email,
                    "password": "StrongPass123",
                }
            )

            assert serializer.is_valid(), serializer.errors

        assert "Login successful" in caplog.text
        assert str(user.pk) in caplog.text

    def test_login_invalid_credentials(self, user, caplog):
        with caplog.at_level("WARNING"):
            serializer = LoginSerializer(
                data={
                    "email": user.email,
                    "password": "WrongPassword123",
                }
            )

            with pytest.raises(AuthenticationFailed):
                serializer.is_valid()

        assert "Login failed" in caplog.text
        assert "reason=invalid_credentials" in caplog.text


@pytest.mark.django_db
class TestUserTokenBlacklistSerializer:

    def get_request(self, user):
        return SimpleNamespace(user=user)

    def test_logout_success(self, user):
        refresh_token = RefreshToken.for_user(user)

        serializer = UserTokenBlacklistSerializer(
            data={"refresh": str(refresh_token)},
            context={"request": self.get_request(user)},
        )

        assert serializer.is_valid(), serializer.errors

    def test_logout_invalid_refresh_token(self, user, caplog):
        with caplog.at_level("WARNING"):
            serializer = UserTokenBlacklistSerializer(
                data={"refresh": "invalid-token"},
                context={"request": self.get_request(user)},
            )

            assert not serializer.is_valid()

        assert "Logout failed" in caplog.text
        assert "reason=invalid_refresh_token" in caplog.text

    def test_logout_token_user_mismatch(self, user):
        another_user = User.objects.create_user(
            email="another@example.com",
            password="AnotherStrongPass123",
        )

        refresh_token = RefreshToken.for_user(another_user)

        serializer = UserTokenBlacklistSerializer(
            data={"refresh": str(refresh_token)},
            context={"request": self.get_request(user)},
        )

        assert not serializer.is_valid()
        assert "refresh" in serializer.errors
