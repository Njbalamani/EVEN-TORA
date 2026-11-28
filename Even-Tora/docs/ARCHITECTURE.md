# Eventora Architecture

## System architecture

```mermaid
flowchart TB
  Browser["Browser UI<br/>HTML/CSS/JS · React · GSAP · Chart.js · Three.js"]
  Django["Django 6 + Django REST Framework"]
  Services["Domain services<br/>Booking · Payment · Ticket · Recommendation"]
  Postgres[(PostgreSQL)]
  Redis[(Redis)]
  Celery["Celery workers + beat"]
  Stripe["Stripe sandbox"]
  Storage["Local media / object storage<br/>banners · QR PNG · ticket PDFs"]
  Email["SMTP / console email"]

  Browser -->|session cookies + CSRF| Django
  Django --> Services
  Services --> Postgres
  Services --> Storage
  Services --> Email
  Django -->|payment order / retrieve session| Stripe
  Stripe -->|signed webhook| Django
  Celery --> Redis
  Django -->|expire reservations / notifications| Redis
  Celery --> Postgres
```

## Booking and payment flow

```mermaid
sequenceDiagram
  participant A as Attendee
  participant UI as Web UI
  participant API as DRF API
  participant DB as PostgreSQL
  participant S as Stripe sandbox
  participant W as Celery

  A->>UI: Select ticket types and seats
  UI->>API: POST /api/bookings/
  API->>DB: Lock event, ticket types and seats
  API->>DB: Create pending booking, items and seat reservations
  API->>S: Create Checkout Session
  S-->>API: Checkout URL
  API-->>UI: Booking reference + checkout URL
  UI->>S: Redirect to hosted checkout
  S-->>API: Signed checkout.session.completed webhook
  API->>API: Verify Stripe signature
  API->>DB: Confirm booking, consume reservations, mark seats sold
  API->>DB: Issue signed QR tickets and PDFs
  API->>W: Queue confirmation, receipt and ticket emails
  S-->>UI: Return to success page
  UI->>API: POST /api/payments/verify-session/
  API->>DB: Confirm if Stripe session is paid
```

## QR verification flow

```mermaid
sequenceDiagram
  participant O as Organizer scanner
  participant UI as Scan UI
  participant API as QR API
  participant DB as PostgreSQL

  O->>UI: Scan QR code
  UI->>UI: jsQR decodes payload
  UI->>API: POST /api/tickets/verify/
  API->>API: Verify HMAC signature
  API->>DB: Lock ticket and check check-in record
  alt Valid and unused
    API->>DB: Create CheckInRecord + mark checked in
    API-->>UI: success
  else Already used
    API-->>UI: duplicate, no state change
  else Invalid signature
    API-->>UI: invalid, audit log recorded
  end
```

## Background jobs

- `core.tasks.expire_reservations` runs every minute via Celery beat.
- Stale pending bookings are expired, inventory is restored and seats are released.
- Booking, payment receipt and ticket emails are queued after confirmation.
- In local development, Celery tasks run eagerly by default so Redis is optional.

## Security boundaries

- Session authentication with CSRF protection for all browser API calls.
- Row-level locking with `select_for_update` for inventory mutation.
- Conditional unique constraint ensures one active reservation per seat.
- Payment state changes require Stripe signature verification or Stripe API retrieval.
- QR payloads use HMAC-SHA256 signatures derived from `DJANGO_SECRET_KEY`.
- `CheckInRecord.ticket` is one-to-one, preventing duplicate check-ins.
- Organizer and role checks protect event management, dashboards, refunds and scanning.
- Audit logs record booking, payment, refund and ticket verification events.
