from django.utils import timezone
from django.db import models
from apps.common.models import UUIDTimestampModel
from django.conf import settings
from apps.categories.models import Category


# Create your models here.
class Priority(models.IntegerChoices):
    LOW = 1, 'Low'
    MEDIUM = 2, 'Medium'
    HIGH = 3, 'High'


class Task(UUIDTimestampModel):
    class Status(models.IntegerChoices):
        TODO = 1, 'To Do'
        IN_PROGRESS = 2, 'In Progress'
        COMPLETED = 3, 'Completed'
        CANCELED = 4, 'Canceled'
        EXPIRED = 5, 'Expired'

    name = models.CharField(max_length=255)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, related_name='tasks', on_delete=models.CASCADE)
    description = models.TextField(blank=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='tasks')
    priority = models.SmallIntegerField(choices=Priority.choices, default=Priority.MEDIUM)
    status = models.SmallIntegerField(choices=Status.choices, default=Status.TODO)
    start_date = models.DateTimeField(null=True, blank=True)
    due_date = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    canceled_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = 'Tasks'
        verbose_name = 'Task'
        ordering = ('-priority',)

    @property
    def is_overdue(self):
        if self.due_date is None:
            return False
        return (
                self.due_date < timezone.now()
                and self.status not in (
                    self.Status.CANCELED,
                    self.Status.COMPLETED,
                )
        )


class SubTask(UUIDTimestampModel):
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='subtasks')
    priority = models.SmallIntegerField(choices=Priority.choices, default=Priority.MEDIUM)
    is_completed = models.BooleanField(default=False)
    completed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = 'SubTasks'
        verbose_name = 'SubTask'
        ordering = ('-priority',)
