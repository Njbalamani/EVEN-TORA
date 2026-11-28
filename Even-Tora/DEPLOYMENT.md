# Eventora Deployment Guide

## Local development

```powershell
cd EVEN-TORA\Even-Tora
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py seed_eventora
python manage.py runserver
```

With `.env` left on SQLite and eager Celery tasks, the full discovery and event-management UI works without external services. Real booking checkout requires Stripe sandbox credentials.

## PostgreSQL locally

Create a database and user:

```sql
CREATE USER eventora WITH PASSWORD 'eventora';
CREATE DATABASE eventora OWNER eventora;
```

Set in `.env`:

```text
DATABASE_URL=postgresql://eventora:eventora@localhost:5432/eventora
CELERY_TASK_ALWAYS_EAGER=false
```

Then run:

```powershell
python manage.py migrate
python manage.py seed_eventora
```

## Redis and Celery

Start Redis, then run separate terminals:

```powershell
celery -A eventora worker -l info
celery -A eventora beat -l info
```

Beat runs the reservation expiry task every minute. Worker tasks send booking, receipt and ticket emails.

## Stripe sandbox

1. Create Stripe test mode API keys.
2. Set `STRIPE_SECRET_KEY=sk_test_...` and `STRIPE_PUBLISHABLE_KEY=pk_test_...`.
3. Start the Stripe CLI webhook forwarder:

```powershell
stripe listen --forward-to http://127.0.0.1:8000/api/payments/webhook/stripe/
```

4. Copy the displayed `whsec_...` value into `STRIPE_WEBHOOK_SECRET`.
5. Restart Django so settings reload.

Live keys are rejected. Payment confirmation requires either a verified webhook or an explicit Stripe session retrieval. No client-side success flag can confirm a booking.

## Docker deployment

From `EVEN-TORA/Even-Tora`:

```powershell
copy .env.example .env
docker compose up --build -d
docker compose exec web python manage.py seed_eventora
```

Services:

- `db`: PostgreSQL 16
- `redis`: Redis 7
- `web`: Gunicorn + Django
- `celery`: reservation expiry and email tasks
- `beat`: periodic task scheduler

Static files are collected at container startup. Media files are stored in the `media_data` volume.

## Production settings

At minimum set:

```text
DEBUG=false
DJANGO_SECRET_KEY=<long random value>
ALLOWED_HOSTS=your-domain.com
CSRF_TRUSTED_ORIGINS=https://your-domain.com
SITE_URL=https://your-domain.com
LOG_LEVEL=INFO
DJANGO_LOG_LEVEL=WARNING
SECURE_SSL_REDIRECT=true
SECURE_HSTS_SECONDS=31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS=true
SECURE_HSTS_PRELOAD=true
DATABASE_URL=postgresql://user:password@host:5432/eventora
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/1
CELERY_TASK_ALWAYS_EAGER=false
STRIPE_SECRET_KEY=sk_test_...
STRIPE_PUBLISHABLE_KEY=pk_test_...
STRIPE_WEBHOOK_SECRET=whsec_...
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.example.com
EMAIL_HOST_USER=...
EMAIL_HOST_PASSWORD=...
```

Never commit `.env` or live credentials.

Before going live:

```powershell
python manage.py check --deploy
python manage.py test
python manage.py migrate --plan
python manage.py collectstatic --noinput
```

Terminate a booking only through the API so inventory and payment state remain consistent.

## Media and static files

- Event banners: `MEDIA_ROOT/event-banners/`
- QR images: `MEDIA_ROOT/qr-tickets/`
- PDF tickets: `MEDIA_ROOT/ticket-pdfs/`
- Avatars and organizer logos: `MEDIA_ROOT/avatars/` and `MEDIA_ROOT/organizer-logos/`

For multi-instance deployments, replace local file storage with a shared object store and keep the same storage API. Static files should be served by a CDN or reverse proxy.

## Database backups

Back up PostgreSQL regularly, including:

- bookings and booking items
- payments and refunds
- QR tickets and check-in records
- seat reservations and inventory counters
- audit logs

Restore tests should verify that QR signatures remain valid with the same `DJANGO_SECRET_KEY`. Rotating the secret key invalidates previously issued QR signatures.

## Monitoring

Monitor:

- failed payment webhook deliveries
- expired reservations count
- seat availability mismatches
- duplicate check-in attempts
- Celery worker and beat health
- PostgreSQL connection saturation
- Redis queue depth
- media storage growth
- API 4xx/5xx rates by `code` in JSON logs
- request latency by `path`, `method` and `status`
- throttled clients and repeated validation failures

System health endpoint: `GET /api/health/`. Every response includes an `X-Request-ID` header; API error responses also include `code`, `detail`, `errors` and `request_id` fields for correlation.

## Stripe webhook events handled

- `checkout.session.completed`
- `checkout.session.expired`
- `payment_intent.payment_failed`
- `charge.refunded`

Webhook handlers are idempotent where possible. Repeated success webhooks do not issue duplicate tickets or re-confirm non-pending bookings.
