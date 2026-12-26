from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone

from library.models import Author, Category, Fine, Loan, Reservation
from library.services import issue_book

from .helpers import make_book, make_member


class ModelTests(TestCase):
    def test_category_and_author_strings(self):
        self.assertEqual(str(Category.objects.create(name="History")), "History")
        self.assertEqual(str(Author.objects.create(name="Fatima Noor")), "Fatima Noor")

    def test_book_string_and_availability(self):
        book = make_book(copies=3)
        self.assertEqual(str(book), "Python Basics")
        self.assertEqual(book.available_copies, 3)
        self.assertTrue(book.is_available)

    def test_isbn_is_unique(self):
        make_book()
        with self.assertRaises(IntegrityError):
            make_book(title="Another Book")

    def test_student_rules(self):
        member = make_member(kind="student")
        self.assertEqual((member.loan_limit, member.loan_days), (3, 14))

    def test_standard_rules(self):
        member = make_member(kind="standard")
        self.assertEqual((member.loan_limit, member.loan_days), (5, 21))

    def test_premium_rules(self):
        member = make_member(kind="premium")
        self.assertEqual((member.loan_limit, member.loan_days), (10, 30))

    def test_member_string_and_no_fines_by_default(self):
        member = make_member()
        self.assertEqual(str(member), "Ali Hassan")
        self.assertEqual(member.outstanding_fines, Decimal("0"))
        self.assertEqual(member.active_loan_count, 0)

    def test_availability_drops_when_issued(self):
        book, member = make_book(copies=1), make_member()
        issue_book(book, member)
        self.assertEqual(book.available_copies, 0)
        self.assertFalse(book.is_available)

    def test_active_loan_status(self):
        loan = issue_book(make_book(), make_member())
        self.assertEqual(loan.status, "active")
        self.assertFalse(loan.is_overdue)

    def test_overdue_loan_status_and_days(self):
        today = timezone.localdate()
        loan = Loan.objects.create(
            book=make_book(), member=make_member(),
            issued_date=today - timedelta(days=30), due_date=today - timedelta(days=9),
        )
        self.assertEqual(loan.status, "overdue")
        self.assertEqual(loan.days_overdue, 9)

    def test_returned_loan_status(self):
        today = timezone.localdate()
        loan = Loan.objects.create(
            book=make_book(), member=make_member(),
            issued_date=today - timedelta(days=10), due_date=today + timedelta(days=11),
            returned_date=today,
        )
        self.assertEqual(loan.status, "returned")
        self.assertEqual(loan.days_overdue, 0)

    def test_reservation_queue_position(self):
        book = make_book()
        first = Reservation.objects.create(book=book, member=make_member())
        second = Reservation.objects.create(
            book=book, member=make_member("Sara Ahmed", "sara@example.com")
        )
        self.assertEqual(first.queue_position, 1)
        self.assertEqual(second.queue_position, 2)

    def test_cancelled_reservation_has_no_queue_position(self):
        reservation = Reservation.objects.create(
            book=make_book(), member=make_member(), status=Reservation.Status.CANCELLED
        )
        self.assertIsNone(reservation.queue_position)

    def test_fine_string_and_outstanding_balance(self):
        member = make_member()
        loan = issue_book(make_book(), member)
        fine = Fine.objects.create(
            loan=loan, member=member, days_overdue=4,
            rate_per_day=Decimal("50"), amount=Decimal("200"),
        )
        self.assertIn("PKR 200", str(fine))
        self.assertEqual(member.outstanding_fines, Decimal("200"))
