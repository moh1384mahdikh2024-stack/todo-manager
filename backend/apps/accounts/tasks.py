import smtplib
import logging
from celery import shared_task
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

from apps.accounts.models import User

logger = logging.getLogger(__name__)

MAX_RETRIES = 5


class EmailSendFailed(Exception):
    pass


RETRYABLE_EXCEPTIONS = (
    smtplib.SMTPException,
    OSError,
    EmailSendFailed,
)


@shared_task(bind=True, autoretry_for=RETRYABLE_EXCEPTIONS, retry_backoff=True,
             retry_jitter=True, retry_kwargs={'max_retries': MAX_RETRIES})
def send_verification_email_code(self, user_id: str, user_email: str, context: dict):
    try:
        text_content = render_to_string("accounts/emails/verification_email.txt", context)
        html_content = render_to_string("accounts/emails/verification_email.html", context)
        email = EmailMultiAlternatives(
            subject="Verification Email Code",
            body=text_content,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[user_email],
        )

        email.attach_alternative(html_content, "text/html")
        result = email.send()
        if not result:
            raise EmailSendFailed("Email backend did not send the verification email.")
        logger.info("Verification email sent successfully",
                    extra={
                        "event": "verification_email_sent",
                        'task_id': str(self.request.id),
                        'user_id': str(user_id),
                        "retries": self.request.retries,

                    })
        return True
    except Exception as exc:
        is_retryable = isinstance(exc, RETRYABLE_EXCEPTIONS)
        if is_retryable and self.request.retries < MAX_RETRIES:
            logger.warning(
                "Verification email sending failed. Retrying...",
                extra={
                    "event": "verification_email_retrying",
                    "task_id": str(self.request.id),
                    "user_id": str(user_id),
                    "retries": self.request.retries,
                    "reason": type(exc).__name__,
                }
            )
        else:
            logger.exception(
                "Failed to send verification email",
                extra={
                    "event": "verification_email_send_failed",
                    "task_id": str(self.request.id),
                    "user_id": str(user_id),
                    "retries": self.request.retries,

                }
            )
        raise
