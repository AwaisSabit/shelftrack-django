from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from library.models import Author, Book, Category, Fine, Loan, Member, Reservation

BOOKS = [
    ("Python Programming Basics", "Ahmad Raza", "Programming", "9789690000011", "Lahore Tech Press", 2023, 4),
    ("Django Web Development", "Fatima Noor", "Programming", "9789690000028", "Karachi Code Books", 2024, 3),
    ("Data Structures in Practice", "Bilal Ahmed", "Computer Science", "9789690000035", "Lahore Tech Press", 2022, 2),
    ("History of the Indus Valley", "Shazia Khan", "History", "9789690000042", "Islamabad Academic", 2021, 2),
    ("Urdu Literature Classics", "Hassan Ali", "Literature", "9789690000059", "Lahore Literary House", 2020, 3),
    ("Business Management Essentials", "Ayesha Malik", "Business", "9789690000066", "Karachi Code Books", 2023, 2),
    ("Mathematics for Beginners", "Usman Tariq", "Mathematics", "9789690000073", "Islamabad Academic", 2022, 5),
    ("The Art of Public Speaking", "Maryam Iqbal", "Self Development", "9789690000080", "Lahore Literary House", 2024, 1),
]

MEMBERS = [
    ("Ali Hassan", "ali.hassan@example.com", "0300-1111111", "Lahore", "standard"),
    ("Sara Ahmed", "sara.ahmed@example.com", "0300-2222222", "Karachi", "student"),
    ("Omar Farooq", "omar.farooq@example.com", "0300-3333333", "Lahore", "premium"),
    ("Zainab Tariq", "zainab.tariq@example.com", "0300-4444444", "Faisalabad", "student"),
    ("Hamza Sheikh", "hamza.sheikh@example.com", "0300-5555555", "Islamabad", "standard"),
]


class Command(BaseCommand):
    help = "Create generic demo books, members, loans and a demo staff login (idempotent)."

    def handle(self, *args, **options):
        today = timezone.localdate()
        books = {}
        for title, author_name, category_name, isbn, publisher, year, copies in BOOKS:
            author, _ = Author.objects.get_or_create(name=author_name)
            category, _ = Category.objects.get_or_create(name=category_name)
            book, _ = Book.objects.get_or_create(
                isbn=isbn,
                defaults={
                    "title": title, "author": author, "category": category,
                    "publisher": publisher, "published_year": year, "total_copies": copies,
                },
            )
            books[title] = book
        members = {}
        for name, email, phone, city, kind in MEMBERS:
            member, _ = Member.objects.get_or_create(
                email=email,
                defaults={
                    "full_name": name, "phone": phone, "city": city,
                    "membership_type": kind, "joined_date": today - timedelta(days=90),
                },
            )
            members[name] = member

        def loan(book_title, member_name, issued_days_ago, due_days_from_issue, returned_days_ago=None):
            book, member = books[book_title], members[member_name]
            issued = today - timedelta(days=issued_days_ago)
            obj, _ = Loan.objects.get_or_create(
                book=book, member=member, issued_date=issued,
                defaults={
                    "due_date": issued + timedelta(days=due_days_from_issue),
                    "returned_date": today - timedelta(days=returned_days_ago)
                    if returned_days_ago is not None else None,
                },
            )
            return obj

        loan("Python Programming Basics", "Ali Hassan", 5, 21)
        loan("Django Web Development", "Sara Ahmed", 3, 14)
        loan("History of the Indus Valley", "Omar Farooq", 10, 30)
        # One clearly overdue loan.
        loan("Data Structures in Practice", "Zainab Tariq", 40, 14)
        # One late return with an unpaid fine (7 days late at PKR 50/day).
        late = loan("Business Management Essentials", "Hamza Sheikh", 30, 21, returned_days_ago=2)
        Fine.objects.get_or_create(
            loan=late,
            defaults={
                "member": late.member, "days_overdue": 7,
                "rate_per_day": Decimal("50"), "amount": Decimal("350"),
                "issued_date": late.returned_date,
            },
        )
        Reservation.objects.get_or_create(
            book=books["The Art of Public Speaking"], member=members["Sara Ahmed"],
            status=Reservation.Status.WAITING,
        )
        user_model = get_user_model()
        user, created = user_model.objects.get_or_create(
            username="librarian", defaults={"is_staff": True, "is_superuser": True}
        )
        if created:
            user.set_password("shelftrack-demo")
            user.save()
        self.stdout.write(self.style.SUCCESS(
            "Demo data ready. Staff login: librarian / shelftrack-demo (local demo only)."
        ))
