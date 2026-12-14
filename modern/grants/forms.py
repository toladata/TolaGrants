from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import KPI, Donor, DonorReport, Expense, Grant, Membership, Observation, Organization


class StyledForm(forms.ModelForm):
    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "input"
            if isinstance(field, forms.DateField):
                field.widget = forms.DateInput(attrs={"type": "date", "class": "input"})
            if isinstance(field.widget, forms.Textarea):
                field.widget.attrs["rows"] = 4


class OrganizationForm(StyledForm):
    class Meta:
        model = Organization
        fields = ["name"]


class DonorForm(StyledForm):
    class Meta:
        model = Donor
        fields = ["name", "email", "notes"]


class GrantForm(StyledForm):
    def __init__(self, *args: object, organization: Organization, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        self.fields["donor"].queryset = Donor.objects.filter(organization=organization)

    class Meta:
        model = Grant
        fields = [
            "title",
            "reference",
            "donor",
            "description",
            "amount",
            "currency",
            "start_date",
            "end_date",
            "status",
        ]


class KPIForm(StyledForm):
    class Meta:
        model = KPI
        fields = ["name", "unit", "baseline", "target", "direction", "aggregation", "description"]


class ObservationForm(StyledForm):
    class Meta:
        model = Observation
        fields = ["date", "value", "evidence"]


class ExpenseForm(StyledForm):
    class Meta:
        model = Expense
        fields = ["date", "amount", "description"]


class ReportForm(StyledForm):
    class Meta:
        model = DonorReport
        fields = ["title", "period_start", "period_end", "due_date", "narrative"]


class TeamMemberForm(UserCreationForm):
    role = forms.ChoiceField(choices=Membership.ROLES, initial="editor")

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ["username", "first_name", "last_name", "email"]
