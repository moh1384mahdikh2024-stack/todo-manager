# Caching Architecture

This document describes the caching architecture implemented in the To-do Manager API.

The application uses Redis as its caching backend and provides reusable mixins and services to handle caching and cache invalidation across different API endpoints.

## 1. Overview

The caching system is designed to:

- Reduce unnecessary database queries.
- Improve API response times.
- Isolate cached data between users.
- Support global and user-specific cache scopes.
- Automatically invalidate cached data after database changes.
- Handle Redis failures without unnecessarily interrupting API operations.
- Provide a fallback mechanism for cache invalidation when Redis is unavailable.

The caching implementation is located in:

```text
apps/common/caching/
├── __init__.py
├── keys.py
├── mixins.py
├── models.py
├── services.py
└── tasks.py
```

## 2. Caching Components

The caching system consists of the following components:

| Component | Responsibility |
|---|---|
| `CachedReadMixin` | Caches list and retrieve API responses |
| `CacheInvalidationMixin` | Invalidates cached data after database changes |
| `CacheService` | Manages cache versions and Redis operations |
| `CacheKeyGenerator` | Generates cache keys |
| `CacheInvalidationOutbox` | Stores failed cache invalidation operations |
| Celery tasks | Processes pending invalidation operations |

## 3. CachedReadMixin

`CachedReadMixin` provides reusable caching functionality for DRF ViewSets.

It overrides the `list()` and `retrieve()` methods to cache successful responses.

### Configuration

The mixin provides the following configurable attributes:

| Attribute | Default | Description |
|---|---|---|
| `cache_namespace` | `None` | Identifies the cache namespace |
| `cache_scope` | `"user"` | Defines the cache isolation scope |
| `cache_timeout` | `900` | Cache expiration time in seconds |
| `cache_object_permission` | `False` | Determines whether object permissions should be checked before retrieving cached objects |

A ViewSet must define a cache namespace before using the caching functionality.

Example:

```python
class CategoryViewSet(
    CacheInvalidationMixin,
    CachedReadMixin,
    ModelViewSet,
):
    cache_namespace = "categories"
    cache_scope = "user"
    cache_timeout = 900
```

### 3.1 Cache Scope

Cache scope determines how cached data is isolated.

The implementation supports two built-in scopes:

**Global scope**

```python
cache_scope = "global"
```

The cache is shared across users.

**User scope**

```python
cache_scope = "user"
```

Each authenticated user receives a separate cache scope.

For example:

```text
user:550e8400-e29b-41d4-a716-446655440000
user:7c9e6679-7425-40de-944b-e07fc1f90ae7
```

This prevents one user's cached responses from being returned to another user.

Custom scopes can also be implemented by overriding the relevant scope-generation method.

### 3.2 Cache Identifier

The mixin uses different identifiers depending on the requested action:

| Action | Identifier |
|---|---|
| List | `all` |
| Retrieve | Object lookup value |

For example, retrieving a category uses its UUID as the cache identifier.

### 3.3 Query Parameter Fingerprinting

Query parameters are included in cache key generation.

This ensures that different filtered, ordered, or paginated requests do not accidentally share the same cached response.

For example:

```text
?priority=3
?priority=2
?status=1
?page=2
```

These requests generate different cache keys when their query parameters differ.

### 3.4 Cache Read Flow

The caching process follows this sequence:

1. The request reaches the ViewSet.
2. The mixin generates the appropriate cache key.
3. Redis is checked for an existing cached response.
4. If a valid cached response exists, it is returned.
5. If no cached response exists, the original ViewSet method is executed.
6. Successful HTTP 200 responses are stored in Redis.
7. The response is returned to the client.

Only successful responses with HTTP status code `200` are cached.

The implementation does not cache unsuccessful responses or missing objects.

### 3.5 Object Permission Handling

By default:

```python
cache_object_permission = False
```

This allows the mixin to return cached retrieve responses without calling `get_object()` first.

If object-level permission checks must be performed before returning a cached object, the setting can be enabled:

```python
cache_object_permission = True
```

In this configuration, `get_object()` is called before the cache lookup.

This provides an additional permission check but may require a database query.

## 4. Cache Key Architecture

Cache keys are generated using the `CacheKeyGenerator` component.

A cache key identifies a specific cached response based on its namespace, scope, version, action, object identifier, and request parameters.

The cache version is managed separately by `CacheService`.

The version key follows this structure:

```text
cache:version:{namespace}:{scope}
```

For example:

```text
cache:version:categories:user:550e8400-e29b-41d4-a716-446655440000
```

Versioning allows the application to invalidate previously cached responses without needing to delete every cached key individually.

When the version changes, previously generated cache keys are no longer used.

## 5. CacheService

`CacheService` is responsible for managing cache versions.

### 5.1 Default Version

The service defines:

```python
DEFAULT_VERSION = 1
```

When a cache version does not exist, the service initializes it using the default version.

### 5.2 Getting the Current Version

The `get_version()` method:

1. Generates the version key.
2. Attempts to initialize it using `cache.add()`.
3. Retrieves the current version from Redis.
4. Returns the current version.

If the version cannot be retrieved and Redis returns `None`, the service returns `-1`.

### 5.3 Incrementing the Cache Version

The `increment_version()` method increments the version associated with a namespace and scope.

For example:

```text
Before:
cache:version:categories:user:<user_id> = 1

After:
cache:version:categories:user:<user_id> = 2
```

After incrementing the version, previously cached responses become unreachable through the new cache keys.

This approach avoids deleting individual cached responses.

### 5.4 Redis Failure Handling

If a Redis operation fails during version incrementing:

1. The error is logged.
2. A database transaction is started.
3. The application attempts to find an existing outbox record.
4. If a record exists, its error information is updated.
5. Otherwise, a new outbox record is created.
6. The original Redis error is raised again.

This ensures that failed invalidation operations can be retried later.

## 6. CacheInvalidationMixin

`CacheInvalidationMixin` handles automatic cache invalidation after database modifications.

It supports the following operations:

- Create
- Update
- Delete

### 6.1 Create

After a successful object creation, the mixin schedules cache invalidation for the relevant scope.

### 6.2 Update

During an update:

1. The old invalidation scopes are collected.
2. The original update operation is executed.
3. The new invalidation scopes are collected.
4. Both sets of scopes are combined.
5. Cache invalidation is scheduled.

Collecting both old and new scopes is useful when an object's ownership or cache scope changes.

### 6.3 Delete

Before deleting an object, the mixin collects the relevant invalidation scopes.

After the deletion operation, cache invalidation is scheduled for those scopes.

### 6.4 Transaction.on_commit()

Cache invalidation is scheduled using Django's `transaction.on_commit()`.

This means the invalidation callback runs only after the database transaction has successfully committed.

Example:

```python
transaction.on_commit(
    lambda: self.invalidate_cache(scopes)
)
```

This prevents cache invalidation from running before the corresponding database changes are committed.

## 7. CacheInvalidationOutbox

The application uses a database-backed outbox mechanism to handle cache invalidation failures.

The model is:

```python
CacheInvalidationOutbox
```

It stores invalidation operations that could not be completed because Redis was unavailable.

### Model Fields

| Field | Description |
|---|---|
| `namespace` | Cache namespace |
| `scope` | Cache scope |
| `created_at` | Record creation timestamp |
| `last_error` | Last recorded Redis error |

A unique constraint is defined for the combination of:

```text
namespace + scope
```

This prevents duplicate outbox records for the same invalidation target.

If another invalidation attempt fails for an existing record, its error information is updated instead of creating another record.

## 8. Background Cache Invalidation

Celery Beat periodically checks whether pending cache invalidation records exist.

The configured schedule runs the following task every 5 seconds:

```text
check_cache_exists_in_db
```

### 8.1 Checking Pending Records

The task:

1. Checks whether the outbox table contains records.
2. Checks Redis availability.
3. If Redis is healthy, dispatches the outbox processing task.

### 8.2 Processing Outbox Records

The following Celery task processes pending records:

```text
invalidate_cache_outbox
```

For each record:

1. The task attempts to increment the corresponding cache version.
2. If the operation succeeds, the outbox record is deleted.
3. If Redis is still unavailable, the record remains available for a future retry.

The task uses automatic retries with exponential backoff and jitter.

### 8.3 Retry Configuration

| Setting | Value |
|---|---|
| Maximum retries | 3 |
| Retry backoff | Enabled |
| Retry jitter | Enabled |

This mechanism provides a recovery path for cache invalidation operations that fail because of temporary Redis failures.

## 9. Redis Health Check

`CacheService` provides an `is_redis_healthy()` method.

The method:

1. Writes a temporary health-check value to Redis.
2. Attempts to retrieve the value.
3. Returns `True` if the operation succeeds.
4. Returns `False` if an exception occurs.

The health check is used before dispatching the outbox processing task.

## 10. Redis Failure Behavior

The caching system is designed to degrade gracefully when Redis is unavailable.

### Read Operations

If Redis fails during a cache lookup:

- The caching layer bypasses the cache.
- The original ViewSet method is executed.
- The API attempts to retrieve the response from the database.

### Cache Write Operations

If Redis fails while storing a response:

- The error is logged.
- The original API response is still returned.

### Cache Invalidation Operations

If Redis fails while incrementing a cache version:

- The failed invalidation is recorded in the database outbox.
- The error is logged.
- Celery Beat periodically checks for pending records.
- The invalidation is retried when Redis becomes available.

This approach prevents temporary Redis failures from unnecessarily interrupting normal API operations.

## 11. Current Cache Integration

The caching infrastructure is designed to be reusable across different applications.

Current ViewSet integrations include:

| ViewSet | Cache Namespace | Scope |
|---|---|---|
| `CategoryViewSet` | `categories` | User |
| `TaskViewSet` | `tasks` | User |

Both ViewSets use the caching and invalidation mixins to handle read caching and database-change invalidation.

## 12. Design Principles

The caching architecture follows these principles:

- **Reusability:** Caching functionality is implemented through reusable mixins and services.
- **Isolation:** User-specific cache scopes prevent data leakage between users.
- **Version-based invalidation:** Cache versions invalidate old responses without deleting individual keys.
- **Transaction awareness:** Cache invalidation is scheduled after successful database commits.
- **Failure tolerance:** Redis failures do not unnecessarily interrupt normal API reads and writes.
- **Recovery:** Failed invalidation operations are stored in the database and retried asynchronously.
- **Configurability:** Cache namespaces, scopes, and expiration times can be customized for different ViewSets.

---

**Related Documentation**

- [Project Architecture](architecture.md)
- [Authentication](authentication.md)
- [API Reference](../README.md)