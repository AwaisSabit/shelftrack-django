from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from library.models import Book, Fine, Loan, Member
from library.services import dashboard_stats, issue_book, most_borrowed_books, overdue_loans

from .helpers import make_book, make_member, make_staff


class SearchTests(TestCase):
    def setUp(self):
        make_staff(self.client)
        self.python = make_book("Python Basics", "9780000000001", copies=2)
        self.history = make_book(
            "Indus Valley History", "9780000000002", copies=1,
            category="History", author="Shazia Khan",
        )

    def test_search_by_title(self):
        response = self.client.get(reverse("library:book_list"), {"q": "Python"})
        self.assertContains(response, "Python Basics")
        self.assertNotContains(response, "Indus Valley History")

    def test_search_by_author(self):
        response = self.client.get(reverse("library:book_list"), {"q": "Shazia"})
        self.assertContains(response, "Indus Valley History")
        self.assertNotContains(response, "Python Basics")

    def test_search_by_isbn(self):
        response = self.client.get(reverse("library:book_list"), {"q": "9780000000001"})
        self.assertContains(response, "Python Basics")
        self.assertNotContains(response, "Indus Valley History")

    def test_filter_by_category(self):
        response = self.client.get(
            reverse("library:book_list"), {"category": self.history.category_id}
        )
        self.assertContains(response, "Indus Valley History")
        self.assertNotContains(response, "Python Basics")

    def test_filter_by_availability(self):
        issue_book(self.history, make_member())
        response = self.client.get(reverse("library:book_list"), {"availability": "available"})
        self.assertContains(response, "Python Basics")
        self.assertNotContains(response, "Indus Valley History")
        response = self.client.get(reverse("library:book_list"), {"availability": "unavailable"})
        self.assertContains(response, "Indus Valley History")


class ReportTests(TestCase):
    def test_dashboard_stats(self):
        book = make_book(copies=4)
        member = make_member()
        loan = issue_book(book, member)
        Fine.objects.create(
            loan=loan, member=member, days_overdue=2,
            rate_per_day=Decimal("50"), amount=Decimal("100"),
        )
        stats = dashboard_stats()
        self.assertEqual(stats["total_books"], 1)
        self.assertEqual(stats["total_copies"], 4)
        self.assertEqual(stats["total_members"], 1)
        self.assertEqual(stats["active_loans"], 1)
        self.assertEqual(stats["fines_outstanding"], Decimal("100"))
        self.assertEqual(stats["fines_collected"], Decimal("0"))

    def test_most_borrowed_orders_by_loan_count(self):
        popular = make_book("Popular Book", "9780000000010", copies=5)
        quiet = make_book("Quiet Book", "9780000000011", copies=5)
        issue_book(popular, make_member())
        issue_book(popular, make_member("Sara Ahmed", "sara@example.com"))
        issue_book(quiet, make_member("Omar Farooq", "omar@example.com"))
        titles = [b.title for b in most_borrowed_books()]
        self.assertEqual(titles, ["Popular Book", "Quiet Book"])

    def test_overdue_loans_only_lists_late_active(self):
        today = timezone.localdate()
        Loan.objects.create(
            book=make_book(), member=make_member(),
            issued_date=today - timedelta(days=30), due_date=today - timedelta(days=9),
        )
        issue_book(make_book("Fresh Book", "9780000000012"),
                   make_member("Sara Ahmed", "sara@example.com"))
        self.assertEqual(overdue_loans().count(), 1)


class SeedTests(TestCase):
    def test_seed_creates_demo_data_and_login(self):
        call_command("seed_demo", verbosity=0)
        self.assertEqual(Book.objects.count(), 8)
        self.assertEqual(Member.objects.count(), 5)
        self.assertTrue(overdue_loans().exists())
        self.assertTrue(Fine.objects.filter(is_paid=False).exists())
        self.assertTrue(get_user_model().objects.filter(username="librarian").exists())

    def test_seed_is_idempotent(self):
        call_command("seed_demo", verbosity=0)
        call_command("seed_demo", verbosity=0)
        self.assertEqual(Book.objects.count(), 8)
        self.assertEqual(Member.objects.count(), 5)
        self.assertEqual(Loan.objects.count(), 5)
