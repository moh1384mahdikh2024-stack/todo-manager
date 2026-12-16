import logging

from django.dispatch import receiver
from django.db.models.signals import post_save
from django.db import transaction

from apps.categories.models import Category
from apps.accounts.models import User

logger = logging.getLogger(__name__)


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        name = "Uncategorized"
        description = "Default category for uncategorized tasks"
        is_default = True
        Category.objects.create(name=name, description=description, created_by=instance, is_default=is_default)

        transaction.on_commit(
            lambda: logger.info(
                "Default uncategorized category created",
                extra={
                    "event": "uncategorized_category_created",
                    "user_id": str(instance.pk),
                }
            )
        )
