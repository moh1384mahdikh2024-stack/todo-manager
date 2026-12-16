import logging
from django.core.cache import cache
from django.db import transaction
from redis.exceptions import RedisError

from .models import CacheInvalidationOutbox

logger = logging.getLogger(__name__)


class CacheService:
    DEFAULT_VERSION = 1

    @staticmethod
    def get_version_key(namespace, scope):
        return f"cache:version:{namespace}:{scope}"

    @classmethod
    def get_version(cls, namespace, scope):
        key = cls.get_version_key(namespace, scope)

        cache.add(key, cls.DEFAULT_VERSION, timeout=None)
        version = cache.get(key)
        if version is None:
            return -1
        return version

    @classmethod
    def increment_version(cls, namespace, scope):
        try:
            key = cls.get_version_key(namespace, scope)

            cache.add(key, cls.DEFAULT_VERSION, timeout=None)
            version = cache.incr(key)

            logger.info(
                "Cache version incremented",
                extra={
                    "event": "cache_version_incremented",
                    "namespace": namespace,
                    "scope": scope,
                    "version": version,
                }
            )

            return version
        except RedisError as e:
            logger.exception(
                "Cache version not incremented",
                extra={
                    "event": "cache_version_not_incremented",
                    "namespace": namespace,
                    "scope": scope,
                }
            )
            with transaction.atomic():
                cache_task = CacheInvalidationOutbox.objects.select_for_update().filter(namespace=namespace,
                                                                                        scope=scope).first()
                if cache_task:
                    cache_task.last_error = str(e)
                    cache_task.save(update_fields=["last_error"])
                else:
                    CacheInvalidationOutbox.objects.create(namespace=namespace, scope=scope, last_error=str(e))
            logger.info(
                "Cache invalidation saved in db as a task",
                extra={
                    "event": "cache_invalidation_saved_in_db",
                    "namespace": namespace,
                    "scope": scope,
                    "last_error": str(e),
                }
            )

            raise

    @staticmethod
    def is_redis_healthy() -> bool:
        try:
            key = "redis:health_check"
            cache.set(key, "ok", timeout=5)
            return cache.get(key) == "ok"

        except Exception:
            return False
