from typing import Any

from rest_framework import serializers
from apps.accounts.models import User, Profile
from apps.accounts.services.user_services import UserService
from apps.accounts.validators import validate_timezone as timezone_validator
from django.contrib.auth.password_validation import validate_password as is_password_valid
from django.db import transaction
from rest_framework_simplejwt.serializers import (TokenBlacklistSerializer,
                                                  TokenObtainPairSerializer)
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework.exceptions import AuthenticationFailed
import logging
import string

logger = logging.getLogger(__name__)


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8, required=True,
                                     style={'input_type': 'password'})
    confirm_password = serializers.CharField(write_only=True, min_length=8, required=True,
                                             style={'input_type': 'password'})

    class Meta:
        model = User
        fields = ["id", "email", "password", "confirm_password", "first_name", "last_name"]
        read_only_fields = ["id"]
        extra_kwargs = {
            "first_name": {'required': True},
            "last_name": {'required': False},
            "email": {'required': True},
        }

    def validate_password(self, value):
        is_password_valid(value)
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({
                "confirm_password": "Passwords do not match."
            })

        if attrs.get('email') in attrs.get('password'):
            raise serializers.ValidationError({
                "password": "You can not use your email address in your password"
            })
        attrs.pop('confirm_password')
        return attrs

    def create(self, validated_data):
        return UserService.register(validated_data=validated_data)


class LoginSerializer(TokenObtainPairSerializer):

    def validate(self, attrs):
        try:
            data = super().validate(attrs)

        except AuthenticationFailed:
            logger.warning(
                "Login failed",
                extra={
                    "event": "login_failed",
                    "reason": "invalid_credentials",
                }
            )
            raise

        logger.info(
            "Login successful",
            extra={
                "event": "login_successful",
                "user_id": str(self.user.pk),
            }
        )

        return data


class UserTokenBlacklistSerializer(TokenBlacklistSerializer):

    def validate(self, attrs):
        request = self.context["request"]

        try:
            refresh_token = RefreshToken(attrs["refresh"])

            token_user_id = refresh_token.get(
                api_settings.USER_ID_CLAIM
            )

        except TokenError:
            logger.warning(
                "Logout failed",
                extra={
                    "event": "logout_failed",
                    "user_id": str(request.user.pk),
                    "reason": "invalid_refresh_token",
                }
            )

            raise serializers.ValidationError({
                "refresh": "Invalid or expired refresh token."
            })

        if str(token_user_id) != str(request.user.pk):
            logger.warning(
                "Logout failed",
                extra={
                    "event": "logout_failed",
                    "user_id": str(request.user.pk),
                    "reason": "token_user_mismatch",
                }
            )

            raise serializers.ValidationError({
                "refresh": "Invalid refresh token."
            })

        return super().validate(attrs)


class UserBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name",
                  "is_email_verified", "last_login", "date_joined"]
        read_only_fields = ["id", "email", "first_name", "last_name", "last_login", "date_joined", "is_email_verified"]


class ProfileSerializer(serializers.ModelSerializer):
    user = UserBriefSerializer(read_only=True)
    first_name = serializers.CharField(write_only=True, required=False)
    last_name = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = Profile
        fields = ["id", "user", "avatar", "first_name", "last_name", "display_name", "theme",
                  "language", "primary_color", "timezone"]
        read_only_fields = ["id", "user", ]

    def validate_timezone(self, value):
        timezone_validator(value)
        return value

    def update(self, instance, validated_data):
        first_name = validated_data.pop("first_name", None)
        last_name = validated_data.pop("last_name", None)

        with transaction.atomic():

            user_fields = {}
            if first_name:
                user_fields["first_name"] = first_name
            if last_name is not None:
                user_fields["last_name"] = last_name
            if user_fields:
                user = UserService.update(user=instance.user, **user_fields)
            else:
                user = instance.user
            profile = super().update(instance, validated_data)

            transaction.on_commit(
                lambda: logger.info(
                    "User's profile updated successfully",
                    extra={
                        "event": "profile_updated",
                        "user_id": str(user.id),
                        "profile_id": str(profile.id),
                    })
            )

        return profile


class VerificationCodeSerializer(serializers.Serializer):
    code = serializers.CharField(required=True, max_length=6, min_length=6, write_only=True)

    def validate_code(self, value):
        if value is None:
            raise serializers.ValidationError({"detail": "Code is required."})
        if len(value) != 6:
            raise serializers.ValidationError({"detail": "Code must be 6 digits."})
        for char in value:
            if char not in string.ascii_uppercase + string.digits:
                raise serializers.ValidationError({"detail": "Code must contain uppercase letters and digits."})
        return value


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(
        write_only=True, min_length=8, required=True,
        style={'input_type': 'password'}
    )
    new_password = serializers.CharField(
        write_only=True, min_length=8, required=True,
        style={'input_type': 'password'}
    )
    confirm_new_password = serializers.CharField(
        write_only=True, min_length=8, required=True,
        style={'input_type': 'password'}
    )

    def validate_new_password(self, value):
        is_password_valid(value)
        return value

    def validate(self, attrs: Any) -> Any:
        if attrs["new_password"] != attrs["confirm_new_password"]:
            raise serializers.ValidationError(
                {"confirm_new_password": "Confirm new password does not match with new password."}
            )
        if attrs["new_password"] == attrs["current_password"]:
            raise serializers.ValidationError({
                "new_password": "New password must be different from current password."
            })

        attrs.pop("confirm_new_password", None)
        return attrs


class ResetPasswordEmailSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True, write_only=True)


class ResetPasswordTokenSerializer(serializers.Serializer):
    new_password = serializers.CharField(
        write_only=True, min_length=8, required=True,
        style={'input_type': 'password'}
    )
    confirm_new_password = serializers.CharField(
        write_only=True, min_length=8, required=True,
        style={'input_type': 'password'}
    )
    uid = serializers.CharField(
        write_only=True, required=True,
    )
    token = serializers.CharField(
        write_only=True, required=True,
    )

    def validate_new_password(self, value):
        is_password_valid(value)
        return value

    def validate(self, attrs: Any) -> Any:
        if attrs["new_password"] != attrs["confirm_new_password"]:
            raise serializers.ValidationError(
                {"confirm_new_password": "Confirm new password does not match with new password."}
            )

        attrs.pop("confirm_new_password", None)
        return attrs

class DetailResponseSerializer(serializers.Serializer):
    detail = serializers.CharField()


class TokenPairResponseSerializer(serializers.Serializer):
    refresh = serializers.CharField()
    access = serializers.CharField()


class EmailVerificationResponseSerializer(serializers.Serializer):
    detail = serializers.CharField()
    profile = ProfileSerializer(read_only=True)


class RegisterResponseSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    email = serializers.EmailField()
    first_name = serializers.CharField()
    last_name = serializers.CharField(allow_blank=True)