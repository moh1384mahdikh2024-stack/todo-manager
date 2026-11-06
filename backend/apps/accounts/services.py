import logging
import hashlib
import secrets
import string
import hmac
from multiprocessing import context

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from apps.accounts.models import User, Profile
from apps.accounts.tasks import send_verification_email_code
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


class EmailService:
    class EmailVerificationError(Exception):
        pass

    class EmailAlreadyVerified(EmailVerificationError):
        pass

    class VerificationCooldownActive(EmailVerificationError):
        pass

    class VerificationCodeExpired(EmailVerificationError):
        pass

    class VerificationCodeInvalid(EmailVerificationError):
        pass

    class VerificationAttemptsExceeded(EmailVerificationError):
        pass

    class VerificationInProgress(EmailVerificationError):
        pass

    CODE_LENGTH = 6
    CODE_TTL = 300
    RESEND_COOLDOWN = 60
    MAX_ATTEMPTS = 5

    @staticmethod
    def _get_cache_key(user_id, key_type):
        return f'email_verification:{user_id}:{key_type}'

    @classmethod
    def _generate_verification_code(cls):
        characters = string.ascii_uppercase + string.digits
        return ''.join(secrets.choice(characters) for _ in range(cls.CODE_LENGTH))

    @classmethod
    def _hash_code(cls, code):
        return hmac.new(
            settings.SECRET_KEY.encode(),
            code.encode(),
            hashlib.sha256,
        ).hexdigest()

    @classmethod
    def request_verification_code(cls, *, user: User):
        if user.is_email_verified:
            logger.warning(
                "Verified user attempted to request verification code",
                extra={
                    "event": "email_verification_rejected",
                    "user_id": str(user.id),
                    "reason": "already_verified",
                }
            )
            raise cls.EmailAlreadyVerified("Email is already verified.")
        cooldown_key = cls._get_cache_key(user.pk, "cooldown")
        otp_key = cls._get_cache_key(user.pk, "code")
        attempts_key = cls._get_cache_key(user.pk, "attempts")

        # Prevent frequent resend request
        if not cache.add(
                cooldown_key,
                True,
                timeout=cls.RESEND_COOLDOWN,
        ):
            logger.warning(
                "User requested verification code during cooldown",
                extra={
                    "event": "email_verification_rate_limited",
                    "user_id": str(user.pk),
                    "reason": "cooldown_active",
                }
            )
            raise cls.VerificationCooldownActive(
                "Please wait before requesting another code."
            )
        code = cls._generate_verification_code()
        try:
            # Store hashed code
            cache.set(
                key=otp_key,
                value=cls._hash_code(code),
                timeout=cls.CODE_TTL,
            )
            # Initialize attempts counter
            cache.set(
                key=attempts_key,
                value=0,
                timeout=cls.CODE_TTL,
            )
            # Send email by celery
            send_verification_email_code.delay(
                user_id=user.pk,
                user_email=user.email,
                context={
                    'full_name': user.get_full_name(),
                    "verification_code": code,
                    "expiration_minutes": cls.CODE_TTL
                }
            )
            logger.info(
                "Email verification task queued",
                extra={
                    "event": "verification_email_task_queued",
                    "user_id": str(user.pk),
                }
            )
            return True


        except Exception:
            cache.delete(otp_key)
            cache.delete(attempts_key)
            cache.delete(cooldown_key)
            logger.exception(
                "Something went wrong when trying to send verification email",
                extra={
                    "event": "request_verification_code_failed",
                    "user_id": str(user.pk),
                }
            )
            raise

    @classmethod
    @transaction.atomic
    def verify_code(cls, *, user: User, code):
        if user.is_email_verified:
            logger.warning(
                "Verified user attempted email verification",
                extra={
                    "event": "email_verification_rejected",
                    "user_id": str(user.id),
                    "reason": "already_verified",
                }
            )
            raise cls.EmailAlreadyVerified("Email is already verified.")
        otp_key = cls._get_cache_key(user.pk, "code")
        attempts_key = cls._get_cache_key(user.pk, "attempts")
        lock_key = cls._get_cache_key(user.pk, "verify_lock")

        # Prevent concurrent verification requests
        if not cache.add(lock_key, True, timeout=10):
            logger.warning(
                "Concurrent email verification attempt detected",
                extra={
                    "event": "concurrent_email_verification_rejected",
                    "user_id": str(user.id),
                    "reason": "verification_in_progress",
                }
            )
            raise cls.VerificationInProgress("Verification is already in progress.")
        try:
            stored_hash = cache.get(otp_key)
            if stored_hash is None:
                logger.warning(
                    "Verification code has expired or does not exist",
                    extra={
                        "event": "email_verification_rejected",
                        "user_id": str(user.id),
                        "reason": "verification_code_not_found",
                    }
                )
                raise cls.VerificationCodeExpired("Verification code has expired or does not exist.")

            attempts = cache.get(attempts_key, 0)

            if attempts >= cls.MAX_ATTEMPTS:
                cls._delete_verification_data(user.pk)
                logger.warning(
                    "Maximum email verification attempts reached",
                    extra={
                        "event": "email_verification_attempts_exceeded",
                        "user_id": str(user.pk),
                        "reason": "maximum_attempts_reached"
                    }
                )
                raise cls.VerificationAttemptsExceeded("Maximum verification attempts exceeded.")

            submitted_hash = cls._hash_code(code)

            if not hmac.compare_digest(stored_hash, submitted_hash, ):
                attempts = cache.incr(attempts_key)

                if attempts >= cls.MAX_ATTEMPTS:
                    cls._delete_verification_data(user.pk)
                    logger.warning(
                        "Maximum email verification attempts reached",
                        extra={
                            "event": "email_verification_attempts_exceeded",
                            "user_id": str(user.pk),
                            "reason": "maximum_attempts_reached"
                        }
                    )
                    raise cls.VerificationAttemptsExceeded("Maximum verification attempts exceeded.")

                logger.warning(
                    "User sent wrong verification code",
                    extra={
                        "event": "email_verification_failed",
                        "user_id": str(user.pk),
                        "reason": "invalid_code",
                        "attempts": attempts,
                    }
                )
                raise cls.VerificationCodeInvalid("Invalid verification code.")
            # Consume the code
            user.is_email_verified = True
            user.save(update_fields=['is_email_verified'])
            cls._delete_verification_data(user.pk)
            transaction.on_commit(
                lambda: logger.info(
                    "User email verified successfully",
                    extra={
                        "event": "email_verification_succeeded",
                        "user_id": str(user.pk),
                    }
                )
            )

        finally:
            cache.delete(lock_key)

        return user.profile

    @classmethod
    def _delete_verification_data(cls, user_id):

        cache.delete_many([
            cls._get_cache_key(user_id, "code"),
            cls._get_cache_key(user_id, "attempts"),
            cls._get_cache_key(user_id, "cooldown"),
        ])
