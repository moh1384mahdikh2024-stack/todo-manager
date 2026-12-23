import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.viewsets import ModelViewSet
from django.db import transaction
from drf_spectacular.utils import extend_schema, OpenApiResponse

from apps.common.caching.mixins import CachedReadMixin, CacheInvalidationMixin
from apps.common.permissions import IsOwner
from .models import Task

from .serializers import TaskSerializer,TaskStatusSerializer
from .selectors import TaskSelector

logger = logging.getLogger(__name__)


# Create your views here.

class TaskViewSet(CachedReadMixin, CacheInvalidationMixin, ModelViewSet):
    serializer_class = TaskSerializer
    permission_classes = [IsOwner]
    lookup_url_kwarg = 'task_id'
    cache_namespace = 'tasks'

    


    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Task.objects.none()
        return TaskSelector.get_queryset(self.request.user)

    @extend_schema(
        operation_id="change_task_status",
        summary="Change task status",
        description=(
                "Changes the status of a task according to the allowed "
                "status transition rules."
        ),
        request=TaskStatusSerializer,
        responses={
            200: TaskStatusSerializer,
            400: OpenApiResponse(
                description="Invalid status transition."
            ),
            401: OpenApiResponse(
                description="Authentication credentials were not provided."
            ),
            404: OpenApiResponse(
                description="Task not found."
            ),
        },
    )
    @action(detail=True, methods=['patch'],url_path='status', url_name='status')
    def change_status(self, request, task_id=None):
        task = self.get_object()
        serializer = TaskStatusSerializer(instance=task, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        scopes = self.get_invalidation_scopes(serializer.instance)
        self.schedule_cache_invalidation(scopes)
        transaction.on_commit(
            lambda : logger.info(
                "Task status changed successfully",
                extra={
                    'event':'task_status',
                    'task_id':str(task.pk),
                    'user_id':self.request.user.pk,
                    'new_status': serializer.data['status']

                }
            )
        )
        response = Response(serializer.data, status=status.HTTP_200_OK)
        return response




    def perform_create(self, serializer):
        super().perform_create(serializer)
        task = serializer.instance
        transaction.on_commit(
            lambda : logger.info(
                "Task created successfully",
                extra={
                    'event':'task_created',
                    'task_id':str(task.pk),
                    'user_id':self.request.user.pk,
                }
            )
        )

    def perform_update(self, serializer):
        super().perform_update(serializer)
        task = serializer.instance
        transaction.on_commit(
            lambda : logger.info(
                "Task updated successfully",
                extra={
                    'event':'task_updated',
                    'task_id':str(task.pk),
                    'user_id':self.request.user.pk,
                }
            )
        )

    def perform_destroy(self, instance):
        task_id = instance.pk
        super().perform_destroy(instance)
        transaction.on_commit(
            lambda : logger.info(
                "Task deleted successfully",
                extra={
                    'event':'task_deleted',
                    'task_id':str(task_id),
                    'user_id':self.request.user.pk,
                }
            )
        )