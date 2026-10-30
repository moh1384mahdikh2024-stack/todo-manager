from rest_framework import serializers
from .models import User, Profile
from .services import RegisterUser, UserService
from .validators import validate_timezone
from django.contrib.auth.password_validation import validate_password as is_password_valid
from rest_framework_simplejwt.serializers import (TokenBlacklistSerializer,
                                                  TokenObtainPairSerializer)
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework.exceptions import AuthenticationFailed
import logging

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
        return RegisterUser.register(validated_data=validated_data)


class LoginSerializer(TokenObtainPairSerializer):

    def validate(self, attrs):
        try:
            data = super().validate(attrs)

        except AuthenticationFailed:
            logger.warning(
                "Login failed | reason=invalid_credentials"
            )
            raise

        logger.info(
            "Login successful | user_id=%s",
            self.user.pk,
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
                "Logout failed | user_id=%s | reason=invalid_refresh_token",
                request.user.pk,
            )

            raise serializers.ValidationError({
                "refresh": "Invalid or expired refresh token."
            })

        if str(token_user_id) != str(request.user.pk):
            logger.warning(
                "Logout failed | user_id=%s | reason=token_user_mismatch",
                request.user.pk,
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
    first_name = serializers.CharField(write_only=True)
    last_name = serializers.CharField(write_only=True)

    class Meta:
        model = Profile
        fields = ["id", "user", "avatar", "first_name", "last_name", "display_name", "theme",
                  "language", "primary_color", "timezone"]
        read_only_fields = ["id", "user", ]

    def validate_timezone(self, value):
        validate_timezone(value)
        return value

    def update(self, instance, validated_data):
        first_name = validated_data.pop("first_name", None)
        last_name = validated_data.pop("last_name", None)

        user_fields = {}
        if first_name:
            user_fields["first_name"] = first_name
        if last_name is not None:
            user_fields["last_name"] = last_name
        if user_fields:
            user = UserService.update(user_id=instance.user.id, **user_fields)
        else:
            user = instance.user
        profile = super().update(instance, validated_data)
        logger.info("User's profile updated successfully | user_id = %s | profile_id = %s", user.id, profile.id)
        return profile

