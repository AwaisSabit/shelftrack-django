from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404, redirect, render

from .forms import BookForm, CatalogueSearchForm, IssueForm, MemberForm, ReservationForm
from .models import Book, Fine, Loan, Member, Reservation
from .services import (
    LibraryError,
    cancel_reservation,
    create_reservation,
    dashboard_stats,
    issue_book,
    mark_fine_paid,
    most_borrowed_books,
    overdue_loans,
    return_book,
)


@login_required
def dashboard(request):
    return render(request, "library/dashboard.html", {
        "stats": dashboard_stats(),
        "overdue": overdue_loans()[:5],
        "popular": most_borrowed_books(5),
    })


@login_required
def book_list(request):
    form = CatalogueSearchForm(request.GET or None)
    books = Book.objects.select_related("author", "category").annotate(
        borrowed=Count("loans", filter=Q(loans__returned_date__isnull=True))
    )
    if form.is_valid():
        q = form.cleaned_data["q"].strip()
        if q:
            books = books.filter(
                Q(title__icontains=q) | Q(author__name__icontains=q) | Q(isbn__icontains=q)
            )
        if form.cleaned_data["category"]:
            books = books.filter(category=form.cleaned_data["category"])
        availability = form.cleaned_data["availability"]
        if availability == "available":
            books = books.filter(total_copies__gt=F("borrowed"))
        elif availability == "unavailable":
            books = books.filter(total_copies__lte=F("borrowed"))
    return render(request, "library/book_list.html", {"books": books, "form": form})


@login_required
def book_detail(request, pk):
    book = get_object_or_404(Book.objects.select_related("author", "category"), pk=pk)
    return render(request, "library/book_detail.html", {
        "book": book,
        "active_loans": book.loans.filter(returned_date__isnull=True).select_related("member"),
        "waiting": book.reservations.filter(status=Reservation.Status.WAITING).select_related("member"),
    })


@login_required
def book_create(request):
    form = BookForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        book = form.save()
        messages.success(request, f"Added {book.title} to the catalogue.")
        return redirect("library:book_detail", pk=book.pk)
    return render(request, "library/book_form.html", {"form": form, "heading": "Add a book"})


@login_required
def book_update(request, pk):
    book = get_object_or_404(Book, pk=pk)
    form = BookForm(request.POST or None, instance=book)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Updated {book.title}.")
        return redirect("library:book_detail", pk=book.pk)
    return render(request, "library/book_form.html", {"form": form, "heading": f"Edit {book.title}"})



@login_required
def member_list(request):
    q = request.GET.get("q", "").strip()
    members = Member.objects.all()
    if q:
        members = members.filter(
            Q(full_name__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q)
        )
    return render(request, "library/member_list.html", {"members": members, "q": q})


@login_required
def member_detail(request, pk):
    member = get_object_or_404(Member, pk=pk)
    return render(request, "library/member_detail.html", {
        "member": member,
        "loans": member.loans.select_related("book")[:20],
        "fines": member.fines.all()[:20],
        "reservations": member.reservations.select_related("book")[:20],
    })


@login_required
def member_create(request):
    form = MemberForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        member = form.save()
        messages.success(request, f"Registered {member.full_name}.")
        return redirect("library:member_detail", pk=member.pk)
    return render(request, "library/member_form.html", {"form": form, "heading": "Register a member"})


@login_required
def member_update(request, pk):
    member = get_object_or_404(Member, pk=pk)
    form = MemberForm(request.POST or None, instance=member)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Updated {member.full_name}.")
        return redirect("library:member_detail", pk=member.pk)
    return render(request, "library/member_form.html", {"form": form, "heading": f"Edit {member.full_name}"})



@login_required
def issue_book_view(request):
    form = IssueForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            loan = issue_book(form.cleaned_data["book"], form.cleaned_data["member"])
        except LibraryError as error:
            messages.error(request, str(error))
        else:
            messages.success(
                request,
                f"Issued {loan.book.title} to {loan.member.full_name}; due {loan.due_date}.",
            )
            return redirect("library:dashboard")
    return render(request, "library/issue.html", {"form": form})


@login_required
def return_book_view(request):
    if request.method == "POST":
        loan = get_object_or_404(Loan, pk=request.POST.get("loan_id"))
        try:
            loan, fine = return_book(loan)
        except LibraryError as error:
            messages.error(request, str(error))
        else:
            note = f" Fine of PKR {fine.amount} recorded." if fine else " No fine."
            messages.success(request, f"Returned {loan.book.title} from {loan.member.full_name}.{note}")
            return redirect("library:return_book")
    active = Loan.objects.filter(returned_date__isnull=True).select_related("book", "member")
    return render(request, "library/return.html", {"loans": active})
