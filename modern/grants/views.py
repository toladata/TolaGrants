"""All data access starts with a verified organization membership."""

import csv
from collections.abc import Callable
from functools import wraps
from typing import Any

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import HttpRequest, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import (
    DonorForm,
    ExpenseForm,
    GrantForm,
    KPIForm,
    ObservationForm,
    OrganizationForm,
    ReportForm,
)
from .models import KPI, Donor, DonorReport, Expense, Grant, Membership, Observation
from .services import grant_spent, kpi_summary, report_snapshot


def workspace(view: Callable) -> Callable:
    @login_required
    @wraps(view)
    def wrapped(request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        memberships = Membership.objects.filter(user=request.user).select_related("organization")
        member = (
            memberships.filter(organization_id=request.session.get("organization_id")).first()
            or memberships.first()
        )
        if member is None:
            return redirect("onboard")
        request.organization = member.organization
        request.membership = member
        request.memberships = memberships
        return view(request, *args, **kwargs)

    return wrapped


def context(request: HttpRequest, **extra: Any) -> dict[str, Any]:
    return {
        "organization": request.organization,
        "memberships": request.memberships,
        "can_edit": request.membership.role in {"owner", "editor"},
        **extra,
    }


def editable(request: HttpRequest) -> None:
    if request.membership.role not in {"owner", "editor"}:
        raise PermissionDenied("Your membership is read-only.")


def grant_for(request: HttpRequest, pk: int) -> Grant:
    return get_object_or_404(
        Grant.objects.select_related("donor", "organization"),
        pk=pk,
        organization=request.organization,
    )


@login_required
def onboard(request: HttpRequest) -> HttpResponse:
    form = OrganizationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            org = form.save()
            Membership.objects.create(user=request.user, organization=org, role="owner")
        request.session["organization_id"] = org.pk
        return redirect("dashboard")
    return render(request, "grants/onboard.html", {"form": form})


@workspace
@require_POST
def switch_org(request: HttpRequest) -> HttpResponse:
    try:
        organization_id = int(request.POST.get("organization", ""))
    except (TypeError, ValueError):
        return HttpResponseBadRequest("Choose a valid organization.")
    member = get_object_or_404(Membership, user=request.user, organization_id=organization_id)
    request.session["organization_id"] = member.organization_id
    return redirect("dashboard")


@workspace
def dashboard(request: HttpRequest) -> HttpResponse:
    grants = Grant.objects.filter(organization=request.organization).select_related("donor")
    reports = DonorReport.objects.filter(grant__organization=request.organization)
    totals = list(
        grants.values("currency")
        .annotate(awarded=Sum("amount"), count=Count("pk"))
        .order_by("currency")
    )
    for total in totals:
        total["spent"] = (
            Expense.objects.filter(
                grant__organization=request.organization, grant__currency=total["currency"]
            ).aggregate(v=Sum("amount"))["v"]
            or 0
        )
    return render(
        request,
        "grants/dashboard.html",
        context(
            request,
            grants=grants[:6],
            active=grants.filter(status="active").count(),
            donor_count=Donor.objects.filter(organization=request.organization).count(),
            pending=reports.filter(finalized_at__isnull=True).count(),
            overdue=reports.filter(
                finalized_at__isnull=True, due_date__lt=timezone.localdate()
            ).count(),
            reports=reports.filter(finalized_at__isnull=True).select_related("grant")[:5],
            totals=totals,
        ),
    )


@workspace
def grant_list(request: HttpRequest) -> HttpResponse:
    query = request.GET.get("q", "").strip()[:200]
    grants = Grant.objects.filter(organization=request.organization).select_related("donor")
    if query:
        grants = grants.filter(
            Q(title__icontains=query)
            | Q(reference__icontains=query)
            | Q(donor__name__icontains=query)
        )
    status = request.GET.get("status", "")
    if status in dict(Grant.STATUS):
        grants = grants.filter(status=status)
    template = (
        "grants/grant_rows.html"
        if request.headers.get("HX-Request") == "true"
        else "grants/grant_list.html"
    )
    response = render(request, template, context(request, grants=grants, q=query, status=status))
    response["Vary"] = "HX-Request, Cookie"
    response["Cache-Control"] = "no-store"
    return response


@workspace
def grant_detail(request: HttpRequest, pk: int) -> HttpResponse:
    grant = grant_for(request, pk)
    spent = grant_spent(grant)
    return render(
        request,
        "grants/grant_detail.html",
        context(
            request,
            grant=grant,
            spent=spent,
            remaining=grant.amount - spent,
            kpis=[kpi_summary(k) for k in grant.kpis.prefetch_related("observations")],
            expenses=grant.expenses.all()[:20],
            observations=Observation.objects.filter(kpi__grant=grant)
            .select_related("kpi", "created_by")
            .order_by("-date", "-pk")[:30],
            reports=grant.reports.all(),
        ),
    )


@workspace
def grant_edit(request: HttpRequest, pk: int | None = None) -> HttpResponse:
    editable(request)
    grant = grant_for(request, pk) if pk else Grant(organization=request.organization)
    form = GrantForm(request.POST or None, instance=grant, organization=request.organization)
    if request.method == "POST" and form.is_valid():
        # Don't invalidate existing dated evidence when shortening a grant.
        dates_invalid = pk and (
            Observation.objects.filter(kpi__grant=grant)
            .filter(Q(date__lt=grant.start_date) | Q(date__gt=grant.end_date))
            .exists()
            or grant.expenses.filter(
                Q(date__lt=grant.start_date) | Q(date__gt=grant.end_date)
            ).exists()
            or grant.reports.filter(
                Q(period_start__lt=grant.start_date) | Q(period_end__gt=grant.end_date)
            ).exists()
        )
        duplicate = (
            Grant.objects.filter(organization=request.organization, reference=grant.reference)
            .exclude(pk=grant.pk)
            .exists()
        )
        currency_changed = (
            pk
            and Grant.objects.get(pk=pk).currency != grant.currency
            and (grant.expenses.exists() or grant.reports.exists())
        )
        if dates_invalid:
            form.add_error(
                None, "Grant dates must include all existing results, expenses and reports."
            )
        elif duplicate:
            form.add_error("reference", "This reference is already used in your organization.")
        elif currency_changed:
            form.add_error(
                "currency", "Currency cannot change after expenses or reports have been recorded."
            )
        else:
            form.save()
            messages.success(request, "Grant saved.")
            return redirect("grant_detail", pk=grant.pk)
    return render(
        request,
        "grants/form.html",
        context(
            request, form=form, title="Edit grant" if pk else "Create a grant", back="grant_list"
        ),
    )


@workspace
def donor_list(request: HttpRequest) -> HttpResponse:
    return render(
        request,
        "grants/donors.html",
        context(
            request,
            donors=Donor.objects.filter(organization=request.organization).annotate(
                grant_count=Count("grants")
            ),
        ),
    )


@workspace
def donor_edit(request: HttpRequest, pk: int | None = None) -> HttpResponse:
    editable(request)
    donor = (
        get_object_or_404(Donor, pk=pk, organization=request.organization)
        if pk
        else Donor(organization=request.organization)
    )
    form = DonorForm(request.POST or None, instance=donor)
    if request.method == "POST" and form.is_valid():
        if (
            Donor.objects.filter(organization=request.organization, name=form.cleaned_data["name"])
            .exclude(pk=donor.pk)
            .exists()
        ):
            form.add_error("name", "This donor already exists.")
        else:
            form.save()
            messages.success(request, "Donor saved.")
            return redirect("donor_list")
    return render(
        request,
        "grants/form.html",
        context(request, form=form, title="Edit donor" if pk else "Add a donor", back="donor_list"),
    )


@workspace
def grant_child(request: HttpRequest, pk: int, kind: str) -> HttpResponse:
    editable(request)
    grant = grant_for(request, pk)
    choices = {
        "kpi": (KPIForm, KPI(grant=grant), "Define a KPI"),
        "expense": (ExpenseForm, Expense(grant=grant, created_by=request.user), "Record spending"),
        "report": (
            ReportForm,
            DonorReport(grant=grant, created_by=request.user),
            "Plan a donor report",
        ),
    }
    form_class, instance, title = choices[kind]
    form = form_class(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Saved successfully.")
        return redirect("grant_detail", pk=pk)
    return render(
        request, "grants/form.html", context(request, form=form, title=title, grant=grant)
    )


@workspace
def observation_create(request: HttpRequest, pk: int) -> HttpResponse:
    editable(request)
    kpi = get_object_or_404(
        KPI.objects.select_related("grant"), pk=pk, grant__organization=request.organization
    )
    form = ObservationForm(
        request.POST or None, instance=Observation(kpi=kpi, created_by=request.user)
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "KPI result recorded with evidence.")
        return redirect("grant_detail", pk=kpi.grant_id)
    return render(
        request,
        "grants/form.html",
        context(request, form=form, title="Record result · " + kpi.name, grant=kpi.grant),
    )


@workspace
def report_list(request: HttpRequest) -> HttpResponse:
    reports = DonorReport.objects.filter(grant__organization=request.organization).select_related(
        "grant", "grant__donor"
    )
    return render(
        request,
        "grants/reports.html",
        context(request, reports=reports, today=timezone.localdate()),
    )


@workspace
def report_detail(request: HttpRequest, pk: int) -> HttpResponse:
    report = get_object_or_404(
        DonorReport.objects.select_related("grant__organization", "grant__donor"),
        pk=pk,
        grant__organization=request.organization,
    )
    data = report.snapshot if report.finalized_at else report_snapshot(report)
    return render(request, "grants/report_detail.html", context(request, report=report, data=data))


@workspace
def report_edit(request: HttpRequest, pk: int) -> HttpResponse:
    editable(request)
    report = get_object_or_404(DonorReport, pk=pk, grant__organization=request.organization)
    if report.finalized_at:
        raise PermissionDenied("Finalized reports cannot be edited. Create a corrected report.")
    form = ReportForm(request.POST or None, instance=report)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("report_detail", pk=pk)
    return render(
        request,
        "grants/form.html",
        context(request, form=form, title="Edit donor report", grant=report.grant),
    )


@workspace
@require_POST
def report_finalize(request: HttpRequest, pk: int) -> HttpResponse:
    editable(request)
    with transaction.atomic():
        report = get_object_or_404(
            DonorReport.objects.select_for_update().select_related(
                "grant__donor", "grant__organization"
            ),
            pk=pk,
            grant__organization=request.organization,
        )
        if not report.finalized_at:
            report.snapshot = report_snapshot(report)
            report.finalized_at = timezone.now()
            report.save(update_fields=["snapshot", "finalized_at"])
    messages.success(request, "Report finalized. Its figures and narrative are now preserved.")
    return redirect("report_detail", pk=pk)


@workspace
def report_csv(request: HttpRequest, pk: int) -> HttpResponse:
    report = get_object_or_404(
        DonorReport.objects.select_related("grant__organization", "grant__donor"),
        pk=pk,
        grant__organization=request.organization,
    )
    data = report.snapshot if report.finalized_at else report_snapshot(report)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="report-{pk}.csv"'
    response["Cache-Control"] = "no-store"
    writer = csv.writer(response)

    def row(values: list) -> None:
        writer.writerow(
            [
                "'" + str(v) if str(v).lstrip().startswith(("=", "+", "-", "@")) else v
                for v in values
            ]
        )

    for key in [
        "title",
        "organization",
        "grant",
        "reference",
        "donor",
        "currency",
        "period_start",
        "period_end",
        "award",
        "spent",
        "cumulative_spent",
        "remaining",
        "narrative",
    ]:
        row([key, data[key]])
    row(["KPI", "Unit", "Baseline", "Target", "Actual", "Progress %", "Aggregation"])
    for k in data["kpis"]:
        row(
            [
                k["name"],
                k["unit"],
                k["baseline"],
                k["target"],
                k["actual"] if k["actual"] is not None else "No data",
                k["progress"] or "",
                k["aggregation"],
            ]
        )
    return response


@workspace
def team(request: HttpRequest) -> HttpResponse:
    from .forms import TeamMemberForm

    if request.membership.role != "owner":
        raise PermissionDenied("Only workspace owners can manage the team.")
    form = TeamMemberForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save()
            Membership.objects.create(
                user=user, organization=request.organization, role=form.cleaned_data["role"]
            )
        messages.success(
            request, "Account created. Share the temporary password securely; no email was sent."
        )
        return redirect("team")
    return render(
        request,
        "grants/team.html",
        context(
            request,
            form=form,
            team=Membership.objects.filter(organization=request.organization).select_related(
                "user"
            ),
        ),
    )


@workspace
@require_POST
def member_remove(request: HttpRequest, pk: int) -> HttpResponse:
    if request.membership.role != "owner":
        raise PermissionDenied
    member = get_object_or_404(Membership, pk=pk, organization=request.organization)
    if member.user_id == request.user.pk or member.role == "owner":
        raise PermissionDenied("Owner memberships cannot be removed here.")
    member.delete()
    messages.success(
        request, "Workspace access removed. The user account and audit history were preserved."
    )
    return redirect("team")


@workspace
def kpi_edit(request: HttpRequest, pk: int) -> HttpResponse:
    editable(request)
    kpi = get_object_or_404(
        KPI.objects.select_related("grant"), pk=pk, grant__organization=request.organization
    )
    original_unit, original_aggregation = kpi.unit, kpi.aggregation
    form = KPIForm(request.POST or None, instance=kpi)
    if request.method == "POST" and form.is_valid():
        if kpi.observations.exists() and (
            kpi.unit != original_unit or kpi.aggregation != original_aggregation
        ):
            form.add_error(
                None,
                "This KPI already has results. Create a new KPI to change its unit or aggregation.",
            )
        else:
            form.save()
            messages.success(request, "KPI updated. Finalized reports remain unchanged.")
            return redirect("grant_detail", pk=kpi.grant_id)
    return render(
        request, "grants/form.html", context(request, form=form, title="Edit KPI", grant=kpi.grant)
    )


@workspace
def entry_edit(request: HttpRequest, pk: int, kind: str) -> HttpResponse:
    editable(request)
    if kind == "observation":
        instance = get_object_or_404(
            Observation.objects.select_related("kpi__grant"),
            pk=pk,
            kpi__grant__organization=request.organization,
        )
        grant = instance.kpi.grant
        form = ObservationForm(request.POST or None, instance=instance)
        title = "Correct KPI result"
    else:
        instance = get_object_or_404(
            Expense.objects.select_related("grant"), pk=pk, grant__organization=request.organization
        )
        grant = instance.grant
        form = ExpenseForm(request.POST or None, instance=instance)
        title = "Correct expense"
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(
            request,
            "Correction saved. Finalized reports remain unchanged; draft reports use the correction.",
        )
        return redirect("grant_detail", pk=grant.pk)
    return render(
        request, "grants/form.html", context(request, form=form, title=title, grant=grant)
    )
