import logging

from celery import shared_task
from django.utils import timezone
from django.db import transaction
from .models import Task

logger = logging.getLogger(__name__)


@shared_task
def expire_tasks_by_due_date():
    now = timezone.now()
    with transaction.atomic():
        tasks = list(Task.objects.select_for_update(of=("self",), skip_locked=True).select_related('owner').filter(
            due_date__lte=now,
            status__in=[Task.Status.TODO, Task.Status.IN_PROGRESS, ]
        ))

        updated_counts = Task.objects.filter(
            id__in=[task.id for task in tasks],
            status__in=[
                Task.Status.TODO,
                Task.Status.IN_PROGRESS,
            ]
        ).update(status=Task.Status.EXPIRED)
        transaction.on_commit(
            lambda: logger.info(
                "Tasks expired",
                extra={
                    'event': 'expire_tasks_by_due_date',
                    'updated_counts': updated_counts,
                    'expired_at': now.isoformat()
                }
            )
        )
        expired_tasks = tasks
    for task in expired_tasks:
        logger.info(
            "Task expired",
            extra={
                'event': 'expire_tasks_by_due_date',
                'task_id': str(task.id),
                'due_date': task.due_date.isoformat(),
                'expired_at': now.isoformat(),
                'owner_id': str(task.owner.id),

            }
        )


@shared_task
def start_tasks_by_start_date():
    now = timezone.now()
    with transaction.atomic():
        tasks = list(Task.objects.select_for_update(skip_locked=True, of=("self",)).select_related("owner").filter(
            status=Task.Status.TODO, start_date__lte=now, due_date__gt=now))

        updated_counts = Task.objects.filter(
            id__in=[task.id for task in tasks],
            status=Task.Status.TODO,
        ).update(
            status=Task.Status.IN_PROGRESS,
            started_at=now
        )
        transaction.on_commit(
            lambda: logger.info(
                "Tasks started",
                extra={
                    'event': 'start_tasks_by_start_date',
                    'updated_counts': updated_counts,
                    'started_at': now.isoformat(),
                }
            )
        )
        start_tasks = tasks

    for task in start_tasks:
        logger.info(
            "Task started",
            extra={
                'event': 'start_tasks_by_start_date',
                'task_id': str(task.id),
                'start_date': task.start_date.isoformat(),
                'started_at': now.isoformat(),
                'owner_id': str(task.owner.id),
            }
        )
