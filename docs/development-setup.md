# Development Setup

This document explains how to set up and run the To-do Manager project in a local development environment.

The project uses Docker Compose to manage the backend, frontend, database, cache, and background processing services.

## 1. Prerequisites

Make sure the following tools are installed:

- Docker
- Docker Compose

Docker Compose V2 is required.

You can verify your installations using:

```bash
docker --version
docker compose version
```

## 2. Clone the Repository

Clone the repository:

```bash
git clone https://github.com/moh1384mahdikh2024-stack/todo-manager.git
```

Navigate to the project directory:

```bash
cd todo-manager
```

## 3. Project Structure

The main project structure is:

```text
todo-manager/
├── backend/
│   ├── apps/
│   ├── config/
│   ├── manage.py
│   ├── Dockerfile
│   └── pyproject.toml
│
├── frontend/
│   ├── src/
│   ├── package.json
│   └── Dockerfile
│
├── docker-compose.yml
├── .env.example
└── README.md
```

## 4. Environment Configuration

Create an environment file from the provided example:

```bash
cp .env.example .env
```

Open the `.env` file and configure the required environment variables.

### Django Configuration

```env
SECRET_KEY=your_secure_django_secret_key
```

Use a secure and unique secret key.

### PostgreSQL Configuration

```env
POSTGRES_DB=todo_db
POSTGRES_USER=todo_user
POSTGRES_PASSWORD=your_strong_database_password

DB_HOST=db
DB_PORT=5432
```

### Redis Configuration

```env
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_CACHE_DB=1
```

### Email Configuration

The application uses SMTP for email delivery.

Example configuration:

```env
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend

EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False

EMAIL_HOST_USER=your_email@gmail.com
EMAIL_HOST_PASSWORD=your_email_app_password

DEFAULT_FROM_EMAIL=your_email@gmail.com
```

Replace these values with your own SMTP credentials.

### Frontend Configuration

```env
FRONTEND_URL=http://localhost:5173
```

This variable is used when generating frontend links, including password-reset links.

### RabbitMQ Configuration

```env
RABBITMQ_DEFAULT_USER=celery
RABBITMQ_DEFAULT_PASS=your_strong_rabbitmq_password

CELERY_BROKER_URL=amqp://celery:your_strong_rabbitmq_password@rabbitmq:5672//
```

Make sure the RabbitMQ credentials in the broker URL match the configured RabbitMQ username and password.

**Important:** Never commit your actual `.env` file or expose sensitive credentials in the repository.

## 5. Build and Start the Services

Build the Docker images and start all services:

```bash
docker compose up --build -d
```

This command starts the following services:

| Service | Responsibility |
|---|---|
| `backend` | Django REST API |
| `frontend` | React development server |
| `db` | PostgreSQL database |
| `redis` | Cache and Celery result backend |
| `rabbitmq` | Celery message broker |
| `celery` | Background task worker |
| `celery-beat` | Periodic task scheduler |

To check the running containers:

```bash
docker compose ps
```

## 6. Database Setup

After the services have started, apply database migrations:

```bash
docker compose exec backend uv run python manage.py migrate
```

To create an administrator account:

```bash
docker compose exec backend uv run python manage.py createsuperuser
```

The Django admin panel will be available at:

```text
http://localhost:8000/admin/
```

## 7. Application URLs

Once the services are running, the application endpoints are available at:

| Service | URL |
|---|---|
| Backend API | http://localhost:8000 |
| Frontend | http://localhost:5173 |
| Swagger UI | http://localhost:8000/api/docs/ |
| ReDoc | http://localhost:8000/api/redoc/ |
| OpenAPI Schema | http://localhost:8000/api/schema/ |
| Django Admin | http://localhost:8000/admin/ |
| RabbitMQ Management | http://localhost:15672 |

RabbitMQ Management credentials are the username and password configured in the environment file.

## 8. Backend Development

The backend runs inside the `backend` Docker container.

Django management commands can be executed using:

```bash
docker compose exec backend uv run python manage.py <command>
```

### Run Django System Checks

```bash
docker compose exec backend uv run python manage.py check
```

### Create Migrations

```bash
docker compose exec backend uv run python manage.py makemigrations
```

### Apply Migrations

```bash
docker compose exec backend uv run python manage.py migrate
```

### Open Django Shell

```bash
docker compose exec backend uv run python manage.py shell
```

### Run Tests

```bash
docker compose exec backend uv run pytest
```

## 9. API Documentation

The project uses `drf-spectacular` to generate an OpenAPI schema.

The schema can be generated and validated using:

```bash
docker compose exec backend uv run python manage.py spectacular --file schema.yml --validate
```

The generated schema can be accessed through:

```text
http://localhost:8000/api/schema/
```

Interactive API documentation is available through Swagger UI and ReDoc.

## 10. Frontend Development

The frontend is built with React, TypeScript, and Vite.

The frontend Docker service runs the Vite development server.

To access the frontend:

```text
http://localhost:5173
```

The frontend source code is located in:

```text
frontend/src/
```

Frontend dependencies are managed through npm.

## 11. Background Services

The project uses separate containers for Celery Worker and Celery Beat.

### Celery Worker

The worker executes asynchronous tasks.

To view its logs:

```bash
docker compose logs -f celery
```

### Celery Beat

Beat schedules periodic tasks.

To view its logs:

```bash
docker compose logs -f celery-beat
```

### RabbitMQ

RabbitMQ handles task messages.

Its management interface is available at:

```text
http://localhost:15672
```

## 12. Viewing Logs

To view logs for all services:

```bash
docker compose logs -f
```

To view logs for a specific service:

```bash
docker compose logs -f backend
```

Other examples:

```bash
docker compose logs -f frontend
docker compose logs -f db
docker compose logs -f redis
docker compose logs -f rabbitmq
```

## 13. Stopping the Application

To stop all running services:

```bash
docker compose down
```

To stop services and remove their associated volumes:

```bash
docker compose down -v
```

**Warning:** The second command removes persistent Docker volumes, including the PostgreSQL database data. Use it only when you intentionally want to delete the stored data.

## 14. Troubleshooting

### Check Container Status

```bash
docker compose ps
```

### Restart a Specific Service

```bash
docker compose restart backend
```

### Rebuild the Backend

```bash
docker compose up --build -d backend
```

### Inspect Backend Logs

```bash
docker compose logs -f backend
```

### Check Database Connectivity

```bash
docker compose exec backend uv run python manage.py check
```

If a service fails to start, inspect its logs and verify the corresponding environment variables.

### Python Version Compatibility

The backend dependency configuration specifies:

```toml
requires-python = ">=3.14"
```

However, the current backend Dockerfile uses:

```dockerfile
FROM python:3.12-slim
```

These versions should be aligned to avoid Python interpreter compatibility issues during dependency installation and execution.

## 15. Development Notes

- Keep environment-specific configuration inside `.env`.
- Do not commit credentials or secrets.
- Run database migrations after model changes.
- Use the Django system check before committing backend changes.
- Validate the OpenAPI schema after modifying API serializers or views.
- Check Celery Worker and Beat logs when debugging background tasks.
- Keep Docker volumes when restarting the development environment unless database reset is intentional.

---

**Related Documentation**

- [Project Architecture](architecture.md)
- [Authentication](authentication.md)
- [Caching](caching.md)
- [Background Tasks](background-tasks.md)