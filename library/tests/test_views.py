from django.test import TestCase
from django.urls import reverse

from library.models import Author, Book, Category, Fine, Loan, Member, Reservation
from library.services import create_reservation, issue_book

from .helpers import make_book, make_member, make_staff


class ViewTests(TestCase):
    def setUp(self):
        self.book = make_book()
        self.member = make_member()

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("library:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_login_page_loads(self):
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)

    def test_dashboard_loads_for_staff(self):
        make_staff(self.client)
        response = self.client.get(reverse("library:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Library dashboard")

    def test_book_list_and_detail(self):
        make_staff(self.client)
        self.assertContains(self.client.get(reverse("library:book_list")), "Python Basics")
        response = self.client.get(reverse("library:book_detail", args=[self.book.pk]))
        self.assertContains(response, self.book.isbn)

    def test_create_book_through_form(self):
        make_staff(self.client)
        author = Author.objects.get(name="Ahmad Raza")
        category = Category.objects.get(name="Programming")
        response = self.client.post(reverse("library:book_create"), {
            "title": "Django in Practice", "author": author.pk, "category": category.pk,
            "isbn": "9780000000099", "publisher": "Lahore Tech Press",
            "published_year": 2024, "total_copies": 2, "description": "",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Book.objects.filter(isbn="9780000000099").exists())

    def test_member_list_and_detail(self):
        make_staff(self.client)
        self.assertContains(self.client.get(reverse("library:member_list")), "Ali Hassan")
        response = self.client.get(reverse("library:member_detail", args=[self.member.pk]))
        self.assertContains(response, "ali@example.com")

    def test_create_member_through_form(self):
        make_staff(self.client)
        response = self.client.post(reverse("library:member_create"), {
            "full_name": "Sara Ahmed", "email": "sara@example.com", "phone": "0300-2222222",
            "city": "Karachi", "membership_type": "student",
            "joined_date": "2026-01-05", "is_active_member": "on",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Member.objects.filter(email="sara@example.com").exists())

    def test_issue_book_flow(self):
        make_staff(self.client)
        response = self.client.post(reverse("library:issue_book"), {
            "book": self.book.pk, "member": self.member.pk,
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Loan.objects.filter(returned_date__isnull=True).count(), 1)

    def test_issue_unavailable_book_shows_error(self):
        make_staff(self.client)
        scarce = make_book("Scarce Book", "9780000000050", copies=1)
        issue_book(scarce, self.member)
        other = make_member("Sara Ahmed", "sara@example.com")
        response = self.client.post(reverse("library:issue_book"), {
            "book": scarce.pk, "member": other.pk,
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No copies")

    def test_return_book_flow(self):
        make_staff(self.client)
        loan = issue_book(self.book, self.member)
        response = self.client.post(reverse("library:return_book"), {"loan_id": loan.pk})
        self.assertEqual(response.status_code, 302)
        loan.refresh_from_db()
        self.assertIsNotNone(loan.returned_date)

    def test_reservation_create_and_cancel_flow(self):
        make_staff(self.client)
        response = self.client.post(reverse("library:reservation_list"), {
            "book": self.book.pk, "member": self.member.pk,
        })
        self.assertEqual(response.status_code, 302)
        reservation = Reservation.objects.get()
        self.client.post(reverse("library:reservation_cancel", args=[reservation.pk]))
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.CANCELLED)

    def test_fine_list_and_mark_paid_flow(self):
        make_staff(self.client)
        loan = issue_book(self.book, self.member)
        fine = Fine.objects.create(
            loan=loan, member=self.member, days_overdue=2,
            rate_per_day="50", amount="100",
        )
        self.assertContains(self.client.get(reverse("library:fine_list")), "PKR 100")
        self.client.post(reverse("library:fine_pay", args=[fine.pk]))
        fine.refresh_from_db()
        self.assertTrue(fine.is_paid)

    def test_reports_page_loads(self):
        make_staff(self.client)
        issue_book(self.book, self.member)
        response = self.client.get(reverse("library:reports"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Most borrowed books")

    def test_member_search_filters(self):
        make_staff(self.client)
        make_member("Sara Ahmed", "sara@example.com")
        response = self.client.get(reverse("library:member_list"), {"q": "Sara"})
        self.assertContains(response, "Sara Ahmed")
        self.assertNotContains(response, "Ali Hassan")
