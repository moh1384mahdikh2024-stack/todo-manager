from django.dispatch import receiver
from django.db.models.signals import post_save
from .models import User,Profile
import logging

logger = logging.getLogger(__name__)


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)
        logger.info('User Profile Created | user_id = %s', instance.id)