# Even-Tora

[![CI](https://github.com/Njbalamani/EVEN-TORA/actions/workflows/ci.yml/badge.svg)](https://github.com/Njbalamani/EVEN-TORA/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12%2B-blue)
![Django](https://img.shields.io/badge/Django-6-092E20)
![License](https://img.shields.io/badge/License-MIT-green)

**Production-ready event discovery, booking, payments, QR ticketing, check-in and analytics platform.**

Even-Tora is a production-oriented event discovery, booking, payment, ticketing and attendance platform built with Django. It connects organizers and attendees through curated events, interactive seat selection, Stripe sandbox checkout, signed QR tickets, check-in verification, notifications and analytics.

The codebase uses Django 6, Django REST Framework, PostgreSQL, Redis, Celery, Stripe test mode, QR codes, PDF generation and a premium custom interface built with HTML, CSS, JavaScript, React, GSAP, Chart.js and Three.js.

## Quick start

```powershell
git clone https://github.com/Njbalamani/EVEN-TORA.git EVEN-TORA
cd EVEN-TORA\Even-Tora
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py seed_eventora
python manage.py runserver
```

Open `http://127.0.0.1:8000/`.

## Documentation map

| Resource | Location |
|---|---|
| Project README | [`Even-Tora/README.md`](Even-Tora/README.md) |
| Deployment guide | [`Even-Tora/DEPLOYMENT.md`](Even-Tora/DEPLOYMENT.md) |
| Architecture | [`Even-Tora/docs/ARCHITECTURE.md`](Even-Tora/docs/ARCHITECTURE.md) |
| Database ER | [`Even-Tora/docs/DATABASE_ER.md`](Even-Tora/docs/DATABASE_ER.md) |
| Sample events | [`Even-Tora/SAMPLE_EVENTS.md`](Even-Tora/SAMPLE_EVENTS.md) |
| License | [`Even-Tora/LICENSE`](Even-Tora/LICENSE) |

## Table of contents

- [Quick start](#quick-start)
- [Documentation map](#documentation-map)
- [Highlights](#highlights)
- [Technology stack](#technology-stack)
- [Architecture](#architecture)
- [Core flows](#core-flows)
- [Database design](#database-design)
- [Project structure](#project-structure)
- [Requirements](#requirements)
- [Installation](#installation)
- [Environment configuration](#environment-configuration)
- [Demo accounts](#demo-accounts)
- [API documentation](#api-documentation)
- [Testing and quality checks](#testing-and-quality-checks)
- [Deployment](#deployment)
- [Documentation](#documentation)
- [License](#license)

## Highlights

- Attendee, organizer and administrator accounts with role-based access.
- Event creation, banners, categories, venues, ticket types, publishing and unpublishing.
- Discovery with search, category, city and date filters.
- Interactive seat maps, temporary holds and double-booking prevention.
- Stripe Checkout sandbox orders, signed webhooks, verification and refund handling.
- HMAC-signed QR tickets, PDF passes and camera/manual verification.
- Duplicate check-in protection, attendance records and organizer check-in controls.
- Attendee cancellations, organizer booking controls and CSV exports.
- Editable profiles, interests, avatars, logos and recommendation explanations.
- Attendee reviews with organizer moderation and publication notifications.
- JSON request logging, request IDs, stable API error envelopes and throttling.
- SEO surfaces, OpenAPI schema, Swagger UI and accessible UI patterns.

## Technology stack

| Layer | Technology |
|---|---|
| Backend | Django 6, Django REST Framework |
| Database | SQLite for local defaults, PostgreSQL for production |
| Async tasks | Celery, Redis |
| Payments | Stripe Checkout sandbox, signed webhooks |
| Ticketing | HMAC-signed QR payloads, QR PNG, ReportLab PDF passes |
| Frontend | Custom CSS, JavaScript, React, GSAP, Chart.js, Three.js, jsQR |
| Email | Django console backend locally, SMTP ready in production |
| Deployment | Gunicorn, Docker Compose, GitHub Actions CI |

## Architecture

```mermaid
flowchart TB
    User["Attendee / Organizer / Admin"] --> Browser["Premium web UI"]
    Browser --> Django["Django views and templates"]
    Browser --> API["Django REST Framework API"]
    Django --> Services["Domain services"]
    API --> Services
    Services --> DB[("PostgreSQL / SQLite")]
    Services --> Redis[("Redis")]
    Redis --> Celery["Celery worker and beat"]
    Services --> Stripe["Stripe sandbox"]
    Services --> QR["QR + PDF generator"]
    Services --> Mail["Email notifications"]
    Stripe --> Webhook["Signed webhook endpoint"]
    Webhook --> Services
    QR --> Tickets["Signed QR tickets"]
    Tickets --> Scanner["Organizer QR scanner"]
    Scanner --> Services
    Services --> Analytics["Dashboards and audit logs"]
```

## Core flows

### Booking and payment

```mermaid
flowchart TD
    A["Select event and tickets"] --> B["Lock event, ticket types and seats"]
    B --> C["Create pending booking and temporary reservations"]
    C --> D["Create Stripe sandbox checkout session"]
    D --> E["Attendee completes hosted payment"]
    E --> F["Stripe sends signed webhook"]
    F --> G{"Signature and payment status valid?"}
    G -->|No| H["Mark payment failed or expired"]
    G -->|Yes| I["Confirm booking and consume reservations"]
    I --> J["Issue unique QR tickets"]
    J --> K["Send receipt and ticket email attachments"]
    H --> L["Keep inventory available again"]
```

### QR verification

```mermaid
flowchart TD
    A["Organizer opens scanner"] --> B["Camera scan or manual QR payload"]
    B --> C["Decode signed payload"]
    C --> D{"Signature valid?"}
    D -->|No| E["Reject and record invalid attempt"]
    D -->|Yes| F{"Ticket valid and unused?"}
    F -->|No| G["Block duplicate or voided ticket"]
    F -->|Yes| H["Mark check-in complete"]
    H --> I["Create attendance record"]
    I --> J["Show attendee, event and seat details"]
```

### Recommendation and moderation

```mermaid
flowchart LR
    A["Profile interests and location"] --> B["Recommendation scoring"]
    C["Event tags and city"] --> B
    B --> D["Personal event suggestions"]
    D --> E["Visible relevance explanation"]
    F["Attendee review"] --> G{"Organizer approval?"}
    G -->|Approved| H["Publish review and notify attendee"]
    G -->|Hidden| I["Keep review private"]
```

## Database design

```mermaid
erDiagram
    USER ||--o| PROFILE : has
    USER ||--o| ORGANIZER_PROFILE : has
    USER ||--o| EVENT : organizes
    USER ||--o| BOOKING : makes
    USER ||--o| NOTIFICATION : receives
    EVENT ||--o| TICKET_TYPE : offers
    EVENT ||--o| SEAT : defines
    EVENT ||--o| REVIEW : receives
    EVENT ||--o| CHECKIN_RECORD : records
    BOOKING ||--o| BOOKING_ITEM : contains
    BOOKING ||--o| QR_TICKET : issues
    BOOKING ||--o| PAYMENT : paid_by
    PAYMENT ||--o| REFUND : may_have
    TICKET_TYPE ||--o| BOOKING_ITEM : priced_as
    TICKET_TYPE ||--o| QR_TICKET : admits
    QR_TICKET ||--o| CHECKIN_RECORD : scanned_as
```

Integrity is enforced with transactional booking services, row locking, capacity validation, temporary reservation expiry, signed QR payloads and audit logging.

## Project structure

```text
EVEN-TORA/
├── .github/
│   └── workflows/       CI checks
└── Even-Tora/
    ├── apps/
    │   ├── accounts/        users, roles, profiles and auth APIs
    │   ├── core/            shared models, helpers, tasks and seed command
    │   ├── events/          categories, venues, events, tickets, seats and reviews
    │   ├── bookings/        booking engine, reservations and cancellation rules
    │   ├── payments/        Stripe sandbox, webhooks, refunds and receipts
    │   ├── tickets/         QR generation, PDF tickets and verification
    │   ├── dashboard/       organizer and attendee analytics APIs
    │   └── recommendations/ personalized scoring service
    ├── docs/                architecture and database ER documentation
    ├── eventora/            settings, URLs, ASGI, WSGI and Celery app
    ├── static/              custom CSS and JavaScript modules
    ├── templates/           premium UI templates
    ├── .dockerignore
    ├── .env.example
    ├── .gitignore
    ├── DEPLOYMENT.md
    ├── Dockerfile
    ├── LICENSE
    ├── README.md
    ├── SAMPLE_EVENTS.md
    ├── docker-compose.yml   PostgreSQL, Redis, web and Celery services
    ├── entrypoint.sh
    ├── manage.py
    └── requirements.txt
```

## Requirements

- Python 3.12 or newer
- pip 26 or newer
- PostgreSQL 15 or newer for production, optional locally
- Redis 6 or newer for Celery in production
- Stripe test keys for payment testing
- Docker Desktop for container deployment, optional locally

## Installation

All commands below run inside the project folder `EVEN-TORA/Even-Tora` after cloning the repository.

### Windows PowerShell

```powershell
git clone https://github.com/Njbalamani/EVEN-TORA.git EVEN-TORA
cd EVEN-TORA\Even-Tora
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py seed_eventora
python manage.py runserver
```

### macOS / Linux

```bash
git clone https://github.com/Njbalamani/EVEN-TORA.git EVEN-TORA
cd EVEN-TORA/Even-Tora
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_eventora
python manage.py runserver
```

Open `http://127.0.0.1:8000/`.

Local development uses SQLite when no database configuration is present. Configure `DATABASE_URL` or the `DB_*` variables to use PostgreSQL.

## Environment configuration

Copy `.env.example` to `.env` and set:

- `DJANGO_SECRET_KEY`: a long random secret.
- `DEBUG`: `true` locally and `false` in production.
- `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.
- `SITE_URL`: public origin used in links, canonical URLs and the sitemap.
- `DATABASE_URL`: PostgreSQL connection URL.
- `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND`: Redis URLs.
- `STRIPE_SECRET_KEY`, `STRIPE_PUBLISHABLE_KEY` and `STRIPE_WEBHOOK_SECRET`: Stripe **test** keys only.
- `LOG_LEVEL` and `DJANGO_LOG_LEVEL`: JSON logging verbosity.
- `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS`, `SECURE_HSTS_INCLUDE_SUBDOMAINS` and `SECURE_HSTS_PRELOAD`: production transport security.

Live Stripe keys are intentionally rejected by the payment gateway adapter. Local development runs Celery tasks eagerly by default, so Redis is optional until workers are enabled.

## Demo accounts

The seed command creates categories, venues, six published events, ticket types, seats and these accounts:

| Role | Email | Password |
|---|---|---|
| Attendee | `attendee@eventora.test` | `Eventora123!` |
| Organizer | `organizer@eventora.test` | `Eventora123!` |
| Administrator | `admin@eventora.test` | `Admin123!` |

No fake bookings or payment confirmations are seeded. Bookings and tickets are created only through the real application flow.

## API documentation

| Documentation | Endpoint |
|---|---|
| OpenAPI schema | `/api/schema/` |
| Swagger UI | `/api/docs/` |
| Health check | `/api/health/` |
| Robots policy | `/robots.txt` |
| Event sitemap | `/sitemap.xml` |

### Main REST endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/events/` | Discover published events |
| GET | `/api/events/{id}/` | Event detail, ticket types and seat map |
| POST | `/api/events/` | Create event |
| PATCH | `/api/events/{id}/` | Edit event and ticket inventory |
| POST | `/api/events/{id}/publish/` | Publish event |
| POST | `/api/events/{id}/unpublish/` | Unpublish event |
| POST | `/api/events/{id}/seats/` | Generate seats |
| GET | `/api/venues/` | List venues |
| POST | `/api/venues/` | Create venue |
| POST | `/api/auth/register/` | Register |
| POST | `/api/auth/login/` | Session login |
| GET | `/api/auth/me/` | Current user and profile |
| PATCH | `/api/auth/me/` | Update profile |
| GET | `/api/notifications/` | Notification inbox |
| GET | `/api/events/{id}/reviews/` | Approved event reviews |
| POST | `/api/events/{id}/reviews/` | Submit review |
| POST | `/api/bookings/` | Reserve tickets and seats |
| POST | `/api/bookings/{id}/cancel/` | Cancel booking |
| POST | `/api/payments/webhook/stripe/` | Stripe webhook |
| POST | `/api/payments/verify-session/` | Verify checkout session |
| GET | `/api/payments/{id}/receipt/` | PDF receipt |
| GET | `/api/tickets/` | User or organizer tickets |
| POST | `/api/tickets/verify/` | Verify QR payload |
| GET | `/api/tickets/{id}/pdf/` | PDF ticket |
| GET | `/api/dashboard/organizer/` | Organizer aggregates |
| GET | `/api/dashboard/organizer/bookings/export/` | CSV export |
| GET | `/api/dashboard/organizer/reviews/` | Pending reviews |
| POST | `/api/dashboard/organizer/reviews/` | Moderate review |
| GET | `/api/recommendations/` | Personalized suggestions |

All browser API calls use Django session authentication and CSRF protection.

## Testing and quality checks

```powershell
python manage.py test
python manage.py check
python manage.py makemigrations --check --dry-run
python -m compileall -q apps eventora
python manage.py collectstatic --noinput
```

The automated suite covers 51 tests across event management, booking concurrency, payments, refunds, QR verification, check-ins, dashboards, exports, moderation, PDFs, calendars, API infrastructure, accessibility and documentation.

External Stripe calls are mocked in tests, so no live network access is required.

## Deployment

```mermaid
flowchart LR
    Dev["Developer push"] --> CI["GitHub Actions"]
    CI --> Checks["Django checks, migration drift and tests"]
    Checks --> Image["Docker build"]
    Image --> Services["PostgreSQL + Redis + Django + Celery"]
    Services --> Web["Gunicorn web service"]
    Services --> Workers["Celery worker + beat"]
    Web --> Health["Health check and monitoring"]
    Workers --> Health
```

### Docker

From `EVEN-TORA/Even-Tora`:

```powershell
docker compose up --build
docker compose exec web python manage.py seed_eventora
```

This starts PostgreSQL, Redis, the Django web service, a Celery worker and Celery beat.

### Production checklist

```powershell
set DEBUG=false
set ALLOWED_HOSTS=your-domain.com,www.your-domain.com
set CSRF_TRUSTED_ORIGINS=https://your-domain.com
set DATABASE_URL=postgres://user:password@host:5432/even_tora
set CELERY_TASK_ALWAYS_EAGER=false
python manage.py collectstatic --noinput
python manage.py migrate --noinput
gunicorn eventora.wsgi:application --bind 0.0.0.0:8000
```

Configure HTTPS at the reverse proxy or load balancer, set Stripe webhook secrets, start the Celery worker and beat processes, and monitor `/api/health/`.

### GitHub repository

Source repository: [Njbalamani/EVEN-TORA](https://github.com/Njbalamani/EVEN-TORA)

The repository root contains `.github/` and the single project folder `Even-Tora/`. GitHub Actions runs Django checks, migration drift checks and the full test suite from `Even-Tora/` on every push and pull request.

## Documentation

- `docs/ARCHITECTURE.md`: system, booking, payment and QR flows.
- `docs/DATABASE_ER.md`: entity relationship details and integrity rules.
- `DEPLOYMENT.md`: local, Docker and production deployment guide.
- `SAMPLE_EVENTS.md`: seeded event catalogue.

## License

Even-Tora is released under the MIT License.

Copyright (c) 2026 N J Bala Manikantan.
