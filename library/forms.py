from django import forms

from .models import Book, Category, Member


class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = [
            "title", "author", "category", "isbn", "publisher",
            "published_year", "total_copies", "description",
        ]


class MemberForm(forms.ModelForm):
    class Meta:
        model = Member
        fields = [
            "full_name", "email", "phone", "city",
            "membership_type", "joined_date", "is_active_member",
        ]
        widgets = {"joined_date": forms.DateInput(attrs={"type": "date"})}


class IssueForm(forms.Form):
    book = forms.ModelChoiceField(queryset=Book.objects.all())
    member = forms.ModelChoiceField(
        queryset=Member.objects.filter(is_active_member=True)
    )


class ReservationForm(forms.Form):
    book = forms.ModelChoiceField(queryset=Book.objects.all())
    member = forms.ModelChoiceField(
        queryset=Member.objects.filter(is_active_member=True)
    )


class CatalogueSearchForm(forms.Form):
    q = forms.CharField(required=False, label="Search title, author or ISBN")
    category = forms.ModelChoiceField(
        queryset=Category.objects.all(), required=False, empty_label="All categories"
    )
    availability = forms.ChoiceField(
        required=False,
        choices=[("", "Any availability"), ("available", "Available"), ("unavailable", "All on loan")],
    )
