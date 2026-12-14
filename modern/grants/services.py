"""Scoped report generation; finalized snapshots are independent of later edits."""

from decimal import Decimal
from typing import Any

from django.db.models import Sum

from .metrics import aggregate, progress
from .models import KPI, DonorReport, Grant


def kpi_summary(kpi: KPI, start: object = None, end: object = None) -> dict[str, Any]:
    rows = kpi.observations.order_by("date", "pk")
    if start:
        rows = rows.filter(date__gte=start)
    if end:
        rows = rows.filter(date__lte=end)
    actual = aggregate(rows.values_list("value", flat=True), kpi.aggregation)
    completion = progress(actual, kpi.baseline, kpi.target)
    return {
        "id": kpi.pk,
        "name": kpi.name,
        "unit": kpi.unit,
        "baseline": str(kpi.baseline),
        "target": str(kpi.target),
        "actual": str(actual) if actual is not None else None,
        "progress": str(completion) if completion is not None else None,
        "bar": min(100, completion) if completion is not None else 0,
        "aggregation": kpi.aggregation,
        "direction": kpi.direction,
    }


def report_snapshot(report: DonorReport) -> dict[str, Any]:
    grant = report.grant
    expenses = grant.expenses.filter(date__gte=report.period_start, date__lte=report.period_end)
    spent = expenses.aggregate(total=Sum("amount"))["total"] or Decimal("0")
    cumulative = grant.expenses.filter(date__lte=report.period_end).aggregate(total=Sum("amount"))[
        "total"
    ] or Decimal("0")
    return {
        "schema": 1,
        "organization": grant.organization.name,
        "grant": grant.title,
        "reference": grant.reference,
        "donor": grant.donor.name,
        "currency": grant.currency,
        "award": format(Decimal(grant.amount), ".2f"),
        "spent": format(spent, ".2f"),
        "cumulative_spent": format(cumulative, ".2f"),
        "remaining": format(Decimal(grant.amount) - cumulative, ".2f"),
        "title": report.title,
        "period_start": str(report.period_start),
        "period_end": str(report.period_end),
        "narrative": report.narrative,
        "kpis": [
            {
                k: v
                for k, v in kpi_summary(kpi, report.period_start, report.period_end).items()
                if k != "bar"
            }
            for kpi in grant.kpis.all()
        ],
    }


def grant_spent(grant: Grant) -> Decimal:
    return grant.expenses.aggregate(total=Sum("amount"))["total"] or Decimal("0")
