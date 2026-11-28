# Eventora Sample Data

Run:

```powershell
python manage.py seed_eventora
```

The command is idempotent and creates or reuses categories, venues, accounts, events, ticket types and seats. It does not create fake bookings, payments or tickets.

## Accounts

| Role | Email | Password |
|---|---|---|
| Attendee | `attendee@eventora.test` | `Eventora123!` |
| Organizer | `organizer@eventora.test` | `Eventora123!` |
| Administrator | `admin@eventora.test` | `Admin123!` |

The attendee is interested in Music, Technology and Art and prefers New York.

## Venues

- The Grand Hall, New York
- Skyline Conference Center, San Francisco
- Riverside Theatre, Chicago
- Innovation Arena, Austin

## Events

| Event | Category | Venue | Base price | Seating |
|---|---|---|---:|---|
| Midnight Jazz & Gold | Music | The Grand Hall | 48.00 | Yes |
| Future Stack Summit | Technology | Skyline Conference Center | 120.00 | No |
| The Glass Theatre: Opening Night | Theatre | Riverside Theatre | 65.00 | Yes |
| Founders & Capital Roundtable | Business | Innovation Arena | 90.00 | No |
| Modern Light Exhibition | Art | Riverside Theatre | 35.00 | No |
| Champions Night: Basketball | Sports | Innovation Arena | 55.00 | Yes |

Each event has General Admission and VIP Experience ticket types. Seated events include a generated Main section with rows A, B and C.

Event dates are relative to the seeding date, so sample events remain upcoming. Each published event has a generated gradient banner image, sales window, tags and accent color.
