import pytest
import logging
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
from apps.accounts.models import User
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken


@pytest.mark.django_db
def test_register_view_success(api_client):
    response = api_client.post(
        "/api/v1/auth/register/",
        data={
            "email": "ali@example.com",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "first_name": "Ali",
            "last_name": "Ahmadi",
        },
        format="json",
    )

    assert response.status_code == status.HTTP_201_CREATED

    assert User.objects.filter(
        email="ali@example.com"
    ).exists()


@pytest.mark.django_db
def test_register_view_rejects_invalid_email(api_client):
    response = api_client.post(
        "/api/v1/auth/register/",
        data={
            "email": "invalid-email",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "first_name": "Ali",
        },
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "email" in response.data


@pytest.mark.django_db
def test_register_view_rejects_duplicate_email(api_client):
    User.objects.create_user(
        email="ali@example.com",
        password="ExistingPassword123!",
    )

    response = api_client.post(
        "/api/v1/auth/register/",
        data={
            "email": "ali@example.com",
            "password": "StrongPassword123!",
            "confirm_password": "StrongPassword123!",
            "first_name": "Ali",
        },
        format="json",
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "email" in response.data

    assert User.objects.filter(email="ali@example.com").count() == 1


LOGIN_URL = "/api/v1/auth/login/"
LOGOUT_URL = "/api/v1/auth/logout/"


@pytest.mark.django_db
class TestLoginView:

    def test_login_success(self, user, caplog):
        client = APIClient()

        with caplog.at_level(logging.INFO):
            response = client.post(
                LOGIN_URL,
                {
                    "email": user.email,
                    "password": "StrongPass123",
                },
                format="json",
            )

        assert response.status_code == status.HTTP_200_OK
        assert "access" in response.data
        assert "refresh" in response.data

        assert "Login successful" in caplog.text
        assert str(user.pk) in caplog.text

    def test_login_invalid_credentials(self, user, caplog):
        client = APIClient()

        with caplog.at_level(logging.WARNING):
            response = client.post(
                LOGIN_URL,
                {
                    "email": user.email,
                    "password": "WrongPassword123",
                },
                format="json",
            )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

        assert "Login failed" in caplog.text
        assert "reason=invalid_credentials" in caplog.text


@pytest.mark.django_db
class TestLogoutView:

    def test_logout_success(self, user, caplog):
        client = APIClient()
        client.force_authenticate(user=user)

        refresh_token = RefreshToken.for_user(user)

        with caplog.at_level(logging.INFO):
            response = client.post(
                LOGOUT_URL,
                {"refresh": str(refresh_token)},
                format="json",
            )

        assert response.status_code == status.HTTP_200_OK

        assert "Logout successful" in caplog.text
        assert str(user.pk) in caplog.text

        # Verify that the refresh token was blacklisted.
        assert BlacklistedToken.objects.filter(
            token__jti=refresh_token["jti"],
        ).exists()

    def test_logout_invalid_refresh_token(self, user, caplog):
        client = APIClient()
        client.force_authenticate(user=user)

        with caplog.at_level(logging.WARNING):
            response = client.post(
                LOGOUT_URL,
                {"refresh": "invalid-token"},
                format="json",
            )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

        assert "Logout failed" in caplog.text
        assert "reason=invalid_refresh_token" in caplog.text
        assert "status_code=400" in caplog.text

    def test_logout_token_user_mismatch(self, user, caplog):
        client = APIClient()
        client.force_authenticate(user=user)

        another_user = User.objects.create_user(
            email="another@example.com",
            password="AnotherStrongPass123",
        )

        refresh_token = RefreshToken.for_user(another_user)

        with caplog.at_level(logging.WARNING):
            response = client.post(
                LOGOUT_URL,
                {"refresh": str(refresh_token)},
                format="json",
            )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

        assert "Logout failed" in caplog.text
        assert "reason=token_user_mismatch" in caplog.text
        assert "status_code=400" in caplog.text

    def test_logout_unauthenticated(self):
        client = APIClient()

        response = client.post(
            LOGOUT_URL,
            {"refresh": "some-refresh-token"},
            format="json",
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
