from django.urls import path

from rest_framework_simplejwt.views import (
    TokenRefreshView,
)
from .views import (
    RegisterView, LoginView, LogoutView, ProfileRetrieveUpdateView,
    VerifyEmailRequestView, EmailVerificationConfirmView, ChangePasswordView,
    ResetPasswordRequestView, ResetPasswordConfirmView, UserDestroyView,
)

app_name = "accounts"

urlpatterns = [
    path(
        "login/",
        LoginView.as_view(),
        name="token_obtain_pair",
    ),
    path(
        "token/refresh/",
        TokenRefreshView.as_view(),
        name="token_refresh",
    ),
    path(
        "logout/",
        LogoutView.as_view(),
        name="logout",
    ),
    path(
        "register/",
        RegisterView.as_view(),
        name="register",
    ),
    path(
        "profile/",
        ProfileRetrieveUpdateView.as_view(),
        name="profile"
    ),
    path(
        "email/verification/request/",
        VerifyEmailRequestView.as_view(),
        name="verification_request"
    ),
    path(
        "email/verification/confirm/",
        EmailVerificationConfirmView.as_view(),
        name="verification_confirm"
    ),
    path(
        "password/change/",
        ChangePasswordView.as_view(),
        name="change_password"
    ),
    path(
        "password/reset/request/",
        ResetPasswordRequestView.as_view(),
        name="reset_password_request"
    ),
    path(
        "password/reset/confirm/",
        ResetPasswordConfirmView.as_view(),
        name="reset_password_confirm"
    ),
    path(
        "user/delete/",
        UserDestroyView.as_view(),
        name="delete-user"
    )
]
