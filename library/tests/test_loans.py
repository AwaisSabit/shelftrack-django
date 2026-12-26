from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from library.models import Fine, Loan
from library.services import LibraryError, issue_book, mark_fine_paid, return_book

from .helpers import make_book, make_member


class LoanRuleTests(TestCase):
    def test_issue_sets_due_date_from_membership(self):
        today = timezone.localdate()
        loan = issue_book(make_book(), make_member(kind="student"), issued_date=today)
        self.assertEqual(loan.due_date, today + timedelta(days=14))

    def test_premium_member_gets_longer_loan(self):
        today = timezone.localdate()
        loan = issue_book(make_book(), make_member(kind="premium"), issued_date=today)
        self.assertEqual(loan.due_date, today + timedelta(days=30))

    def test_cannot_issue_when_no_copies_available(self):
        book = make_book(copies=1)
        issue_book(book, make_member())
        with self.assertRaises(LibraryError):
            issue_book(book, make_member("Sara Ahmed", "sara@example.com"))

    def test_member_loan_limit_is_enforced(self):
        member = make_member(kind="student")
        for i in range(3):
            issue_book(make_book(f"Book {i}", f"978000000001{i}"), member)
        with self.assertRaises(LibraryError):
            issue_book(make_book("Book 4", "9780000000014"), member)

    def test_inactive_member_cannot_borrow(self):
        with self.assertRaises(LibraryError):
            issue_book(make_book(), make_member(active=False))

    def test_cannot_borrow_same_book_twice(self):
        book, member = make_book(copies=3), make_member()
        issue_book(book, member)
        with self.assertRaises(LibraryError):
            issue_book(book, member)

    def test_large_unpaid_fine_blocks_borrowing(self):
        member = make_member()
        loan = issue_book(make_book(), member)
        Fine.objects.create(
            loan=loan, member=member, days_overdue=20,
            rate_per_day=Decimal("50"), amount=Decimal("1000"),
        )
        with self.assertRaises(LibraryError):
            issue_book(make_book("Other", "9780000000020"), member)

    def test_small_unpaid_fine_does_not_block(self):
        member = make_member()
        loan = issue_book(make_book(), member)
        Fine.objects.create(
            loan=loan, member=member, days_overdue=2,
            rate_per_day=Decimal("50"), amount=Decimal("100"),
        )
        second = issue_book(make_book("Other", "9780000000021"), member)
        self.assertEqual(second.status, "active")

    def test_return_on_time_creates_no_fine(self):
        loan = issue_book(make_book(), make_member())
        loan, fine = return_book(loan)
        self.assertIsNone(fine)
        self.assertEqual(loan.status, "returned")

    def test_late_return_creates_pkr_fine(self):
        today = timezone.localdate()
        loan = Loan.objects.create(
            book=make_book(), member=make_member(),
            issued_date=today - timedelta(days=30), due_date=today - timedelta(days=9),
        )
        loan, fine = return_book(loan, returned_date=today)
        self.assertEqual(fine.days_overdue, 9)
        self.assertEqual(fine.amount, Decimal("450"))

    def test_double_return_is_rejected(self):
        loan = issue_book(make_book(), make_member())
        return_book(loan)
        with self.assertRaises(LibraryError):
            return_book(loan)

    def test_return_before_issue_date_is_rejected(self):
        today = timezone.localdate()
        loan = issue_book(make_book(), make_member(), issued_date=today)
        with self.assertRaises(LibraryError):
            return_book(loan, returned_date=today - timedelta(days=1))

    def test_return_frees_a_copy(self):
        book, member = make_book(copies=1), make_member()
        loan = issue_book(book, member)
        return_book(loan)
        self.assertEqual(book.available_copies, 1)

    def test_mark_fine_paid_clears_balance(self):
        member = make_member()
        loan = issue_book(make_book(), member)
        fine = Fine.objects.create(
            loan=loan, member=member, days_overdue=4,
            rate_per_day=Decimal("50"), amount=Decimal("200"),
        )
        mark_fine_paid(fine)
        self.assertTrue(fine.is_paid)
        self.assertIsNotNone(fine.paid_date)
        self.assertEqual(member.outstanding_fines, Decimal("0"))

    def test_marking_paid_fine_twice_is_rejected(self):
        member = make_member()
        loan = issue_book(make_book(), member)
        fine = Fine.objects.create(
            loan=loan, member=member, days_overdue=1,
            rate_per_day=Decimal("50"), amount=Decimal("50"), is_paid=True,
        )
        with self.assertRaises(LibraryError):
            mark_fine_paid(fine)
