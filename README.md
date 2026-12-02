# Task Management REST API

![CI](https://github.com/<your-username>/task-management-api/actions/workflows/ci.yml/badge.svg)

A REST API for managing tasks, built with **Django REST Framework** and **MySQL**.
It features JWT authentication, role-based permissions, pagination/filtering, strict input
validation, a pytest suite that runs on every push via **GitHub Actions**, and a **Docker** setup.

**Live demo / API docs:** _add your deployed URL here after deploying (see [Deployment](#deployment))_

## Features

- **JWT authentication** (SimpleJWT): register, login, refresh, logout (refresh-token blacklist), `me` profile
- **Role-based access control**: `admin`, `manager`, `member` (see matrix below)
- **Pagination** (`?page=&page_size=`, max 100), **filtering** (status, priority, assignee, due-date range),
  **search** and **ordering**
- **Input validation**: trimmed/min-length titles, no past due dates, choice validation, password strength rules,
  case-insensitive unique emails, active-assignee check
- **Interactive API docs** (OpenAPI 3 via drf-spectacular): `/api/docs/` (Swagger) and `/api/redoc/`
- **Tests**: 60+ pytest tests (unit + integration), ~99% coverage of app code
- **CI**: GitHub Actions runs lint, migration check and tests against a real MySQL 8 service, then builds the Docker image
- **Docker**: `docker compose up` starts MySQL + the API (gunicorn, WhiteNoise for static files)

## Roles and permissions

| Action                              | member                       | manager | admin |
|-------------------------------------|------------------------------|---------|-------|
| Register / log in                   | yes                          | yes     | yes   |
| List / read tasks                   | only own or assigned         | all     | all   |
| Create task                         | yes (assign to self only)    | yes (assign to anyone) | yes |
| Update task                         | own or assigned              | all     | all   |
| Delete task                         | only tasks they **own**      | all     | all   |
| List / read users                   | no                           | yes     | yes   |
| Change a user's role / deactivate   | no                           | no      | yes (not themselves) |

Anyone can self-register, but always as `member`: the role cannot be supplied by the client.
Tasks a member isn't allowed to see return **404**, not 403, so their existence isn't leaked.

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/auth/register/` | Create an account |
| POST | `/api/auth/token/` | Login -> `access` + `refresh` tokens |
| POST | `/api/auth/token/refresh/` | Get a new access token (refresh tokens rotate) |
| POST | `/api/auth/logout/` | Revoke a refresh token |
| GET/PATCH | `/api/auth/me/` | Own profile |
| GET/POST | `/api/tasks/` | List (paginated) / create tasks |
| GET/PUT/PATCH/DELETE | `/api/tasks/{id}/` | Retrieve / update / delete a task |
| GET | `/api/users/` | List users (manager, admin) |
| GET/PATCH | `/api/users/{id}/` | Read user / change role (admin) |
| GET | `/health/` | Health check (verifies DB connectivity) |
| GET | `/api/docs/` | Swagger UI |

Task query parameters: `status`, `priority`, `assignee`, `owner`, `due_before`, `due_after`,
`search`, `ordering` (e.g. `-due_date`), `page`, `page_size`.

## Quick start with Docker

```bash
cp .env.example .env          # then edit the "change-me" values
docker compose up --build
```

The API is now at <http://localhost:8000> and the docs at <http://localhost:8000/api/docs/>.
With `SEED_DEMO_DATA=true` (the default in `.env.example`) three demo accounts are created:
`demo_admin`, `demo_manager`, `demo_member` (password = `DEMO_PASSWORD` from your `.env`).

Try it:

```bash
# log in
curl -s -X POST http://localhost:8000/api/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"username": "demo_manager", "password": "<DEMO_PASSWORD>"}'

# use the access token
curl -s "http://localhost:8000/api/tasks/?status=todo&ordering=due_date" \
  -H "Authorization: Bearer <access-token>"

# create a task
curl -s -X POST http://localhost:8000/api/tasks/ \
  -H "Authorization: Bearer <access-token>" -H "Content-Type: application/json" \
  -d '{"title": "Write README", "priority": "high", "due_date": "2030-01-31"}'
```

## Local development (without Docker)

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt                    # needs libmysqlclient-dev / pkg-config for mysqlclient

# Option A: quick start with SQLite
export DB_ENGINE=sqlite DJANGO_DEBUG=true
# Option B: MySQL (set MYSQL_DATABASE, MYSQL_USER, MYSQL_PASSWORD, MYSQL_HOST, MYSQL_PORT)

python manage.py migrate
python manage.py seed_demo          # optional demo data
python manage.py createsuperuser    # superusers automatically get the admin role
python manage.py runserver
```

## Running the tests

```bash
DB_ENGINE=sqlite DJANGO_DEBUG=true pytest --cov=accounts --cov=tasks
```

To run against MySQL, export the `MYSQL_*` variables for a user that is allowed to create the
`test_<database>` database (CI uses `root`). Lint with `ruff check .`.

CI (`.github/workflows/ci.yml`) runs on every push and pull request: ruff -> migration check ->
pytest against a MySQL 8 service container -> Docker image build.

## Deployment

The image is stateless and configured through environment variables, so it runs on any container host
(Render, Railway, Fly.io, a VPS, ...). You need:

1. A MySQL 8 database (managed add-on or your own) and its connection details in `MYSQL_*`.
2. These variables: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=false`, `DJANGO_ALLOWED_HOSTS=<your-domain>`,
   `DJANGO_CSRF_TRUSTED_ORIGINS=https://<your-domain>`, `DJANGO_HTTPS=true`.
3. Optionally `SEED_DEMO_DATA=true` and `DEMO_PASSWORD` so visitors can log in to the demo.

The container runs migrations and `collectstatic` on start, then serves with gunicorn on port 8000.
Point the platform's health check at `/health/`.

> Only enable `SEED_DEMO_DATA` on a demo deployment: the demo accounts (including an admin) use a shared password.

## Project structure

```
config/        Django settings, root URLs, WSGI/ASGI
accounts/      Custom User (roles), auth endpoints, permissions, user admin endpoints, seed_demo command
tasks/         Task model, serializer validation, filters, pagination, viewset
tests/         pytest suite (auth, tasks, users, platform)
.github/       CI workflow
Dockerfile, docker-compose.yml, docker-entrypoint.sh
```

## Design notes

- Custom `User` model from day one (unique email + `role`) to avoid painful migrations later.
- Authorization is enforced in two layers: the queryset limits what a member can *see*, and
  `TaskPermission` limits what they can *do* on an object.
- Refresh-token rotation + blacklist, so logout is real and stolen refresh tokens are short-lived.
- Settings read everything from environment variables; the app refuses to start in production mode
  with the default insecure secret key.

## Possible improvements

- Rate limiting on auth endpoints, task comments/attachments, email verification and password reset,
  and a multi-stage Docker build.

## License

MIT
