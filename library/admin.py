from django.contrib import admin

from .models import Author, Book, Category, Fine, Loan, Member, Reservation


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name"]
    search_fields = ["name"]


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ["name"]
    search_fields = ["name"]


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ["title", "author", "category", "isbn", "total_copies"]
    list_filter = ["category"]
    search_fields = ["title", "isbn", "author__name"]


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ["full_name", "email", "membership_type", "city", "is_active_member"]
    list_filter = ["membership_type", "is_active_member"]
    search_fields = ["full_name", "email", "phone"]


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ["book", "member", "issued_date", "due_date", "returned_date"]
    list_filter = ["returned_date"]
    search_fields = ["book__title", "member__full_name"]


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ["book", "member", "reserved_at", "status"]
    list_filter = ["status"]
    search_fields = ["book__title", "member__full_name"]


@admin.register(Fine)
class FineAdmin(admin.ModelAdmin):
    list_display = ["member", "amount", "days_overdue", "issued_date", "is_paid"]
    list_filter = ["is_paid"]
    search_fields = ["member__full_name"]
