"""Explicit CSV bridge for legacy exports. Dry-run and atomic by default."""

import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from grants.models import Donor, Grant, Organization


class Command(BaseCommand):
    help = "Validate a mapped grant CSV; add --apply to import atomically. Existing references are rejected."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("file", type=Path)
        parser.add_argument("--organization", type=int, required=True)
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            org = Organization.objects.get(pk=options["organization"])
        except Organization.DoesNotExist as exc:
            raise CommandError("Organization does not exist.") from exc
        required = {
            "reference",
            "title",
            "donor",
            "amount",
            "currency",
            "start_date",
            "end_date",
            "status",
        }
        try:
            with options["file"].open(newline="", encoding="utf-8-sig") as stream:
                reader = csv.DictReader(stream)
                if not required.issubset(reader.fieldnames or []):
                    raise CommandError("Required columns: " + ", ".join(sorted(required)))
                rows = list(reader)
        except OSError as exc:
            raise CommandError(str(exc)) from exc
        if not rows or len(rows) > 10000:
            raise CommandError("Provide between 1 and 10,000 rows.")
        try:
            with transaction.atomic():
                for number, row in enumerate(rows, start=2):
                    try:
                        donor_name = row["donor"].strip()
                        if not donor_name:
                            raise ValueError("Donor name is required")
                        donor, _ = Donor.objects.get_or_create(organization=org, name=donor_name)
                        donor.full_clean()
                        amount = Decimal(row["amount"])
                        if not amount.is_finite():
                            raise ValueError("Amount must be finite")
                        grant = Grant(
                            organization=org,
                            donor=donor,
                            reference=row["reference"].strip(),
                            title=row["title"].strip(),
                            amount=amount,
                            currency=row["currency"].strip(),
                            start_date=date.fromisoformat(row["start_date"]),
                            end_date=date.fromisoformat(row["end_date"]),
                            status=row["status"].strip(),
                            description=row.get("description", ""),
                        )
                        grant.full_clean()
                        grant.save()
                    except (
                        ValueError,
                        InvalidOperation,
                        ValidationError,
                        AttributeError,
                        TypeError,
                    ) as exc:
                        raise CommandError(f"Row {number}: {exc}") from exc
                if not options["apply"]:
                    transaction.set_rollback(True)
        except CommandError:
            raise
        mode = "Imported" if options["apply"] else "Validated (dry run; no data saved)"
        self.stdout.write(f"{mode}: {len(rows)} grants for {org.name}.")
