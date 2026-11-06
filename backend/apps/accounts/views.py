import logging
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly, IsAdminUser
from rest_framework.exceptions import APIException, NotFound
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.views import TokenBlacklistView, TokenObtainPairView
from django.db import transaction

from apps.accounts.models import User, Profile
from apps.accounts.serializers import (RegisterSerializer, LoginSerializer, UserTokenBlacklistSerializer,
                                       ProfileSerializer, VerificationCodeSerializer)
from apps.accounts.selectors import ProfileSelector
from apps.accounts.services import UserService, EmailService
from apps.common.permissions import IsOwner

logger = logging.getLogger(__name__)


# Create your views here.

class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer


class LogoutView(TokenBlacklistView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = UserTokenBlacklistSerializer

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

    def post(self, request, *args, **kwargs):
        try:
            EmailService.request_verification_code(user=request.user)
        except EmailService.EmailVerificationError as exc:
            response_status = (status.HTTP_429_TOO_MANY_REQUESTS
                               if isinstance(exc, EmailService.VerificationCooldownActive)
                               else status.HTTP_400_BAD_REQUEST)
            return Response({"detail": str(exc)}, status=response_status)

        return Response({"detail": "Verification code sent successfully."}, status=status.HTTP_202_ACCEPTED)


class EmailVerificationConfirmView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        serializer = VerificationCodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user = EmailService.verify_code(user=request.user, code=serializer.validated_data["code"])
        except EmailService.EmailVerificationError as exc:
            response_status = (
                status.HTTP_408_REQUEST_TIMEOUT
                if isinstance(exc, EmailService.VerificationCodeExpired)
                else status.HTTP_400_BAD_REQUEST
            )
            return Response(
                {"detail": str(exc)},
                status=response_status,
            )
        serializer = ProfileSerializer(user)
        return Response(
            {"detail": "Email verified successfully.","profile": serializer.data},
            status=status.HTTP_200_OK,
        )

