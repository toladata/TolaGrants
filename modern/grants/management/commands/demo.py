"""Seed a dedicated demo organization without touching existing workspaces."""

from datetime import date
from decimal import Decimal
from typing import Any

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from grants.models import (
    KPI,
    Donor,
    DonorReport,
    Expense,
    Grant,
    Membership,
    Observation,
    Organization,
)


class Command(BaseCommand):
    help = "Create demo records for an existing username. Does not create or reset passwords."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--username", required=True)

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        try:
            user = get_user_model().objects.get(username=options["username"])
        except get_user_model().DoesNotExist as exc:
            raise CommandError("Create the user first with createsuperuser.") from exc
        if Organization.objects.filter(name="Meadow Community Foundation · Demo").exists():
            raise CommandError("Demo already exists; nothing changed.")
        org = Organization.objects.create(name="Meadow Community Foundation · Demo")
        Membership.objects.create(user=user, organization=org, role="owner")
        donors = [
            Donor.objects.create(organization=org, name=name, email=email)
            for name, email in [
                ("Oak & River Foundation", "grants@example.org"),
                ("Community Futures Fund", "team@example.org"),
                ("Horizon Partners", "giving@example.org"),
            ]
        ]
        year = date.today().year
        for i, (title, amount) in enumerate(
            [
                ("Healthy meals, stronger communities", "125000.00"),
                ("Opening doors to opportunity", "80000.00"),
                ("A greener neighborhood", "45000.00"),
            ]
        ):
            grant = Grant.objects.create(
                organization=org,
                donor=donors[i],
                reference=f"GR-{year}-{i + 1:03}",
                title=title,
                amount=amount,
                currency="USD",
                start_date=date(year, 1, 1),
                end_date=date(year, 12, 31),
                status="active",
                description="Locally led work that helps people thrive. Track delivery, record outcomes, and share a clear story with our funding partners.",
            )
            kpi = KPI.objects.create(
                grant=grant,
                name=["Meals delivered", "People completing training", "Trees planted"][i],
                unit=["meals", "people", "trees"][i],
                target=[10000, 200, 500][i],
                baseline=0,
            )
            Observation.objects.create(
                kpi=kpi,
                value=[6400, 135, 290][i],
                date=date(year, 6, 30),
                evidence="Verified quarterly delivery log (demo data).",
                created_by=user,
            )
            Expense.objects.create(
                grant=grant,
                amount=Decimal(amount) * Decimal("0.58"),
                date=date(year, 6, 20),
                description="Program delivery · first half",
                created_by=user,
            )
            DonorReport.objects.create(
                grant=grant,
                title="Midyear impact update",
                period_start=date(year, 1, 1),
                period_end=date(year, 6, 30),
                due_date=date(year, 7, 20),
                created_by=user,
                narrative="Our team and community partners have made steady progress. This period focused on reaching underserved neighborhoods and strengthening local delivery. Next, we will expand outreach and act on participant feedback.",
            )
        self.stdout.write(f"Demo workspace created: {org.pk}")
