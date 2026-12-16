import logging
from celery import shared_task
from django.db import transaction
from redis.exceptions import RedisError
from django.core.cache import cache

from .models import CacheInvalidationOutbox
from .services import CacheService

logger = logging.getLogger(__name__)


@shared_task(autoretry_for=(Exception,), retry_backoff=True, retry_jitter=True,
             retry_kwargs={'max_retries': 3})
def invalidate_cache_outbox():
    cache_outbox = CacheInvalidationOutbox.objects.all()
    for cache_outbox in cache_outbox:
        try:

            CacheService.increment_version(cache_outbox.namespace, cache_outbox.scope)
            cache_outbox.delete()
        except RedisError:
            logger.exception(
                "invalidate_cache_outbox celery task failed due to redis error",
                extra={
                    "event": "invalidate_cache_outbox_failed",
                    "namespace": cache_outbox.namespace,
                    "scope": cache_outbox.scope,
                }
            )
            raise


@shared_task
def check_cache_exists_in_db():
    is_task_exists = CacheInvalidationOutbox.objects.exists()
    if is_task_exists:
        if CacheService.is_redis_healthy():
            invalidate_cache_outbox.delay()
