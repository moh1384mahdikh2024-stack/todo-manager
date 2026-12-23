import logging
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly, IsAdminUser
from rest_framework.exceptions import APIException, NotFound
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.views import TokenBlacklistView, TokenObtainPairView
from django.db import transaction
from drf_spectacular.utils import extend_schema, OpenApiResponse

from apps.accounts import serializers
from apps.accounts.models import User, Profile
from apps.accounts.serializers import (
    RegisterSerializer,
    LoginSerializer,
    UserTokenBlacklistSerializer,
    ProfileSerializer,
    VerificationCodeSerializer,
    ChangePasswordSerializer,
    ResetPasswordEmailSerializer,
    ResetPasswordTokenSerializer,
    DetailResponseSerializer,
    TokenPairResponseSerializer,
    EmailVerificationResponseSerializer,
    RegisterResponseSerializer,
)
from apps.accounts.selectors import ProfileSelector
from apps.accounts.services.user_services import UserService
from apps.accounts.services.email_verification_services import EmailVerificationService
from apps.accounts.services.reset_password_services import ResetPasswordTokenService
from apps.common.permissions import IsOwner

logger = logging.getLogger(__name__)


# Create your views here.

class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    @extend_schema(
        operation_id="register",
        tags=["Authentication"],
        summary="Register a new user",
        description="Creates a new user account.",
        request=RegisterSerializer,
        responses={
            201: RegisterResponseSerializer,
            400: OpenApiResponse(
                description="Invalid registration data."
            ),
        },
        auth=[],
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer

    @extend_schema(
        operation_id="login",
        tags=["Authentication"],
        summary="User login",
        description="Authenticates a user using email and password.",
        request=LoginSerializer,
        responses={
            200: TokenPairResponseSerializer,
            401: OpenApiResponse(
                description="Invalid email or password."
            ),
        },
        auth=[],
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class LogoutView(TokenBlacklistView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = UserTokenBlacklistSerializer

    @extend_schema(
        operation_id="logout",
        tags=["Authentication"],
        summary="User logout",
        description="Blacklists the provided refresh token.",
        request=UserTokenBlacklistSerializer,
        responses={
            200: OpenApiResponse(
                description="Refresh token blacklisted successfully."
            ),
        },
    )
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)

        logger.info(
            "Logout successful",
            extra={
                "event": "logout_successful",
                "user_id": str(request.user.pk),
            }
        )

        return response


class ProfileRetrieveUpdateView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    permission_classes = [IsOwner]

    def get_object(self):
        profile = ProfileSelector.get_user_profile(user_id=self.request.user.id)

        if profile is None:
            logger.warning(
                "Profile not found",
                extra={
                    "event": "profile_not_found",
                    "user_id": str(self.request.user.pk),
                    "reason": "Profile not found",
                }
            )
            raise NotFound("Profile not found")
        self.check_object_permissions(self.request, profile)

        return profile

    def perform_update(self, serializer):
        serializer.save()

        transaction.on_commit(
            lambda: UserService.invalidate_profile_cache(user_id=self.request.user.pk)
        )


class VerifyEmailRequestView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="request_email_verification",
        tags=["Authentication"],
        summary="Request email verification code",
        description=(
                "Sends an email verification code to the authenticated user. "
                "No request body is required."
        ),
        request=None,
        responses={
            202: DetailResponseSerializer,
            400: DetailResponseSerializer,
            429: DetailResponseSerializer,
        },
    )
    def post(self, request, *args, **kwargs):
        try:
            EmailVerificationService.request_verification_code(user=request.user)
        except EmailVerificationService.EmailVerificationError as exc:
            response_status = (status.HTTP_429_TOO_MANY_REQUESTS
                               if isinstance(exc, EmailVerificationService.VerificationCooldownActive)
                               else status.HTTP_400_BAD_REQUEST)
            return Response({"detail": str(exc)}, status=response_status)

        return Response({"detail": "Verification code sent successfully."}, status=status.HTTP_202_ACCEPTED)


class EmailVerificationConfirmView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = VerificationCodeSerializer

    @extend_schema(
        operation_id="confirm_email_verification",
        tags=["Authentication"],
        summary="Confirm email verification",
        description="Verifies the authenticated user's email using the verification code.",
        request=VerificationCodeSerializer,
        responses={
            200: EmailVerificationResponseSerializer,
            400: DetailResponseSerializer,
            408: DetailResponseSerializer,
        },
    )
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = EmailVerificationService.verify_code(user=request.user, code=serializer.validated_data["code"])
        except EmailVerificationService.EmailVerificationError as exc:
            response_status = (
                status.HTTP_408_REQUEST_TIMEOUT
                if isinstance(exc, EmailVerificationService.VerificationCodeExpired)
                else status.HTTP_400_BAD_REQUEST
            )
            return Response(
                {"detail": str(exc)},
                status=response_status,
            )
        serializer = ProfileSerializer(user)
        return Response(
            {"detail": "Email verified successfully.", "profile": serializer.data},
            status=status.HTTP_200_OK,
        )


class ChangePasswordView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ChangePasswordSerializer

    @extend_schema(
        operation_id="change_password",
        tags=["Authentication"],
        summary="Change password",
        description="Changes the authenticated user's password.",
        request=ChangePasswordSerializer,
        responses={
            200: DetailResponseSerializer,
            400: OpenApiResponse(
                description="Invalid password or password confirmation."
            ),
        },
    )
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        UserService.change_password(
            user=request.user,
            current_password=serializer.validated_data["current_password"],
            new_password=serializer.validated_data["new_password"],
        )

        return Response({"detail": "Password changed successfully."}, status=status.HTTP_200_OK)


class ResetPasswordRequestView(generics.GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = ResetPasswordEmailSerializer

    @extend_schema(
        operation_id="request_password_reset",
        tags=["Authentication"],
        summary="Request password reset",
        description=(
                "Requests a password reset link. "
                "The response does not reveal whether the email belongs to an account."
        ),
        request=ResetPasswordEmailSerializer,
        responses={
            202: DetailResponseSerializer,
        },
        auth=[],
    )
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        ResetPasswordTokenService.request(serializer.validated_data["email"])
        return Response(
            {
                "detail": (
                    "If an account exists with this email, "
                    "a password reset link will be sent."
                )
            },
            status=status.HTTP_202_ACCEPTED
        )


class ResetPasswordConfirmView(generics.GenericAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = ResetPasswordTokenSerializer

    @extend_schema(
        operation_id="confirm_password_reset",
        tags=["Authentication"],
        summary="Confirm password reset",
        description="Resets the user's password using the reset token and UID.",
        request=ResetPasswordTokenSerializer,
        responses={
            200: DetailResponseSerializer,
            400: OpenApiResponse(
                description="Invalid reset token or password."
            ),
        },
        auth=[],
    )
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        ResetPasswordTokenService.confirm(
            serializer.validated_data["uid"],
            serializer.validated_data["token"],
            serializer.validated_data["new_password"],
        )

        return Response(
            {"detail": "Password reset successfully."}, status=status.HTTP_200_OK
        )

class UserDestroyView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = serializers.UserBriefSerializer

    def get_object(self):
        return self.request.user

    @extend_schema(
        operation_id="delete_user_account",
        summary="Delete user account",
        description="Deletes the authenticated user's account.",
        request=None,
        responses={
            204: OpenApiResponse(
                description="User account deleted successfully."
            ),
        },
    )
    def delete(self, request, *args, **kwargs):
        return super().delete(request, *args, **kwargs)

    def perform_destroy(self, instance) -> None:
        user_id = instance.pk
        user_email = instance.email

        instance.delete()

        transaction.on_commit(
            lambda : logger.info(
                "User account deleted successfully.",
                extra={
                    "event":"delete_user_succeeded",
                    "user_id":user_id,
                    "user_email":user_email,
                }
            )
        )