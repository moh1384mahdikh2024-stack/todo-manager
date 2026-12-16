import logging
from django.core.cache import cache
from rest_framework import status
from rest_framework.response import Response
from django.db import transaction
from django.core.exceptions import ImproperlyConfigured
from redis.exceptions import RedisError

from .keys import CacheKeyGenerator, generate_fingerprint
from .services import CacheService


_MISSING = object()

logger = logging.getLogger(__name__)


class CachedReadMixin:
    cache_namespace = None
    cache_scope = "user"
    cache_timeout = 15 * 60  # min * 60

    cache_object_permission = False

    def get_cache_scope(self, pk=None):
        if self.cache_scope == "global":
            return "global"
        elif self.cache_scope == "user":
            scope = "user:"
            if pk is None:
                return scope + str(self.request.user.pk)
            else:
                return scope + str(pk)
        else:
            raise NotImplementedError(
                "Override get_cache_scope() for custom scopes."
            )

    def get_cache_identifier(self):
        if self.action == "retrieve":
            return str(self.kwargs.get(self.lookup_url_kwarg or self.lookup_field))
        return "all"

    def get_cache_key(self):
        scope = self.get_cache_scope()
        version = CacheService.get_version(self.cache_namespace, scope, )
        fingerprint = generate_fingerprint(self.request.query_params)
        return CacheKeyGenerator.generate(
            namespace=self.cache_namespace,
            scope=scope,
            version=version,
            action=self.action,
            identifier=self.get_cache_identifier(),
            fingerprint=fingerprint,
        )

    def get_cache_response(self, action_method, request, *args, **kwargs):

        if self.action == "retrieve" and self.cache_object_permission:
            self.get_object()

        try:
            cache_key = self.get_cache_key()
            cached_data = cache.get(cache_key, _MISSING)
        except RedisError:
            logger.exception(
                "Redis unavailable. Bypassing cache.",
                extra={
                    "event": "read_cache_data",
                }
            )
            return action_method(request, *args, **kwargs)

        if cached_data is not _MISSING:
            return Response(cached_data, status=status.HTTP_200_OK)

        response = action_method(request, *args, **kwargs)

        if response.status_code == status.HTTP_200_OK:
            try:
                cache.set(
                    cache_key,
                    response.data,
                    timeout=self.cache_timeout,
                )
            except RedisError:
                logger.exception(
                    "Failed to save response in Redis.",
                    extra={
                        'event': 'save_response_in_cache',
                    }
                )
        return response

    def list(self, request, *args, **kwargs):
        return self.get_cache_response(
            super().list,
            request,
            *args,
            **kwargs
        )

    def retrieve(self, request, *args, **kwargs):
        return self.get_cache_response(
            super().retrieve,
            request,
            *args,
            **kwargs
        )


class CacheInvalidationMixin:

    def get_invalidation_scopes(self, instance=None):
        # scopes = set()
        #
        # scopes.add(self.get_cache_scope())
        # if instance:
        #     scopes.add(self.get_cache_scope(instance.owner__id))
        # return scopes
        return {self.get_cache_scope()}

    def invalidate_cache(self, scopes):
        if not self.cache_namespace:
            logger.error(
                "Cache namespace is not configured",
                extra={
                    "event": "cache_invalidation_configuration_error",
                    "view": self.__class__.__name__,
                }
            )
            raise ImproperlyConfigured("Cache namespace must be defined")

        for scope in scopes:
            try:
                CacheService.increment_version(namespace=self.cache_namespace, scope=scope)

                logger.info(
                    "Cache invalidated successfully",
                    extra={
                        "event": "cache_invalidated",
                        "namespace": self.cache_namespace,
                        "scope": scope,
                        "view": self.__class__.__name__,
                    }
                )
            except RedisError:
                logger.exception(
                    "Cache invalidation failed due to redis error",
                    extra={
                        "event": "cache_invalidation_failed",
                        "namespace": self.cache_namespace,
                        "scope": scope,
                        "view": self.__class__.__name__,
                    }
                )



    def schedule_cache_invalidation(self, scopes):
        scopes = frozenset(scopes)
        if not scopes:
            logger.debug(
                "Cache invalidation skipped: no scopes provided",
                extra={
                    "event": "cache_invalidation_skipped",
                    "namespace": self.cache_namespace,
                }
            )
            return

        logger.debug(
            "Cache invalidation scheduled",
            extra={
                "event": "cache_invalidation_scheduled",
                "namespace": self.cache_namespace,
                "scopes": list(scopes),
            }
        )
        transaction.on_commit(lambda: self.invalidate_cache(scopes))

    def perform_create(self, serializer):
        super().perform_create(serializer)

        scopes = self.get_invalidation_scopes(serializer.instance)
        self.schedule_cache_invalidation(scopes)

    def perform_update(self, serializer):
        instance = serializer.instance
        old_scopes = self.get_invalidation_scopes(instance)
        super().perform_update(serializer)

        new_scopes = self.get_invalidation_scopes(instance)
        scopes = old_scopes | new_scopes
        self.schedule_cache_invalidation(scopes)

    def perform_destroy(self, instance):
        scopes = self.get_invalidation_scopes(instance)

        super().perform_destroy(instance)

        self.schedule_cache_invalidation(scopes)