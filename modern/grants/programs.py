import csv
import io
import secrets
from datetime import date
from typing import Any

from django import forms
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import localdate
from django.views.decorators.http import require_POST

from . import partner
from .metrics import aggregate, progress
from .models import Donor, Grant, Program, ProgramFunding, ProgramKPI, ProgramReport, ProgramResult
from .views import context, editable, workspace


def summary(program: Program, start: Any, end: Any, place: str = "") -> dict:
    rows = program.results.filter(date__range=(start, end))
    if place:
        rows = rows.filter(location=place)
    metrics = []
    for k in program.indicators.all():
        actual = aggregate(rows.filter(kpi=k).values_list("value", flat=True), k.aggregation)
        pct = progress(actual, k.baseline, k.target)
        metrics.append(
            dict(
                name=k.name,
                unit=k.unit,
                target=str(k.target),
                actual=str(actual) if actual is not None else "No data",
                progress=f"{pct}%" if pct is not None else "—",
            )
        )
    return dict(
        funding=[
            dict(
                title=f.grant.title,
                donor=f.grant.donor.name,
                currency=f.grant.currency,
                amount=str(f.amount),
            )
            for f in program.funding.select_related("grant__donor").order_by("grant_id")
        ],
        sources=list(rows.values("source").annotate(n=Sum("beneficiaries")).order_by("source")),
        metrics=metrics,
        total=rows.aggregate(n=Sum("beneficiaries"))["n"] or 0,
        places=list(rows.values("location").annotate(n=Sum("beneficiaries")).order_by("location")),
    )


@workspace
def index(request: HttpRequest) -> HttpResponse:
    programs = Program.objects.filter(organization=request.organization)
    return render(
        request,
        "grants/programs.html",
        context(
            request,
            programs=programs,
            today=localdate(),
            timeline=ProgramReport.objects.filter(program__in=programs).select_related(
                "program", "donor"
            ),
        ),
    )


def scoped(request: HttpRequest, pk: int) -> Program:
    return get_object_or_404(Program, organization=request.organization, pk=pk)


@workspace
def detail(request: HttpRequest, pk: int) -> HttpResponse:
    p = scoped(request, pk)
    place = request.GET.get("location", "")
    rows = p.results.filter(location=place) if place else p.results.all()
    return render(
        request,
        "grants/programs.html",
        context(
            request,
            p=p,
            place=place,
            locations=p.results.order_by("location").values_list("location", flat=True).distinct(),
            data=summary(p, p.start_date, p.end_date, place),
            rows=rows.select_related("kpi").reverse()[:50],
            timeline=p.deadlines.select_related("donor"),
            today=localdate(),
        ),
    )


KINDS = {
    "new": (Program, "New program", "title description start_date end_date amount currency"),
    "fund": (ProgramFunding, "Link a grant", "grant amount"),
    "kpi": (ProgramKPI, "New program KPI", "name unit baseline target aggregation"),
    "result": (
        ProgramResult,
        "Record reach and results",
        "date location beneficiaries kpi value source reference",
    ),
    "schedule": (ProgramReport, "Schedule donor report", "donor start end due narrative"),
}


@workspace
def add(request: HttpRequest, kind: str, pk: int | None = None) -> HttpResponse:
    editable(request)
    if kind not in KINDS or (pk is None) != (kind == "new"):
        raise Http404
    model, title, fields = KINDS[kind]
    p = scoped(request, pk) if pk is not None else None
    instance = model(program=p) if p else Program(organization=request.organization)
    form = forms.modelform_factory(
        model,
        fields=fields.split(),
        widgets={
            n: forms.DateInput(attrs={"type": "date"})
            for n in ("start_date", "end_date", "start", "end", "date", "due")
        },
    )(request.POST or None, instance=instance)
    if kind == "fund":
        form.fields["grant"].queryset = Grant.objects.filter(
            organization=request.organization, currency=p.currency
        )
    if kind == "result":
        form.fields["kpi"].queryset = p.indicators.all()
    if kind == "schedule":
        form.fields["donor"].queryset = Donor.objects.filter(
            organization=request.organization, grants__in=p.funding.values("grant")
        ).distinct()
    if form.is_valid():
        try:
            with transaction.atomic():
                obj = form.save(commit=False)
                if kind == "result" and obj.source.strip().casefold().startswith("api:"):
                    raise ValidationError("API source names are reserved for connected imports.")
                obj.full_clean()
                obj.save()
            return redirect("program", pk=pk or obj.pk)
        except (ValidationError, IntegrityError) as exc:
            form.add_error(
                None,
                " ".join(exc.messages) if isinstance(exc, ValidationError) else "Duplicate record.",
            )
    return render(
        request, "grants/form.html", context(request, title=title, form=form, back="programs")
    )


def report_data(item: ProgramReport) -> dict:
    return dict(
        summary(item.program, item.start, item.end),
        donor=item.donor.name,
        title=item.program.title,
        narrative=item.narrative,
        start=str(item.start),
        end=str(item.end),
    )


@workspace
def report(request: HttpRequest, pk: int) -> HttpResponse:
    item = get_object_or_404(ProgramReport, pk=pk, program__organization=request.organization)
    data = item.snapshot or report_data(item)
    return render(request, "grants/program_report.html", context(request, item=item, data=data))


@workspace
@require_POST
@transaction.atomic
def finalize(request: HttpRequest, pk: int) -> HttpResponse:
    editable(request)
    item = get_object_or_404(
        ProgramReport.objects.select_for_update(), pk=pk, program__organization=request.organization
    )
    if not item.snapshot:
        item.snapshot = report_data(item)
        item.save()
    return redirect("program_report", pk=pk)


@workspace
def ingest(request: HttpRequest, pk: int) -> HttpResponse:
    editable(request)
    p = scoped(request, pk)
    ctx = context(request, p=p, feeds=list(partner.sources(p)))
    nonce = request.session.setdefault("program_import_nonce", secrets.token_hex(16))
    salt = f"program-{p.pk}-{request.user.pk}-{nonce}"
    fields = ["date", "location", "beneficiaries", "reference", "kpi", "value"]
    if request.method == "POST":
        try:
            if "feed" in request.POST:
                name = request.POST["feed"]
                rows = partner.load(p, name)
                ctx.update(
                    fields=fields,
                    headers=list(rows[0]),
                    token=signing.dumps(["API: " + name, rows], salt=salt, compress=True),
                )
            elif "file" in request.FILES:
                if request.POST["source"].strip().casefold().startswith("api:"):
                    raise ValueError("Use a different CSV source name.")
                upload = request.FILES["file"]
                if upload.size > 100000:
                    raise ValueError("Use files under 100 KB.")
                reader = csv.DictReader(io.StringIO(upload.read().decode("utf-8-sig")), strict=True)
                headers = reader.fieldnames
                if (
                    not headers
                    or len(headers) > 100
                    or len(set(headers)) != len(headers)
                    or not all(headers)
                ):
                    raise ValueError("Provide unique column names.")
                rows = list(reader)
                if not 1 <= len(rows) <= 500 or any(
                    None in row or None in row.values() for row in rows
                ):
                    raise ValueError("Use 1–500 rows with matching column counts.")
                ctx.update(
                    fields=fields,
                    headers=headers,
                    token=signing.dumps([request.POST["source"], rows], salt=salt, compress=True),
                )
            else:
                payload = signing.loads(request.POST["token"], salt=salt, max_age=900)
                commit = len(payload) == 3
                source, rows = payload[:2]
                if source.startswith("API: ") and source[5:] not in partner.sources(p):
                    raise ValueError("Feed access has changed.")
                mapping = payload[2] if commit else {n: request.POST.get(n, "") for n in fields}
                items = []
                seen = set()
                for num, row in enumerate(rows, 2):
                    args = {n: row[col].strip() for n, col in mapping.items() if col}
                    if not all(args.get(n) for n in fields[:4]):
                        raise ValueError(
                            f"Row {num} needs date, location, beneficiaries and reference."
                        )
                    name = args.pop("kpi", "")
                    k = p.indicators.filter(name=name).first() if name else None
                    if name and not k:
                        raise ValueError(f"Unknown program KPI on row {num}.")
                    if not args.get("value"):
                        args["value"] = None
                    args["date"] = date.fromisoformat(args["date"])
                    item = ProgramResult(program=p, source=source.strip(), kpi=k, **args)
                    item.full_clean()
                    if item.reference in seen:
                        raise ValueError(f"Repeated reference on row {num}.")
                    seen.add(item.reference)
                    items.append(item)
                if commit:
                    with transaction.atomic():
                        ProgramResult.objects.bulk_create(items)
                    return redirect("program", pk=p.pk)
                ctx.update(
                    preview=items,
                    token=signing.dumps([source, rows, mapping], salt=salt, compress=True),
                )
        except (
            ValueError,
            KeyError,
            ValidationError,
            IntegrityError,
            signing.BadSignature,
            csv.Error,
            OverflowError,
        ) as exc:
            ctx["error"] = (
                " ".join(exc.messages)
                if isinstance(exc, ValidationError)
                else str(exc)
                if isinstance(exc, ValueError)
                else "Invalid, duplicate or expired import. Upload again."
            )
    return render(request, "grants/program_import.html", ctx)
