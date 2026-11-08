import logging
from uuid import UUID

from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.db import transaction
from django.utils.encoding import force_bytes
from django.utils.http import (
    urlsafe_base64_encode,
    urlsafe_base64_decode,
)
from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.contrib.auth.password_validation import validate_password

from rest_framework.exceptions import ValidationError

from rest_framework_simplejwt.token_blacklist.models import OutstandingToken, BlacklistedToken

from apps.accounts.models import User
from apps.accounts.tasks import send_password_reset_email

logger = logging.getLogger(__name__)


class ResetPasswordTokenService:
    generator = PasswordResetTokenGenerator()

    @classmethod
    def _generate(cls, user: User):
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = cls.generator.make_token(user)

        return uid, token

    @classmethod
    def _generate_reset_url(cls, user: User):
        uid, token = cls._generate(user)

        return (
            f"{settings.FRONTEND_URL}/reset-password/?uid={uid}&token={token}"
        )

    @classmethod
    def _validate(cls, user: User, token):
        return cls.generator.check_token(user, token)

    @staticmethod
    def _decode_uid(uid):
        try:
            decode_uid = urlsafe_base64_decode(uid).decode()
            return str(UUID(decode_uid))
        except (ValueError, TypeError, UnicodeDecodeError):
            return None

    @classmethod
    def request(cls, email):
        user = User.objects.filter(email=email, is_active=True).first()

        if user is None:
            logger.warning(
                "User does not exist",
                extra={
                    "event": "request_reset_password",
                    "email": email,
                    "reason": "User does not exist with this email or is not active",
                }
            )
            return

        reset_url = cls._generate_reset_url(user)
        send_password_reset_email.delay(
            user_id=user.pk,
            user_email=user.email,
            user_first_name=user.first_name,
            reset_url=reset_url
        )
        logger.info(
            "Reset password task queued",
            extra={
                "event": "request_reset_password",
                "user_id": str(user.pk),
            }
        )

    @classmethod
    @transaction.atomic
    def confirm(cls, uid, token, new_password):
        user_id = cls._decode_uid(uid)

        if user_id is None:
            logger.warning(
                "Uid is not valid",
                extra={
                    "event": "confirm_reset_password_failed",
                    "user_id": str(uid),
                    "reason": "Uid is not a validated uuid",
                }
            )
            raise ValidationError({
                "token": "Invalid or expired password reset link."
            })

        user = User.objects.select_for_update().filter(id=user_id, is_active=True).first()
        if user is None:
            logger.warning(
                "User does not exist",
                extra={
                    "event": "confirm_reset_password_failed",
                    "user_id": str(user_id),
                    "reason": "User does not exist with this pk or is not active",
                }
            )
            raise ValidationError({
                "token": "Invalid or expired password reset link."
            })

        if not cls._validate(user, token):
            logger.warning(
                "Token is not valid",
                extra={
                    "event": "confirm_reset_password_failed",
                    "user_id": str(user_id),
                    "reason": "Invalid or expired token."
                }
            )
            raise ValidationError({
                "token": "Invalid or expired password reset link."
            })


        user.set_password(new_password)
        user.save(update_fields=["password"])

        outstanding_tokens = OutstandingToken.objects.filter(user=user)
        for token in outstanding_tokens:
            BlacklistedToken.objects.get_or_create(token=token)

        transaction.on_commit(
            lambda: logger.info(
                "User reset password successfully",
                extra={
                    "event": "reset_password_succeeded",
                    "user_id": str(user.pk),
                }
            )
        )