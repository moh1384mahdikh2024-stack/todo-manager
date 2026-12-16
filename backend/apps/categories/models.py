from django.db import models
from django.conf import settings
from django.db.models import Q
from apps.accounts.models import User
from apps.common.models import UUIDTimestampModel
from apps.common.validators import validate_hex_color

# Create your models here.

class Category(UUIDTimestampModel):
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    owner = models.ForeignKey(User, related_name='categories', on_delete=models.CASCADE)
    color = models.CharField(max_length=7, default='#7a7a7a',validators=[validate_hex_color])
    is_default = models.BooleanField(default=False)

    def __str__(self):
        return self.name
    class Meta:
        verbose_name_plural = 'categories'
        verbose_name = 'category'
        ordering = ('name',)
        constraints = [
            models.UniqueConstraint(
                fields=['owner', 'name'],
                name='unique_category_per_user',
            ),
            models.UniqueConstraint(
                fields=['owner'],
                condition=Q(is_default=True),
                name='unique_default_category_per_user',
            )
        ]
