# ShelfTrack

A library management system built with Django for a small public or
community library. Staff log in to manage the catalogue, members, loans,
reservations and overdue fines, with a dashboard and simple reports.
Fines are in PKR and sample data uses generic Pakistani names and cities.

Built as part of a 30-day portfolio challenge, Nov–Dec 2026.

## Features

- Catalogue of books with authors, categories, ISBN (unique), publisher,
  year and copy counts; availability is worked out from active loans.
- Members with student, standard and premium types. Each type has its own
  loan limit and loan period (student 3 books / 14 days, standard 5 / 21,
  premium 10 / 30), configurable in `shelftrack/settings.py`.
- Issue and return flow with the rules enforced in one place
  (`library/services.py`): no issuing when all copies are out, at the
  member's loan limit, to an inactive member, for a book the member
  already holds, or while the member owes more than PKR 500 in fines.
- Reservations with a first-come queue, duplicate protection, cancel,
  automatic fulfilment when the waiting member is issued the book, and
  expiry of stale waiting reservations (7 days by default).
- Overdue fines at PKR 50 per day, calculated and recorded on return,
  with paid/unpaid tracking and a per-member outstanding balance.
- Catalogue search by title, author or ISBN, filtered by category and
  availability; member search by name, email or phone.
- Dashboard and reports: titles, copies, members, active and overdue
  loans, waiting reservations, fines collected and outstanding, most
  borrowed books and the full overdue list.
- Staff-only access with Django authentication, plus the Django admin
  for every model.

## Stack

- Python 3.12, Django 5.1.4, SQLite for local use
- Server-rendered templates with one local stylesheet, no CDN needed

## Setup and run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Then open http://127.0.0.1:8000/ and log in.

Demo staff login created by the seed command (local demo only, never use
it anywhere real): username `librarian`, password `shelftrack-demo`.

The seed command is idempotent: running it again does not duplicate the
sample books, members or loans. It includes one overdue loan and one
unpaid fine so the dashboard and reports have something to show.

## Tests

```bash
python manage.py test
```

The suite covers the models, loan and fine rules, reservation queue,
search and filters, reports, the seed command and the main staff flows
through the web UI.

## Honest limits

- Single branch only; copies are a count per title, not individually
  barcoded items, and there is no barcode scanning.
- No email or SMS reminders for due dates or reservations.
- Fines are recorded and marked paid by staff; there is no payment
  gateway, so no real money moves through the app.
- Members do not get their own logins or self-service pages; everything
  is staff-operated.
- SQLite and the insecure fallback secret key are for local demo use.
  Set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0` and `DJANGO_ALLOWED_HOSTS`
  in the environment before deploying anywhere real.
