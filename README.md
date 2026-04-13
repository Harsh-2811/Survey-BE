# Survey Platform — Backend API

A multi-tenant survey platform backend built with Django REST Framework. Organizations register users who can build, publish, and analyze surveys. Respondents access surveys via public UUID links, and submissions are processed asynchronously with Celery.


## Features

- **True Multi-tenant**: each organization gets a dedicated PostgreSQL schema — data isolation at the database level
- **JWT Authentication**: access/refresh tokens with refresh-token blacklisting on logout
- **Survey Lifecycle**: draft → publish → close workflow
- **Nested Resources**: questions and choices managed under their parent survey
- **Guest Survey Links**: UUID-based anonymous access for respondents
- **Async Processing**: survey responses processed via Celery tasks
- **Rate Limiting**: configurable throttles for anonymous, authenticated, and guest-submit endpoints
- **API Documentation**: auto-generated OpenAPI schema with Swagger UI

## Project Structure

```
backend/
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── celery.py
│   ├── wsgi.py
│   └── asgi.py
├── apps/
│   ├── account/        # User registration, auth, organization management
│   ├── survey/         # Survey, question, and choice CRUD
│   ├── guest/          # Guest (anonymous) survey access and submission
│   └── common/         # Shared abstract models and pagination
└── manage.py
```

## API Endpoints

Base URL: `http://localhost:8000`

---

### 1. Register

`POST /api/accounts/register/`

Auth: **None**

**Request body:**

```json
{
  "email": "user@example.com",
  "password": "securepass123",
  "first_name": "John",
  "last_name": "Doe",
  "org_name": "My Company"
}
```

**Response:** `201 Created`

```json
{
  "access": "eyJhbGciOi...",
  "refresh": "eyJhbGciOi...",
  "user": {
    "id": "uuid",
    "email": "user@example.com",
    "full_name": "John Doe",
    "first_name": "John",
    "last_name": "Doe",
    "organization": {
      "id": "uuid",
      "name": "My Company",
      "slug": "my-company"
    }
  }
}
```

---

### 2. Login (Token Obtain)

`POST /api/accounts/token/`

Auth: **None**

**Request body:**

```json
{
  "email": "user@example.com",
  "password": "securepass123"
}
```

**Response:** `200 OK`

```json
{
  "access": "eyJhbGciOi...",
  "refresh": "eyJhbGciOi..."
}
```

---

### 3. Token Refresh

`POST /api/accounts/token/refresh/`

Auth: **None**

**Request body:**

```json
{
  "refresh": "eyJhbGciOi..."
}
```

**Response:** `200 OK`

```json
{
  "access": "eyJhbGciOi..."
}
```

---

### 4. Logout

`POST /api/accounts/logout/`

Auth: **Bearer token**

**Request body:**

```json
{
  "refresh": "eyJhbGciOi..."
}
```

**Response:** `205 Reset Content` (no body)

---

### 5. Get Current User

`GET /api/accounts/me/`

Auth: **Bearer token**

**Response:** `200 OK`

```json
{
  "id": "uuid",
  "email": "user@example.com",
  "full_name": "John Doe",
  "first_name": "John",
  "last_name": "Doe",
  "organization": {
    "id": "uuid",
    "name": "My Company",
    "slug": "my-company"
  }
}
```

---

### 6. List Surveys

`GET /api/surveys/`

Auth: **Bearer token**

**Query params:** `?status=draft|active|closed` (optional filter)

**Response:** `200 OK` (paginated)

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "uuid",
      "title": "Customer Feedback",
      "description": "Tell us what you think",
      "status": "draft",
      "public_token": "uuid",
      "allow_multiple_submissions": true,
      "published_at": null,
      "closed_at": null,
      "question_count": 5,
      "created_at": "2026-04-13T10:00:00Z",
      "updated_at": "2026-04-13T10:00:00Z"
    }
  ]
}
```

---

### 7. Create Survey

`POST /api/surveys/`

Auth: **Bearer token**

**Request body:**

```json
{
  "title": "Customer Feedback",
  "description": "Tell us what you think",
  "allow_multiple_submissions": true
}
```

**Response:** `201 Created`

```json
{
  "id": "uuid",
  "title": "Customer Feedback",
  "description": "Tell us what you think",
  "status": "draft",
  "public_token": "uuid",
  "allow_multiple_submissions": true,
  "published_at": null,
  "closed_at": null,
  "question_count": 0,
  "created_at": "2026-04-13T10:00:00Z",
  "updated_at": "2026-04-13T10:00:00Z"
}
```

---

### 8. Retrieve Survey (with questions and choices)

`GET /api/surveys/{survey_id}/`

Auth: **Bearer token**

**Response:** `200 OK`

```json
{
  "id": "uuid",
  "title": "Customer Feedback",
  "description": "Tell us what you think",
  "status": "draft",
  "public_token": "uuid",
  "allow_multiple_submissions": true,
  "published_at": null,
  "closed_at": null,
  "questions": [
    {
      "id": "uuid",
      "text": "How satisfied are you?",
      "question_type": "rating",
      "order": 1,
      "is_required": true,
      "config": { "min_rating": 1, "max_rating": 5 },
      "choices": [],
      "created_at": "2026-04-13T10:00:00Z"
    }
  ],
  "created_at": "2026-04-13T10:00:00Z",
  "updated_at": "2026-04-13T10:00:00Z"
}
```

---

### 9. Update Survey

`PATCH /api/surveys/{survey_id}/`

Auth: **Bearer token** | Survey must be in **draft** status

**Request body:** (all fields optional)

```json
{
  "title": "Updated Title",
  "description": "Updated description",
  "allow_multiple_submissions": false
}
```

**Response:** `200 OK` — same shape as Create Survey response

---

### 10. Delete Survey

`DELETE /api/surveys/{survey_id}/`

Auth: **Bearer token** | Survey must be in **draft** status

**Response:** `204 No Content`

---

### 11. Publish Survey

`POST /api/surveys/{survey_id}/publish/`

Auth: **Bearer token** | Survey must be in **draft** status with at least one question

**Request body:** none

**Response:** `200 OK`

```json
{
  "status": "active",
  "published_at": "2026-04-13T12:00:00Z",
  "share_url": "/api/guest/surveys/{public_token}/"
}
```

---

### 12. Close Survey

`POST /api/surveys/{survey_id}/close/`

Auth: **Bearer token** | Survey must be in **active** status

**Request body:** none

**Response:** `200 OK`

```json
{
  "status": "closed",
  "closed_at": "2026-04-13T18:00:00Z"
}
```

---

### 13. Survey Analytics

`GET /api/surveys/{survey_id}/analytics/`

Auth: **Bearer token**

**Response:** `200 OK`

```json
{
  "survey_id": "uuid",
  "title": "Customer Feedback",
  "total_responses": 42,
  "questions": [
    {
      "id": "uuid",
      "text": "How satisfied are you?",
      "question_type": "rating",
      "total_answers": 42,
      "average": 4.23,
      "distribution": { "1": 2, "2": 3, "3": 5, "4": 12, "5": 20 }
    },
    {
      "id": "uuid",
      "text": "Which feature do you use most?",
      "question_type": "single_choice",
      "total_answers": 40,
      "distribution": [
        { "choice_id": "uuid", "text": "Dashboard", "count": 20, "percentage": 50.0 },
        { "choice_id": "uuid", "text": "Reports", "count": 20, "percentage": 50.0 }
      ]
    }
  ]
}
```

---

### 14. List Questions

`GET /api/surveys/{survey_id}/questions/`

Auth: **Bearer token**

**Response:** `200 OK`

```json
[
  {
    "id": "uuid",
    "text": "How satisfied are you?",
    "question_type": "rating",
    "order": 1,
    "is_required": true,
    "config": { "min_rating": 1, "max_rating": 5 },
    "choices": [],
    "created_at": "2026-04-13T10:00:00Z"
  }
]
```

---

### 15. Create Question

`POST /api/surveys/{survey_id}/questions/`

Auth: **Bearer token** | Survey must be in **draft** status

Question types: `text`, `single_choice`, `multiple_choice`, `rating`

**Request body:**

```json
{
  "text": "How satisfied are you?",
  "question_type": "rating",
  "order": 1,
  "is_required": true,
  "config": { "min_rating": 1, "max_rating": 5 }
}
```

**Response:** `201 Created` — same shape as question object above

---

### 16. Update Question

`PATCH /api/surveys/{survey_id}/questions/{question_id}/`

Auth: **Bearer token** | Survey must be in **draft** status

**Request body:** (all fields optional)

```json
{
  "text": "Updated question text",
  "is_required": false
}
```

**Response:** `200 OK` — same shape as question object

---

### 17. Delete Question

`DELETE /api/surveys/{survey_id}/questions/{question_id}/`

Auth: **Bearer token** | Survey must be in **draft** status, question must have no submitted answers

**Response:** `204 No Content`

---

### 18. List Choices

`GET /api/surveys/{survey_id}/questions/{question_id}/choices/`

Auth: **Bearer token**

**Response:** `200 OK`

```json
[
  {
    "id": "uuid",
    "text": "Very satisfied",
    "order": 1
  }
]
```

---

### 19. Create Choice

`POST /api/surveys/{survey_id}/questions/{question_id}/choices/`

Auth: **Bearer token** | Survey must be in **draft** status, question must be `single_choice` or `multiple_choice`

**Request body:**

```json
{
  "text": "Very satisfied",
  "order": 1
}
```

**Response:** `201 Created` — same shape as choice object above

---

### 20. Update Choice

`PATCH /api/surveys/{survey_id}/questions/{question_id}/choices/{choice_id}/`

Auth: **Bearer token** | Survey must be in **draft** status

**Request body:** (all fields optional)

```json
{
  "text": "Updated choice text",
  "order": 2
}
```

**Response:** `200 OK` — same shape as choice object

---

### 21. Delete Choice

`DELETE /api/surveys/{survey_id}/questions/{question_id}/choices/{choice_id}/`

Auth: **Bearer token** | Survey must be in **draft** status

**Response:** `204 No Content`

---

### 22. Get Guest Survey

`GET /api/guest/surveys/{guest_token}/`

Auth: **None** | Survey must be in **active** status

**Response:** `200 OK`

```json
{
  "title": "Customer Feedback",
  "description": "Tell us what you think",
  "questions": [
    {
      "id": "uuid",
      "text": "How satisfied are you?",
      "question_type": "rating",
      "order": 1,
      "is_required": true,
      "config": { "min_rating": 1, "max_rating": 5 },
      "choices": []
    },
    {
      "id": "uuid",
      "text": "Which feature do you use most?",
      "question_type": "single_choice",
      "order": 2,
      "is_required": false,
      "config": {},
      "choices": [
        { "id": "uuid", "text": "Dashboard", "order": 1 },
        { "id": "uuid", "text": "Reports", "order": 2 }
      ]
    }
  ]
}
```

---

### 23. Submit Guest Survey Response

`POST /api/guest/surveys/{guest_token}/submit/`

Auth: **None** | Survey must be in **active** status | Throttle: **30 req/min**

**Request body:**

```json
{
  "respondent_session": "optional-uuid (auto-generated if omitted)",
  "answers": [
    { "question_id": "uuid", "value": 4 },
    { "question_id": "uuid", "value": "Some text answer" },
    { "question_id": "uuid", "value": ["choice-uuid-1", "choice-uuid-2"] }
  ]
}
```

**Response:** `202 Accepted`

```json
{
  "detail": "Response received.",
  "response_id": "uuid"
}
```

---

### 24. API Documentation

| Method | URL | Description |
|---|---|---|
| GET | `/api/schema/` | OpenAPI 3.0 schema (JSON/YAML) |
| GET | `/api/docs/` | Swagger UI |

## Getting Started

### Prerequisites

- Python 3.11
- PostgreSQL
- Redis

### 1. Clone and set up the virtual environment

```bash
git clone <repo-url>
python -m venv venv
source venv/bin/activate        # Linux/macOS
venv\Scripts\activate           # Windows
```

### 2. Install dependencies

```bash
pip install django djangorestframework djangorestframework-simplejwt \
    drf-spectacular django-cors-headers celery redis psycopg2-binary python-dotenv
```

### 3. Configure environment variables

Create a `backend/.env` file:

```env
DJANGO_SECRET_KEY=your-secret-key
DJANGO_DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

POSTGRES_DB=survey_db
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your-password
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

CORS_ALLOWED_ORIGINS=http://localhost:3000

REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0
```

### 4. Run migrations

The platform uses **schema-per-tenant** multi-tenancy. Each organization gets its own PostgreSQL schema. The `migrate` command has been extended with two extra flags:

```bash
cd backend

# Public schema only (shared tables: users, orgs, token maps, Django system tables)
python manage.py migrate

# Public schema + ALL tenant schemas in one go
python manage.py migrate --all

# A single tenant schema only (skips public)
python manage.py migrate --schema tenant_my_company
```

When a new organization registers via the API, its tenant schema is created automatically — no manual migration step needed.

### 5. Create a superuser (optional)

```bash
python manage.py createsuperuser
```

### 6. Start the development server

```bash
python manage.py runserver
```

### 7. Start the Celery worker

In a separate terminal:

```bash
cd backend
celery -A config worker --loglevel=info
```

## Data Models

### Account (public schema)

- **Organization** — tenant entity; each org owns a dedicated PostgreSQL schema (`schema_name`)
- **User** — custom user model with email-based login, linked to an organization
- **SurveyTokenMap** — maps a survey's `public_token` to its organization for guest access routing

### Survey (tenant schema)

- **Survey** — title, description, status (draft/active/closed), public token
- **Question** — belongs to a survey, ordered, types: `text`, `single_choice`, `multiple_choice`, `rating`
- **Choice** — belongs to a question, ordered

### Guest (tenant schema)

- **SurveyResponse** — a single submission against a survey, tracks respondent IP, async processing status
- **Answer** — individual answer within a response, linked to a question

### Common (abstract)

- **UUIDModel** — UUID primary key
- **TimeStampedModel** — `created_at` / `updated_at` timestamps
- **BaseModel** — combines UUID + timestamps

## Authentication

All endpoints require JWT authentication by default. Exceptions:

- `POST /api/accounts/register/` — open registration
- `POST /api/accounts/token/` — token obtain
- `POST /api/accounts/token/refresh/` — token refresh
- `GET /api/guest/surveys/{guest_token}/` — guest survey access
- `POST /api/guest/surveys/{guest_token}/submit/` — guest survey submission

Include the access token in requests:

```
Authorization: Bearer <access_token>
```

## Throttling

| Scope | Rate |
|---|---|
| `anon` | 30 requests/minute |
| `user` | 100 requests/minute |
| `Guest_submit` | 30 requests/minute |
