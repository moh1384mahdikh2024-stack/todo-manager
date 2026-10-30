import logging
from rest_framework import generics, status
from rest_framework.generics import UsesQuerySet
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly, IsAdminUser
from rest_framework.exceptions import APIException, NotFound
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.views import TokenBlacklistView, TokenObtainPairView
from django.db import transaction
from django.core.cache import cache
from apps.accounts.models import User, Profile
from apps.accounts.serializers import RegisterSerializer, LoginSerializer, UserTokenBlacklistSerializer, \
    ProfileSerializer
from apps.accounts.selectors import ProfileSelector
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
        try:
            response = super().post(request, *args, **kwargs)

        except APIException as exc:
            logger.warning(
                "Logout failed | user_id=%s | status_code=%s",
                request.user.pk,
                exc.status_code,
            )
            raise

        logger.info(
            "Logout successful | user_id=%s",
            request.user.pk,
        )

        return response


class ProfileRetrieveUpdateView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    permission_classes = [IsOwner]

    def get_object(self):
        profile = ProfileSelector.get_user_profile(user_id=self.request.user.id)

        if profile is None:
            raise NotFound("Profile not found")
        self.check_object_permissions(self.request, profile)

        return profile

    def perform_update(self, serializer):
        serializer.save()

        transaction.on_commit(
            lambda: cache.delete(ProfileSelector.get_profile_cache_key(user_id=self.request.user.id))
        )
