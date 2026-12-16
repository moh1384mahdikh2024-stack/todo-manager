from django.db import models


# Create your models here.

class CacheInvalidationOutbox(models.Model):

    namespace = models.CharField(max_length=100)
    scope = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    last_error = models.TextField(null=True, blank=True)


    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["namespace", "scope"],
                name="unique_namespace_scope",
            )
        ]

        ordering = ["created_at"]

    def __str__(self):
        return f"{self.namespace}:{self.scope}"
