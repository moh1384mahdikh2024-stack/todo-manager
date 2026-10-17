from django.db import models
from apps.common.models import UUIDTimestampModel
from django.conf import settings
from django.db.models import Q


# Create your models here.

class Category(UUIDTimestampModel):
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, related_name='categories', on_delete=models.CASCADE)
    color = models.CharField(max_length=7, default='#7a7a7a')
    is_default = models.BooleanField(default=False)

    def __str__(self):
        return self.name
    class Meta:
        verbose_name_plural = 'categories'
        verbose_name = 'category'
        ordering = ('name',)
        constraints = [
            models.UniqueConstraint(
                fields=['created_by', 'name'],
                name='unique_category_per_user',
            ),
            models.UniqueConstraint(
                fields=['created_by'],
                condition=Q(is_default=True),
                name='unique_default_category_per_user',
            )
        ]
