# Eventora Database ER Diagram

```mermaid
erDiagram
  CustomUser ||--o| AttendeeProfile : has
  CustomUser ||--o| OrganizerProfile : has
  CustomUser ||--o{ Booking : makes
  CustomUser ||--o{ Review : writes
  CustomUser ||--o{ Notification : receives
  CustomUser ||--o{ AuditLog : acts
  CustomUser ||--o{ SeatReservation : holds
  CustomUser ||--o{ QRCodeTicket : owns
  CustomUser ||--o{ CheckInRecord : scans
  CustomUser ||--o{ Refund : processes

  EventCategory ||--o{ Event : categorizes
  EventCategory }o--o{ AttendeeProfile : interests
  Venue ||--o{ Event : hosts
  OrganizerProfile ||--o{ Event : organizes
  Event ||--o{ TicketType : offers
  Event ||--o{ Seat : contains
  Event ||--o{ Booking : receives
  Event ||--o{ Review : reviewed_by
  Event ||--o{ Notification : notifies_about
  Event ||--o{ CheckInRecord : records
  TicketType ||--o{ Seat : maps
  TicketType ||--o{ BookingItem : priced_as
  TicketType ||--o{ QRCodeTicket : issued_for

  Seat ||--o{ SeatReservation : reserved_by
  Seat }o--o{ BookingItem : selected_in
  Seat ||--o| QRCodeTicket : assigned_to

  Booking ||--o{ BookingItem : includes
  Booking ||--o{ SeatReservation : reserves
  Booking ||--|| Payment : paid_by
  Booking ||--o{ Refund : refunded_by
  Booking ||--o{ QRCodeTicket : issues
  Booking ||--o{ Notification : generates

  Payment ||--o{ Refund : refunds
  QRCodeTicket ||--o| CheckInRecord : verified_by

  CustomUser {
    uuid id PK
    string email UK
    string role
    string username
  }
  AttendeeProfile {
    uuid id PK
    string preferred_location
    date date_of_birth
  }
  OrganizerProfile {
    uuid id PK
    string organization_name
    boolean is_verified
  }
  EventCategory {
    bigint id PK
    string name UK
    string slug UK
  }
  Venue {
    bigint id PK
    string name
    string city
    int capacity
  }
  Event {
    bigint id PK
    string title
    string slug UK
    datetime start_datetime
    string status
  }
  TicketType {
    bigint id PK
    string name
    decimal price
    int quantity
    int sold
  }
  Seat {
    bigint id PK
    string section
    string row
    string number
    string status
  }
  SeatReservation {
    bigint id PK
    datetime expires_at
    string status
  }
  Booking {
    bigint id PK
    string reference UK
    string status
    decimal total
  }
  BookingItem {
    bigint id PK
    int quantity
    decimal line_total
  }
  Payment {
    bigint id PK
    string provider_order_id
    string status
    decimal amount
  }
  Refund {
    bigint id PK
    string provider_refund_id
    decimal amount
    string status
  }
  QRCodeTicket {
    bigint id PK
    uuid token UK
    string signature
    string status
  }
  CheckInRecord {
    bigint id PK
    datetime scanned_at
    string result
  }
  Review {
    bigint id PK
    int rating
    boolean is_approved
  }
  Notification {
    bigint id PK
    string title
    boolean is_read
  }
  AuditLog {
    bigint id PK
    string action
    string entity_type
    string entity_id
  }
```

## Integrity rules

- `Event.organizer` must be an organizer profile.
- All ticket types in one booking must belong to the same event.
- A seat can have only one active reservation (`one_active_reservation_per_seat`).
- Seat location is unique per event, section, row and number.
- Ticket type names are unique per event.
- One review per user per event.
- One ticket sequence per booking item.
- One check-in record per QR ticket.
- Seat and ticket type inventory are mutated inside database transactions with row locks.
