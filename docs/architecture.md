# Architecture

## 1. Overview

To-do Manager is a RESTful application built with Django and Django REST Framework (DRF).

The backend follows a modular architecture in which application responsibilities are separated into dedicated Django apps. Each app manages a specific domain, while shared functionality such as caching, common models, and permissions is provided through the `common` app.

The main architectural components are:

- **Models:** Define database structures and relationships.
- **Serializers:** Handle request validation and response representation.
- **Views and ViewSets:** Handle HTTP requests and coordinate application operations.
- **Selectors:** Encapsulate database query logic.
- **Services:** Encapsulate reusable business operations.
- **Mixins:** Provide reusable functionality across multiple views.
- **Celery:** Executes background tasks and scheduled operations.

The general request flow is:

```text
                    Client
                      |
                      v
                  HTTP Request
                      |
                      v
               Django URL Router
                      |
                      v
                View / ViewSet
                      |
           +----------+----------+
           |          |          |
           v          v          v
       Serializer  Selector   Service
           |          |          |
           |          v          |
           |       Database      |
           |                     |
           +----------+----------+
                      |
                      v
                HTTP Response
```

This diagram represents the general responsibilities of the components. The exact execution path depends on the endpoint.

---

## 2. Project Structure

The backend is organized into the following main directories:

```text
backend/
├── apps/
│   ├── accounts/
│   ├── categories/
│   ├── tasks/
│   ├── common/
│   │   ├── caching/
│   │   ├── permissions.py
│   │   ├── models.py
│   │   └── validators.py
│   └── notifications/
│
├── config/
│   ├── settings.py
│   ├── urls.py
│   └── celery.py
│
├── manage.py
└── pyproject.toml
```

### Application Responsibilities

| Application | Responsibility |
|---|---|
| `accounts` | User accounts, authentication, profiles, email verification, and password management |
| `categories` | Category management |
| `tasks` | Task management, priorities, statuses, and task-related operations |
| `common` | Shared models, permissions, validators, and reusable functionality |
| `common.caching` | Cache management and cache invalidation |
| `notifications` | Reserved application for notification-related functionality |

---

## 3. Shared Model Architecture

The project uses abstract base models to avoid repeating common fields across database models.

These models are defined in:

`apps/common/models.py`

### UUIDModel

Provides a UUID primary key:

```python
class UUIDModel(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    class Meta:
        abstract = True
```

Using UUIDs instead of automatically incrementing integer IDs provides globally unique identifiers and avoids exposing sequential database identifiers through API endpoints.

### TimestampModel

Provides creation and update timestamps:

```python
class TimestampModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
```

### UUIDTimestampModel

Combines both models:

```python
class UUIDTimestampModel(UUIDModel, TimestampModel):
    class Meta:
        abstract = True
```

Models that inherit from this class automatically receive:

- `id`
- `created_at`
- `updated_at`

For example, `User`, `Profile`, `Category`, and `Task` use this shared model architecture.

---

## 4. Application Layers

### 4.1 Models

Models define the application's database structure, relationships, constraints, and model-level behavior.

Examples:

- `User` and `Profile` in the accounts application.
- `Category` in the categories application.
- `Task` and `SubTask` in the tasks application.

The models are responsible for representing domain data and enforcing database-level constraints.

For example, categories have a uniqueness constraint on the combination of `owner` and `name`. Another constraint ensures that each user can have only one default category.

### 4.2 Serializers

Serializers are responsible for converting between Python objects and JSON-compatible representations.

They also validate incoming request data before the application performs database operations.

The project uses serializers for operations such as:

- User registration and login.
- Profile updates.
- Category creation and modification.
- Task creation and modification.
- Task status transitions.

Serializers may also contain validation logic when a particular operation requires additional rules.

### 4.3 Views and ViewSets

Views are responsible for handling HTTP requests and coordinating the appropriate application components.

The project uses DRF generic views and `ModelViewSet` where appropriate.

For example:

- Authentication endpoints are implemented using API views and generic views.
- Category operations are handled by `CategoryViewSet`.
- Task operations are handled by `TaskViewSet`.

ViewSets also integrate reusable components such as caching, cache invalidation, filtering, and permissions.

### 4.4 Selectors

Selectors encapsulate database query logic.

Instead of placing every database query directly inside views, the project uses selectors to keep query-related responsibilities separate.

Examples include:

```text
apps/accounts/selectors.py
apps/categories/selectors.py
apps/tasks/selectors.py
```

For example, `CategoryViewSet` delegates its queryset retrieval to `CategorySelector`.

This separation makes database query logic easier to reuse, maintain, and test.

### 4.5 Services

Services encapsulate application operations that should be reusable independently of a particular HTTP endpoint.

Examples include:

- User-related operations in `UserService`.
- Email verification in `EmailVerificationService`.
- Password reset operations in `ResetPasswordTokenService`.
- Cache version management in `CacheService`.

This approach prevents views from becoming responsible for every detail of business operations.

---

## 5. Authentication Architecture

Authentication is based on email and password.

The custom user model extends Django's `AbstractUser` and uses email as its authentication identifier.

```python
USERNAME_FIELD = "email"
```

The API uses JSON Web Tokens (JWT) through Simple JWT.

### Token Configuration

| Setting | Value |
|---|---|
| Authentication | JWT |
| Token type | Bearer |
| Access token lifetime | 15 minutes |
| Refresh token lifetime | 7 days |
| Refresh token rotation | Enabled |
| Refresh token blacklist after rotation | Enabled |

### Authentication Flow

```text
Client
  |
  | Email + Password
  v
Login Endpoint
  |
  v
Login Serializer
  |
  v
JWT Authentication
  |
  v
Access Token + Refresh Token
  |
  v
Client
```

For authenticated requests, the client sends the access token:

```http
Authorization: Bearer <access_token>
```

The backend validates the token before allowing access to protected endpoints.

### Account Management

The accounts application also provides endpoints for:

- User registration.
- User login and logout.
- Token refresh.
- Profile retrieval and updates.
- Email verification.
- Password changes.
- Password reset.
- Account deletion.

---

## 6. Permission Architecture

The project uses Django REST Framework permissions to control access to protected resources.

A shared permission class named `IsOwner` is defined in:

`apps/common/permissions.py`

It is used by resources such as categories and tasks to enforce ownership-based access.

The general principle is that authenticated users should only access resources belonging to them.

The querysets are also scoped to the authenticated user through their respective selectors.

This means ownership is addressed at both the queryset and permission levels rather than relying only on the client to provide valid resource identifiers.

---

## 7. Caching Architecture

Caching is implemented using Django's cache framework with Redis as the cache backend.

The reusable caching components are located in:

`apps/common/caching/`

The implementation consists of:

- `CachedReadMixin`
- `CacheInvalidationMixin`
- `CacheService`
- `CacheKeyGenerator`
- `CacheInvalidationOutbox`

### 7.1 Read Caching

`CachedReadMixin` provides reusable caching for read operations.

It currently supports:

- List operations.
- Retrieve operations.

The mixin uses a cache key generated from several components:

```text
Namespace
    +
Scope
    +
Version
    +
Action
    +
Identifier
    +
Query Parameters Fingerprint
```

This allows different operations and query parameter combinations to have separate cache entries.

### 7.2 Cache Scope

The mixin supports two built-in cache scopes:

**User scope**

```text
user:<user_id>
```

Each user's cached data is isolated from other users.

**Global scope**

```text
global
```

The same cache scope is shared across users.

Custom scope strategies can be implemented by overriding `get_cache_scope()`.

### 7.3 Cache Invalidation Strategy

Instead of deleting individual cache entries, the project uses version-based invalidation.

The cache version key follows this format:

```text
cache:version:<namespace>:<scope>
```

For example:

```text
cache:version:tasks:user:123
```

When cached data is invalidated, the corresponding version is incremented.

Because the version is part of the generated cache key, subsequent requests use a different key and therefore do not retrieve entries associated with the previous version.

This avoids having to locate and delete every cached response belonging to a particular scope.

### 7.4 Automatic Invalidation

`CacheInvalidationMixin` integrates invalidation with model operations:

- Create
- Update
- Delete

The mixin uses Django's `transaction.on_commit()` to schedule invalidation after the database transaction has successfully committed.

This prevents invalidation from being executed before the associated database operation is committed.

The mixin also provides `get_invalidation_scopes()` so applications can customize which cache scopes should be invalidated.

### 7.5 Transactional Outbox

Redis may become temporarily unavailable.

To avoid losing invalidation requests when Redis cannot be reached, the project uses a database-backed outbox.

The process works as follows:

```text
Database Operation
       |
       v
Transaction Committed
       |
       v
Cache Invalidation
       |
       v
Redis Available?
       |
    +--+--+
    |     |
   Yes    No
    |     |
    v     v
Increment  Save Invalidation
Version    in Database
    |     |
    |     v
    |  Outbox Record
    |     |
    |     v
    |  Periodic Check
    |     |
    |     v
    |  Redis Available?
    |     |
    |     v
    |  Retry Invalidation
    |     |
    +-----+
       |
       v
  Cache Version Updated
```

The `CacheInvalidationOutbox` model stores:

- Namespace
- Scope
- Creation timestamp
- Last error

A scheduled Celery task checks whether pending outbox records exist. When Redis becomes available, it schedules their invalidation.

This provides a recovery mechanism for failed Redis invalidation operations.

---

## 8. Background Task Architecture

The project uses Celery for background processing and scheduled operations.

The Celery application is configured in:

`config/celery.py`

The application loads its configuration from Django settings and automatically discovers tasks defined in installed Django applications.

### Infrastructure

| Component | Responsibility |
|---|---|
| Celery | Executes background tasks |
| RabbitMQ | Message broker |
| Redis | Celery result backend and application cache |
| Celery Beat | Schedules periodic tasks |
| Celery Worker | Executes queued tasks |

### Task Execution Flow

```text
Django Application
       |
       v
  Celery Task
       |
       v
   RabbitMQ
       |
       v
  Celery Worker
       |
       v
 Task Execution
       |
       v
 Redis Result Backend
```

Celery Beat is used to schedule recurring operations.

The current scheduled operations include:

- Checking the cache invalidation outbox.
- Processing tasks according to their start dates.
- Expiring tasks according to their due dates.

This allows scheduled operations to run independently of incoming HTTP requests.

---

## 9. Database and Infrastructure

The project uses PostgreSQL as its primary database.

The infrastructure is containerized using Docker Compose.

The main services are:

| Service | Purpose |
|---|---|
| Backend | Django REST API |
| Database | PostgreSQL |
| Redis | Application cache and Celery result backend |
| RabbitMQ | Celery message broker |
| Celery Worker | Background task execution |
| Celery Beat | Periodic task scheduling |
| Frontend | React application |

Docker Compose manages service configuration, networking, and persistent volumes.

---

## 10. Design Principles

The backend architecture follows these general principles:

### Separation of Concerns

Each component has a specific responsibility.

For example, selectors handle query logic, services handle reusable application operations, and serializers handle request validation and representation.

### Reusability

Common functionality is implemented once and reused across applications.

Examples include:

- Abstract base models.
- Ownership permissions.
- Read caching.
- Cache invalidation.
- Cache version management.

### User Data Isolation

User-owned resources are queried through user-scoped selectors, and the caching architecture supports user-specific cache scopes.

### Transaction Awareness

Operations that depend on successful database commits use `transaction.on_commit()` where appropriate.

### Fault Tolerance

The cache invalidation outbox provides a recovery mechanism when Redis is temporarily unavailable.

### Maintainability

The modular application structure makes it easier to extend individual domains without placing all application logic inside a single Django app.

---

## 11. Future Extensions

The architecture can be extended with additional functionality without requiring a complete redesign.

Potential extensions include:

- Notification processing.
- Additional background tasks.
- More advanced caching strategies.
- Additional API modules.
- Expanded automated testing.