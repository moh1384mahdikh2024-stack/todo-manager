from django.db import models
from django.conf import settings
from apps.common.models import UUIDTimestampModel

# Create your models here.

class NotificationType(models.TextChoices):
    TASK_STARTED = "task_started", "Task Started"
    TASK_COMPLETED = "task_completed", "Task Completed"
    TASK_CANCELED = "task_canceled", "Task Canceled"
    TASK_EXPIRED = "task_expired", "Task Expired"
    TASK_DUE_SOON = "task_due_soon", "Task Due Soon"
    SYSTEM = "system", "System"


class NotificationChannel(models.TextChoices):
    IN_APP = "in_app", "In-App"
    EMAIL = "email", "Email"


class DeliveryStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    SENT = "sent", "Sent"
    FAILED = "failed", "Failed"


class Notification(UUIDTimestampModel):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )

    title = models.CharField(max_length=255)
    message = models.TextField()

    notification_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices,
    )

    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"
        ordering = ("-created_at",)

        indexes = [
            models.Index(
                fields=["recipient", "is_read", "-created_at"],
                name="notif_rec_read_created_idx",
            ),
        ]

    def __str__(self):
        return f"{self.recipient} - {self.title}"


class NotificationPreference(UUIDTimestampModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_preferences",
    )

    notification_type = models.CharField(
        max_length=30,
        choices=NotificationType.choices,
    )

    in_app_enabled = models.BooleanField(default=True)
    email_enabled = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Notification Preference"
        verbose_name_plural = "Notification Preferences"

        constraints = [
            models.UniqueConstraint(
                fields=["user", "notification_type"],
                name="unique_user_notification_preference",
            ),
        ]

    def __str__(self):
        return f"{self.user} - {self.notification_type}"


class NotificationDelivery(UUIDTimestampModel):
    notification = models.ForeignKey(
        Notification,
        on_delete=models.CASCADE,
        related_name="deliveries",
    )

    channel = models.CharField(
        max_length=10,
        choices=NotificationChannel.choices,
    )

    status = models.CharField(
        max_length=10,
        choices=DeliveryStatus.choices,
        default=DeliveryStatus.PENDING,
    )

    sent_at = models.DateTimeField(null=True, blank=True)

    attempts = models.PositiveIntegerField(default=0)

    last_error = models.TextField(blank=True)

    class Meta:
        verbose_name = "Notification Delivery"
        verbose_name_plural = "Notification Deliveries"

        constraints = [
            models.UniqueConstraint(
                fields=["notification", "channel"],
                name="unique_notification_delivery_channel",
            ),
        ]

        indexes = [
            models.Index(
                fields=["channel", "status"],
                name="notif_deliv_chan_status_idx",
            ),
        ]

    def __str__(self):
        return (
            f"{self.notification_id} - "
            f"{self.channel} - {self.status}"
        )