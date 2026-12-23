import logging

from django_filters.rest_framework import DjangoFilterBackend
# from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet
from rest_framework.filters import OrderingFilter
from django.db import transaction

from apps.categories.filters import CategoryFilter
from apps.categories.models import Category
from apps.categories.selectors import CategorySelector
from apps.categories.serializers import CategorySerializer
from apps.common.caching.mixins import CachedReadMixin, CacheInvalidationMixin
from apps.common.permissions import IsOwner

# Create your views here.

logger = logging.getLogger(__name__)


class CategoryViewSet(CacheInvalidationMixin,CachedReadMixin,ModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [IsOwner]
    lookup_url_kwarg = 'category_id'
    cache_namespace = 'categories'
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    ordering_fields = ["name","created_at"]
    filterset_class = CategoryFilter

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Category.objects.none()

        return CategorySelector.get_queryset(self.request.user)

    def perform_create(self, serializer):
        super().perform_create(serializer)
        category = serializer.instance
        transaction.on_commit(
            lambda: logger.info(
                "Category created successfully",
                extra={
                    "event": "category_created",
                    "category_id": str(category.pk),
                    "user_id": self.request.user.pk,
                }
            )
        )


    def perform_update(self, serializer):
        super().perform_update(serializer)
        category = serializer.instance
        transaction.on_commit(
            lambda: logger.info(
                "Category updated successfully",
                extra={
                    "event": "category_updated",
                    "category_id": str(category.pk),
                    "user_id": self.request.user.pk,
                }
            )
        )


    def perform_destroy(self, instance):
        category_id = instance.id
        super().perform_destroy(instance)
        transaction.on_commit(
            lambda: logger.info(
                "Category deleted successfully",
                extra={
                    "event": "category_deleted",
                    "category_id": str(category_id),
                    "user_id": self.request.user.pk,
                }
            )
        )

