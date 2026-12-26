"""Business rules for issuing, returning, reserving and reporting.

Views stay thin and call these helpers, so the same rules apply in the
web UI, the seed command and the tests.
"""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from .models import Book, Fine, Loan, Member, Reservation


class LibraryError(ValueError):
    """A borrowing rule was broken; the message is safe to show staff."""


@transaction.atomic
def issue_book(book, member, issued_date=None):
    issued_date = issued_date or timezone.localdate()
    if not member.is_active_member:
        raise LibraryError(f"{member.full_name} is not an active member.")
    if member.outstanding_fines > Decimal(str(settings.FINE_BLOCK_THRESHOLD_PKR)):
        raise LibraryError(
            f"{member.full_name} owes PKR {member.outstanding_fines} in fines, "
            f"above the PKR {settings.FINE_BLOCK_THRESHOLD_PKR} borrowing limit."
        )
    if member.active_loan_count >= member.loan_limit:
        raise LibraryError(
            f"{member.full_name} already has {member.active_loan_count} books, "
            f"the limit for a {member.get_membership_type_display()} membership."
        )
    if book.available_copies < 1:
        raise LibraryError(f"No copies of {book.title} are available right now.")
    if Loan.objects.filter(book=book, member=member, returned_date__isnull=True).exists():
        raise LibraryError(f"{member.full_name} already has {book.title} on loan.")
    loan = Loan.objects.create(
        book=book,
        member=member,
        issued_date=issued_date,
        due_date=issued_date + timedelta(days=member.loan_days),
    )
    Reservation.objects.filter(
        book=book, member=member, status=Reservation.Status.WAITING
    ).update(status=Reservation.Status.FULFILLED)
    return loan


@transaction.atomic
def return_book(loan, returned_date=None):
    returned_date = returned_date or timezone.localdate()
    if loan.is_returned:
        raise LibraryError("This loan has already been returned.")
    if returned_date < loan.issued_date:
        raise LibraryError("Return date cannot be before the issue date.")
    loan.returned_date = returned_date
    loan.save(update_fields=["returned_date"])
    fine = None
    days = loan.days_overdue
    if days > 0:
        rate = Decimal(str(settings.FINE_PER_DAY_PKR))
        fine, _ = Fine.objects.get_or_create(
            loan=loan,
            defaults={
                "member": loan.member,
                "days_overdue": days,
                "rate_per_day": rate,
                "amount": rate * days,
                "issued_date": returned_date,
            },
        )
    return loan, fine


def mark_fine_paid(fine, paid_date=None):
    if fine.is_paid:
        raise LibraryError("This fine is already paid.")
    fine.is_paid = True
    fine.paid_date = paid_date or timezone.localdate()
    fine.save(update_fields=["is_paid", "paid_date"])
    return fine
