import logging

from django.core.cache import cache
from django.db import transaction

from rest_framework.exceptions import ValidationError

from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from apps.accounts.models import User, Profile
from apps.accounts.selectors import ProfileSelector

logger = logging.getLogger(__name__)

class UserService:

    @staticmethod
    @transaction.atomic
    def register(*, validated_data):
        try:
            user = User.objects.create_user(
                email=validated_data.pop('email'),
                password=validated_data.pop('password'),
                **validated_data
            )
            transaction.on_commit(
                lambda: logger.info(
                    'User registered successfully',
                    extra={
                        "event": "register_success",
                        "user_id": str(user.id),
                    })
            )

            return user
        except Exception:
            logger.exception(
                "Something went wrong when trying to register user",
                extra={
                    "event": "register_failed",
                })
            raise

    @staticmethod
    @transaction.atomic
    def update(*, first_name=None, last_name=None, user):
        try:
            if first_name:
                user.first_name = first_name
            if last_name:
                user.last_name = last_name
            user.save()
            transaction.on_commit(
                lambda: logger.info(
                    'User updated successfully',
                    extra={
                        "event": "user_update_succeeded",
                        "user_id": str(user.id),
                    }
                )
            )

            return user
        except Exception:
            logger.exception(
                "Something went wrong when trying to update user",
                extra={
                    "event": "update_failed",
                    "user_id": str(user.id),
                }
            )
            raise

    @staticmethod
    def invalidate_profile_cache(*, user_id):
        try:
            cache.delete(
                ProfileSelector.get_profile_cache_key(user_id=user_id)
            )
        except Exception:
            logger.exception(
                "Failed to invalidate profile cache",
                extra={
                    "event": "profile_cache_invalidation_failed",
                    "user_id": str(user_id),
                }
            )
            raise

    @staticmethod
    @transaction.atomic
    def change_password(*, user, current_password, new_password):
        if not user.check_password(current_password):
            logger.warning(
                "User entered incorrect password",
                extra={
                    "event": "check_password_failed",
                    "user_id": str(user.pk),
                }
            )
            raise ValidationError({"current_password": "Current password is incorrect."})

        user.set_password(new_password)
        user.save(update_fields=["password"])

        outstanding_tokens = OutstandingToken.objects.filter(user=user)
        for token in outstanding_tokens:
            BlacklistedToken.objects.get_or_create(token=token)

        transaction.on_commit(
            lambda: logger.info(
                "User changed password successfully",
                extra={
                    "event": "password_changed_succeeded",
                    "user_id": str(user.pk),
                }
            )
        )

