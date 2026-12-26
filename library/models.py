from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Sum
from django.utils import timezone


class Category(models.Model):
    name = models.CharField(max_length=80, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Author(models.Model):
    name = models.CharField(max_length=120)
    bio = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Book(models.Model):
    title = models.CharField(max_length=200)
    author = models.ForeignKey(Author, on_delete=models.PROTECT, related_name="books")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="books")
    isbn = models.CharField(max_length=17, unique=True)
    publisher = models.CharField(max_length=120, blank=True)
    published_year = models.PositiveIntegerField(null=True, blank=True)
    total_copies = models.PositiveIntegerField(default=1)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title

    @property
    def copies_on_loan(self):
        return self.loans.filter(returned_date__isnull=True).count()

    @property
    def available_copies(self):
        return max(0, self.total_copies - self.copies_on_loan)

    @property
    def is_available(self):
        return self.available_copies > 0


class Member(models.Model):
    class MembershipType(models.TextChoices):
        STUDENT = "student", "Student"
        STANDARD = "standard", "Standard"
        PREMIUM = "premium", "Premium"

    full_name = models.CharField(max_length=120)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=30, blank=True)
    city = models.CharField(max_length=80, blank=True)
    membership_type = models.CharField(
        max_length=20, choices=MembershipType.choices, default=MembershipType.STANDARD
    )
    joined_date = models.DateField(default=timezone.localdate)
    is_active_member = models.BooleanField(default=True)

    class Meta:
        ordering = ["full_name"]

    def __str__(self):
        return self.full_name

    @property
    def rules(self):
        return settings.MEMBERSHIP_RULES[self.membership_type]

    @property
    def loan_limit(self):
        return self.rules["loan_limit"]

    @property
    def loan_days(self):
        return self.rules["loan_days"]

    @property
    def active_loan_count(self):
        return self.loans.filter(returned_date__isnull=True).count()

    @property
    def outstanding_fines(self):
        total = self.fines.filter(is_paid=False).aggregate(total=Sum("amount"))["total"]
        return total or Decimal("0")


class Loan(models.Model):
    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name="loans")
    member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="loans")
    issued_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField()
    returned_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-issued_date", "-id"]

    def __str__(self):
        return f"{self.book.title} to {self.member.full_name}"

    @property
    def is_returned(self):
        return self.returned_date is not None

    @property
    def days_overdue(self):
        end = self.returned_date or timezone.localdate()
        return max(0, (end - self.due_date).days)

    @property
    def is_overdue(self):
        return not self.is_returned and self.days_overdue > 0

    @property
    def status(self):
        if self.is_returned:
            return "returned"
        if self.is_overdue:
            return "overdue"
        return "active"


class Reservation(models.Model):
    class Status(models.TextChoices):
        WAITING = "waiting", "Waiting"
        FULFILLED = "fulfilled", "Fulfilled"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"

    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name="reservations")
    member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="reservations")
    reserved_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.WAITING)

    class Meta:
        ordering = ["reserved_at", "id"]

    def __str__(self):
        return f"{self.member.full_name} waiting for {self.book.title}"

    @property
    def queue_position(self):
        if self.status != self.Status.WAITING:
            return None
        earlier = Reservation.objects.filter(
            book=self.book, status=self.Status.WAITING, reserved_at__lt=self.reserved_at
        ).count()
        return earlier + 1


class Fine(models.Model):
    loan = models.OneToOneField(Loan, on_delete=models.PROTECT, related_name="fine")
    member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="fines")
    days_overdue = models.PositiveIntegerField()
    rate_per_day = models.DecimalField(max_digits=8, decimal_places=2)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    issued_date = models.DateField(default=timezone.localdate)
    is_paid = models.BooleanField(default=False)
    paid_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-issued_date", "-id"]

    def __str__(self):
        state = "paid" if self.is_paid else "unpaid"
        return f"PKR {self.amount} fine for {self.member.full_name} ({state})"
