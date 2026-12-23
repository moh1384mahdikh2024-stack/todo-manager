# To-do Manager

A full-stack task management application built with Django REST Framework and React.

The project provides a RESTful API for managing tasks, organizing them into categories, and handling user accounts. It uses Docker Compose to run the application and its supporting services.

## Features

### Authentication & Account Management
- User registration and login using email and password.
- JWT-based authentication.
- Access and refresh token management.
- Email verification.
- Password change and password reset.
- User profile management.
- Account deletion.

### Task Management
- Create, retrieve, update, and delete tasks.
- Organize tasks using categories.
- Set task priorities.
- Manage task statuses.
- Set task start dates and due dates.
- Filter and order tasks.
- Automatic task status updates based on configured dates.

### Category Management
- Create and manage personal categories.
- Assign colors and descriptions to categories.
- Default category support.
- User-specific category management.

### Infrastructure
- Redis-based caching.
- Cache invalidation handling.
- Background task processing with Celery.
- Scheduled tasks with Celery Beat.
- PostgreSQL database.
- Docker-based development environment.

## Tech Stack

### Backend
- Python
- Django
- Django REST Framework
- Simple JWT
- Django Filter
- drf-spectacular
- Celery

### Frontend
- React
- TypeScript
- Vite

### Infrastructure
- PostgreSQL
- Redis
- RabbitMQ
- Docker
- Docker Compose

## Project Structure

```text
todo-manager/
├── backend/
│   ├── apps/
│   │   ├── accounts/
│   │   ├── categories/
│   │   ├── tasks/
│   │   ├── notifications/
│   │   └── common/
│   ├── config/
│   ├── manage.py
│   ├── pyproject.toml
│   └── schema.yml
│
├── frontend/
│   ├── src/
│   ├── package.json
│   └── ...
│
├── docker-compose.yml
├── .env.example
└── README.md
```

## Getting Started

### Prerequisites

Make sure you have the following tools installed:

- Docker
- Docker Compose

### 1. Clone the Repository

```bash
git clone https://github.com/moh1384mahdikh2024-stack/todo-manager.git

cd todo-manager
```

### 2. Configure Environment Variables

Create a `.env` file in the project root:

```bash
cp .env.example .env
```

Update the environment variables in `.env` with your own configuration.

At minimum, configure:

- Django secret key.
- PostgreSQL credentials.
- Email SMTP credentials.
- Frontend URL.
- RabbitMQ credentials.

Make sure to use secure credentials and never commit your actual `.env` file.

### 3. Build and Start the Services

```bash
docker compose up --build -d
```

This command builds the application images and starts the services defined in Docker Compose.

### 4. Apply Database Migrations

```bash
docker compose exec backend uv run python manage.py migrate
```

### 5. Create a Superuser (Optional)

```bash
docker compose exec backend uv run python manage.py createsuperuser
```

## Application URLs

| Service | URL |
|---|---|
| Backend API | http://localhost:8000 |
| Swagger UI | http://localhost:8000/api/docs/ |
| ReDoc | http://localhost:8000/api/redoc/ |
| OpenAPI Schema | http://localhost:8000/api/schema/ |
| Django Admin | http://localhost:8000/admin/ |
| Frontend | http://localhost:5173 |
| RabbitMQ Management | http://localhost:15672 |

## API Overview

The API is versioned under `/api/v1/`.

| Resource | Base Endpoint |
|---|---|
| Authentication | `/api/v1/auth/` |
| Categories | `/api/v1/categories/` |
| Tasks | `/api/v1/tasks/` |

For detailed endpoint information, request parameters, serializers, and response schemas, visit the Swagger documentation.

## Development

### Backend Commands

Run Django management commands inside the backend container:

```bash
docker compose exec backend uv run python manage.py <command>
```

For example:

```bash
docker compose exec backend uv run python manage.py check
```

### Generate or Validate API Schema

```bash
docker compose exec backend uv run python manage.py spectacular --file schema.yml --validate
```

### Run Tests

```bash
docker compose exec backend uv run pytest
```

### View Service Logs

```bash
docker compose logs -f backend
```

To view logs for all services:

```bash
docker compose logs -f
```

## Documentation

Additional technical documentation will be available in the `docs/` directory.

- Architecture
- Authentication
- API Reference
- Task Management
- Caching
- Background Processing

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.