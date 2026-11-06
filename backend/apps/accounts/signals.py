from django.dispatch import receiver
from django.db.models.signals import post_save
from .models import User, Profile
from django.db import transaction
import logging

logger = logging.getLogger(__name__)


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        profile = Profile.objects.create(user=instance)
        transaction.on_commit(
            lambda: logger.info(
                'User Profile Created',
                extra={
                    "event": "profile_created",
                    "user_id": str(instance.id),
                    "profile_id": str(profile.pk)
                }
            )
        )
