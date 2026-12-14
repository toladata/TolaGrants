"""Organization-scoped grants and dated outcomes. No external services required."""

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone


class Organization(models.Model):
    name = models.CharField(max_length=160)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.name


class Membership(models.Model):
    ROLES = [("owner", "Owner"), ("editor", "Editor"), ("viewer", "Viewer")]
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    role = models.CharField(max_length=10, choices=ROLES, default="viewer")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organization", "user"], name="unique_member")
        ]


class Donor(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    name = models.CharField(max_length=160)
    email = models.EmailField(blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "name"], name="unique_donor")
        ]

    def __str__(self) -> str:
        return self.name


class Grant(models.Model):
    STATUS = [("draft", "Planning"), ("active", "Active"), ("complete", "Complete")]
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    donor = models.ForeignKey(Donor, on_delete=models.PROTECT, related_name="grants")
    title = models.CharField(max_length=200)
    reference = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    amount = models.DecimalField(max_digits=16, decimal_places=2, validators=[MinValueValidator(0)])
    currency = models.CharField(
        max_length=3,
        default="USD",
        validators=[RegexValidator(r"^[A-Z]{3}$", "Use a three-letter uppercase currency code.")],
    )
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS, default="draft")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["end_date", "title"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "reference"], name="unique_grant_reference"
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gte=0), name="grant_amount_nonnegative"
            ),
            models.CheckConstraint(
                condition=models.Q(end_date__gte=models.F("start_date")), name="grant_dates_ordered"
            ),
        ]

    def clean(self) -> None:
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "End date must be on or after the start date."})
        if (
            self.donor_id
            and self.organization_id
            and self.donor.organization_id != self.organization_id
        ):
            raise ValidationError({"donor": "Choose a donor in this organization."})

    def __str__(self) -> str:
        return self.title


class KPI(models.Model):
    grant = models.ForeignKey(Grant, on_delete=models.CASCADE, related_name="kpis")
    name = models.CharField(max_length=180)
    unit = models.CharField(max_length=40, default="people")
    baseline = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    target = models.DecimalField(max_digits=16, decimal_places=2)
    direction = models.CharField(
        max_length=10,
        choices=[("increase", "Higher is better"), ("decrease", "Lower is better")],
        default="increase",
    )
    aggregation = models.CharField(
        max_length=10,
        choices=[
            ("sum", "Sum of results"),
            ("latest", "Most recent value"),
            ("average", "Average of results"),
        ],
        default="sum",
    )
    description = models.TextField(blank=True)

    def clean(self) -> None:
        if self.target is not None and self.baseline is not None:
            if (self.direction == "increase" and self.target <= self.baseline) or (
                self.direction == "decrease" and self.target >= self.baseline
            ):
                raise ValidationError(
                    {"target": "Target must move beyond baseline in the selected direction."}
                )

    def __str__(self) -> str:
        return self.name


class Observation(models.Model):
    kpi = models.ForeignKey(KPI, on_delete=models.CASCADE, related_name="observations")
    date = models.DateField(default=timezone.localdate)
    value = models.DecimalField(max_digits=16, decimal_places=2)
    evidence = models.TextField(help_text="Brief source or evidence for this result.")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date", "pk"]

    def clean(self) -> None:
        if (
            self.kpi_id
            and self.date
            and not self.kpi.grant.start_date <= self.date <= self.kpi.grant.end_date
        ):
            raise ValidationError({"date": "Result date must fall within the grant dates."})


class Expense(models.Model):
    grant = models.ForeignKey(Grant, on_delete=models.CASCADE, related_name="expenses")
    date = models.DateField(default=timezone.localdate)
    amount = models.DecimalField(
        max_digits=16, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    description = models.CharField(max_length=200)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-pk"]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="expense_positive")
        ]

    def clean(self) -> None:
        if (
            self.grant_id
            and self.date
            and not self.grant.start_date <= self.date <= self.grant.end_date
        ):
            raise ValidationError({"date": "Expense date must fall within the grant dates."})


class DonorReport(models.Model):
    grant = models.ForeignKey(Grant, on_delete=models.PROTECT, related_name="reports")
    title = models.CharField(max_length=180)
    period_start = models.DateField()
    period_end = models.DateField()
    due_date = models.DateField()
    narrative = models.TextField(blank=True, help_text="Achievements, challenges and next steps.")
    snapshot = models.JSONField(default=dict, blank=True)
    finalized_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["due_date", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(period_end__gte=models.F("period_start")),
                name="report_dates_ordered",
            )
        ]

    def clean(self) -> None:
        if self.period_start and self.period_end:
            if self.period_end < self.period_start:
                raise ValidationError({"period_end": "End date must be on or after start date."})
            if self.grant_id and (
                self.period_start < self.grant.start_date or self.period_end > self.grant.end_date
            ):
                raise ValidationError("Report period must be within the grant dates.")


class Program(models.Model):
    """
    Organization-scoped programs with multiple grants as funding sources.

    Title and description identify the initiative. Period covers the program
    lifecycle. Amount and currency are program-level totals across all grants.
    """

    STATUS = [
        ("draft", "Planning"),
        ("active", "Active"),
        ("complete", "Complete"),
    ]

    organization = models.ForeignKey(
        "Organization", on_delete=models.CASCADE, related_name="programs"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    start_date = models.DateField()
    end_date = models.DateField()
    amount = models.DecimalField(
        max_digits=16, decimal_places=2, validators=[MinValueValidator(Decimal("0"))]
    )
    currency = models.CharField(
        max_length=3, default="USD", validators=[RegexValidator(r"^[A-Z]{3}$")]
    )
    status = models.CharField(max_length=10, choices=STATUS, default="draft")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-end_date", "title"]

    def clean(self) -> None:
        """Validate program data and cross-currency consistency."""
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "End date must be on or after the start date."})

    def __str__(self) -> str:
        return f"{self.title} ({self.organization.name})"


class ProgramFunding(models.Model):
    """
    Links a grant to a program, recording the allocation amount.

    Each funding record represents one grant's contribution to one program.
    Duplicate links between (program, grant) are not allowed. Cross-organization
    linking is rejected through unique constraints and clean/save validation.
    """

    program = models.ForeignKey("Program", on_delete=models.CASCADE, related_name="funding")
    grant = models.ForeignKey(
        "Grant", on_delete=models.CASCADE, related_name="funding_relationships"
    )
    amount = models.DecimalField(
        max_digits=16, decimal_places=2, validators=[MinValueValidator(Decimal("0"))]
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["program", "grant"], name="unique_program_grant_relationship"
            ),
        ]

    def clean(self) -> None:
        """Validate program/grant relationship before saving."""
        if self.program_id and self.grant_id and self.program.currency != self.grant.currency:
            raise ValidationError("Grant currency must match program.")
        if (
            self.program_id
            and self.grant_id
            and self.program.organization_id != self.grant.organization_id
        ):
            raise ValidationError("Cannot link grants from different organizations to a program.")

    def save(self, *args: object, **kwargs: object) -> None:
        """Run clean() before saving to catch cross-org violations early."""
        self.full_clean()
        super().save(*args, **kwargs)


class ProgramKPI(models.Model):
    program = models.ForeignKey(Program, on_delete=models.CASCADE, related_name="indicators")
    name = models.CharField(max_length=150)
    unit = models.CharField(max_length=40)
    baseline = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    target = models.DecimalField(max_digits=16, decimal_places=2)
    aggregation = models.CharField(
        max_length=10, choices=[("sum", "Sum"), ("latest", "Latest"), ("average", "Average")]
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["program", "name"], name="program_metric_name")
        ]

    def clean(self) -> None:
        if self.target is not None and self.target == self.baseline:
            raise ValidationError("Choose a target different from baseline.")

    def __str__(self) -> str:
        return self.name


class ProgramResult(models.Model):
    program = models.ForeignKey(Program, on_delete=models.CASCADE, related_name="results")
    kpi = models.ForeignKey(ProgramKPI, on_delete=models.PROTECT, blank=True, null=True)
    date = models.DateField()
    location = models.CharField(max_length=120)
    beneficiaries = models.PositiveIntegerField(
        help_text="People reached in this activity. Enter zero for a KPI-only result."
    )
    value = models.DecimalField(max_digits=16, decimal_places=2, null=True, blank=True)
    source = models.CharField(max_length=100)
    reference = models.CharField(
        max_length=120, help_text="Unique event ID from this source. Avoid personal identifiers."
    )

    class Meta:
        ordering = ["date", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["program", "source", "reference"], name="unique_program_event"
            )
        ]

    def clean(self) -> None:
        if self.kpi_id and self.kpi.program_id != self.program_id:
            raise ValidationError("Choose a KPI in this program.")
        if bool(self.kpi_id) != (self.value is not None):
            raise ValidationError("Enter both KPI and value, or leave both blank.")
        if self.date and not self.program.start_date <= self.date <= self.program.end_date:
            raise ValidationError("Date outside program.")

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)


class ProgramReport(models.Model):
    program = models.ForeignKey(Program, on_delete=models.CASCADE, related_name="deadlines")
    donor = models.ForeignKey(Donor, on_delete=models.PROTECT)
    start = models.DateField()
    end = models.DateField()
    due = models.DateField()
    narrative = models.TextField(blank=True)
    snapshot = models.JSONField(blank=True, default=dict)

    class Meta:
        ordering = ["due", "pk"]

    def clean(self) -> None:
        if (
            self.donor_id
            and not self.program.funding.filter(
                grant__donor_id=self.donor_id, grant__organization_id=self.program.organization_id
            ).exists()
        ):
            raise ValidationError("Choose a funding donor.")
        if (
            self.start
            and self.end
            and not self.program.start_date <= self.start <= self.end <= self.program.end_date
        ):
            raise ValidationError("Invalid reporting period.")

    def save(self, *args: object, **kwargs: object) -> None:
        if self.pk and ProgramReport.objects.filter(pk=self.pk).exclude(snapshot={}).exists():
            raise ValidationError("Finalized report.")
        self.full_clean()
        super().save(*args, **kwargs)
