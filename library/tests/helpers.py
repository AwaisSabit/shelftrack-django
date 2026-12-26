from django.contrib.auth import get_user_model

from library.models import Author, Book, Category, Member


def make_book(title="Python Basics", isbn="9780000000001", copies=2, category="Programming", author="Ahmad Raza"):
    cat, _ = Category.objects.get_or_create(name=category)
    auth, _ = Author.objects.get_or_create(name=author)
    return Book.objects.create(
        title=title, author=auth, category=cat, isbn=isbn, total_copies=copies
    )


def make_member(name="Ali Hassan", email="ali@example.com", kind="standard", active=True):
    return Member.objects.create(
        full_name=name, email=email, membership_type=kind, is_active_member=active
    )


def make_staff(client):
    user = get_user_model().objects.create_user(username="librarian", password="test-pass-123")
    client.force_login(user)
    return user
