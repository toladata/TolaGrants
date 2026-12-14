from datetime import date
from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client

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
from grants.services import report_snapshot

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("path", ["/", "/grants/", "/donors/", "/reports/", "/team/"])
def test_login_required(client, path):
    assert client.get(path).status_code == 302


@pytest.mark.parametrize(
    "path", ["/", "/grants/", "/donors/", "/reports/", "/team/", "/grants/new/", "/donors/new/"]
)
def test_pages_render(signed_in, path):
    assert signed_in.get(path).status_code == 200


def test_tenant_isolation(signed_in, workspace, django_user_model):
    other = Organization.objects.create(name="Private Org")
    donor = Donor.objects.create(organization=other, name="Private Donor")
    grant = Grant.objects.create(
        organization=other,
        donor=donor,
        title="Hidden grant",
        reference="GR-1",
        amount=500,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )
    kpi = KPI.objects.create(grant=grant, name="Secret KPI", target=100)
    report = DonorReport.objects.create(
        grant=grant,
        title="Hidden report",
        period_start=date(2026, 1, 1),
        period_end=date(2026, 6, 30),
        due_date=date(2026, 7, 1),
        created_by=workspace[0],
    )
    for path in [
        f"/grants/{grant.pk}/",
        f"/grants/{grant.pk}/edit/",
        f"/grants/{grant.pk}/expenses/new/",
        f"/grants/{grant.pk}/kpis/new/",
        f"/kpis/{kpi.pk}/results/new/",
        f"/reports/{report.pk}/",
        f"/reports/{report.pk}/edit/",
        f"/reports/{report.pk}/export/",
        f"/donors/{donor.pk}/edit/",
    ]:
        assert signed_in.get(path).status_code == 404, path
    assert signed_in.post(f"/reports/{report.pk}/finalize/").status_code == 404
    assert signed_in.post("/organization/switch/", {"organization": other.pk}).status_code == 404
    for path in ["/", "/grants/", "/donors/", "/reports/"]:
        assert "Hidden" not in signed_in.get(path).content.decode()
    assert "Hidden" not in signed_in.get("/grants/", HTTP_HX_REQUEST="true").content.decode()


def test_viewer_cannot_write(signed_in, workspace):
    user, org, _, grant = workspace
    Membership.objects.filter(user=user, organization=org).update(role="viewer")
    for path in [
        "/grants/new/",
        f"/grants/{grant.pk}/edit/",
        "/donors/new/",
        f"/grants/{grant.pk}/kpis/new/",
        f"/grants/{grant.pk}/expenses/new/",
        f"/grants/{grant.pk}/reports/new/",
        "/team/",
    ]:
        assert signed_in.post(path, {}).status_code == 403, path
    assert signed_in.get(f"/grants/{grant.pk}/").status_code == 200


def test_grant_validation_and_foreign_donor(signed_in, workspace):
    _, org, donor, grant = workspace
    payload = {
        "title": "Second",
        "reference": "GR-1",
        "donor": donor.pk,
        "amount": "10.10",
        "currency": "USD",
        "start_date": "2026-01-01",
        "end_date": "2026-12-31",
        "status": "active",
    }
    assert signed_in.post("/grants/new/", payload).status_code == 200
    assert Grant.objects.count() == 1
    payload["reference"] = "GR-2"
    payload["donor"] = Donor.objects.create(
        organization=Organization.objects.create(name="Other"), name="Other"
    ).pk
    assert signed_in.post("/grants/new/", payload).status_code == 200
    assert Grant.objects.count() == 1
    payload["donor"] = donor.pk
    assert signed_in.post("/grants/new/", payload).status_code == 302
    assert Grant.objects.get(reference="GR-2").amount == Decimal("10.10")


def test_kpi_and_expense_validation(signed_in, workspace):
    user, _, _, grant = workspace
    payload = {
        "name": "Waiting time",
        "unit": "days",
        "baseline": "50",
        "target": "10",
        "direction": "decrease",
        "aggregation": "latest",
    }
    assert signed_in.post(f"/grants/{grant.pk}/kpis/new/", payload).status_code == 302
    kpi = grant.kpis.get()
    assert (
        signed_in.post(
            f"/kpis/{kpi.pk}/results/new/",
            {"date": "2025-01-01", "value": 30, "evidence": "Record"},
        ).status_code
        == 200
    )
    assert not kpi.observations.exists()
    assert (
        signed_in.post(
            f"/kpis/{kpi.pk}/results/new/",
            {"date": "2026-06-01", "value": 30, "evidence": "Record"},
        ).status_code
        == 302
    )
    assert (
        signed_in.post(
            f"/grants/{grant.pk}/expenses/new/",
            {"date": "2026-06-01", "amount": "-4", "description": "Bad"},
        ).status_code
        == 200
    )
    assert not grant.expenses.exists()
    assert (
        signed_in.post(
            f"/grants/{grant.pk}/expenses/new/",
            {"date": "2026-06-01", "amount": "4.25", "description": "Materials"},
        ).status_code
        == 302
    )
    assert grant.expenses.get().created_by == user


def test_reports_period_and_snapshot(signed_in, workspace):
    user, _, _, grant = workspace
    kpi = KPI.objects.create(grant=grant, name="People", target=100)
    for month, value in [(2, 30), (8, 40)]:
        Observation.objects.create(
            kpi=kpi, date=date(2026, month, 1), value=value, evidence="Log", created_by=user
        )
        Expense.objects.create(
            grant=grant,
            date=date(2026, month, 1),
            amount=value,
            description="Supplies",
            created_by=user,
        )
    report = DonorReport.objects.create(
        grant=grant,
        title="Midyear",
        period_start=date(2026, 1, 1),
        period_end=date(2026, 6, 30),
        due_date=date(2026, 7, 15),
        created_by=user,
        narrative="Real progress",
    )
    snapshot = report_snapshot(report)
    assert Decimal(snapshot["spent"]) == Decimal("30")
    assert snapshot["kpis"][0]["actual"] == "30.00"
    assert signed_in.get(f"/reports/{report.pk}/finalize/").status_code == 405
    assert signed_in.post(f"/reports/{report.pk}/finalize/").status_code == 302
    report.refresh_from_db()
    old = report.snapshot
    Observation.objects.filter(kpi=kpi).update(value=999)
    grant.title = "Changed title"
    grant.save()
    assert signed_in.post(f"/reports/{report.pk}/finalize/").status_code == 302
    report.refresh_from_db()
    assert report.snapshot == old
    assert signed_in.post(f"/reports/{report.pk}/edit/", {}).status_code == 403
    html = signed_in.get(f"/reports/{report.pk}/").content.decode()
    assert "Community health" in html and "Changed title" not in html
    assert signed_in.get(f"/reports/{report.pk}/export/").status_code == 200


def test_htmx_search_and_no_javascript_fallback(signed_in, workspace):
    partial = signed_in.get("/grants/?q=Community", HTTP_HX_REQUEST="true")
    assert partial.status_code == 200 and b"Community health" in partial.content
    assert b"<html" not in partial.content
    assert "HX-Request" in partial["Vary"]
    full = signed_in.get("/grants/?q=missing")
    assert b"<html" in full.content and b"No grants to show" in full.content


def test_csrf_enforced(workspace):
    client = Client(enforce_csrf_checks=True)
    client.force_login(workspace[0])
    assert client.post("/donors/new/", {"name": "Forged"}).status_code == 403


def test_csv_formula_is_escaped(signed_in, workspace):
    user, _, _, grant = workspace
    report = DonorReport.objects.create(
        grant=grant,
        title="=SUM(A1)",
        period_start=grant.start_date,
        period_end=grant.end_date,
        due_date=grant.end_date,
        created_by=user,
        narrative="@BAD",
    )
    output = signed_in.get(f"/reports/{report.pk}/export/").content.decode()
    assert "'=SUM(A1)" in output and "'@BAD" in output


def test_import_dry_run_apply_and_rollback(workspace, tmp_path):
    _, org, _, _ = workspace
    csv = tmp_path / "grants.csv"
    header = "reference,title,donor,amount,currency,start_date,end_date,status\n"
    row = "LEG-1,Imported,Legacy donor,12.34,USD,2026-01-01,2026-12-31,active\n"
    csv.write_text(header + row)
    call_command("import_grants", str(csv), organization=org.pk, stdout=StringIO())
    assert not Grant.objects.filter(reference="LEG-1").exists()
    assert not Donor.objects.filter(name="Legacy donor").exists()
    call_command("import_grants", str(csv), organization=org.pk, apply=True, stdout=StringIO())
    assert Grant.objects.get(reference="LEG-1").amount == Decimal("12.34")
    with pytest.raises(CommandError):
        call_command("import_grants", str(csv), organization=org.pk, apply=True, stdout=StringIO())
    csv.write_text(
        header
        + row.replace("LEG-1", "LEG-2")
        + row.replace("LEG-1", "LEG-3").replace("12.34", "bad")
    )
    with pytest.raises(CommandError):
        call_command("import_grants", str(csv), organization=org.pk, apply=True, stdout=StringIO())
    assert not Grant.objects.filter(reference="LEG-2").exists()


def test_team_owner_and_editor(signed_in, workspace):
    assert (
        signed_in.post(
            "/team/",
            {
                "username": "newperson",
                "email": "new@example.org",
                "password1": "Strong-new-password-478!",
                "password2": "Strong-new-password-478!",
                "role": "editor",
            },
        ).status_code
        == 302
    )
    member = Membership.objects.get(user__username="newperson")
    assert member.organization == workspace[1] and member.role == "editor"
    assert signed_in.post(f"/team/{member.pk}/remove/").status_code == 302
    assert not Membership.objects.filter(pk=member.pk).exists()
    owner = Membership.objects.get(user=workspace[0])
    assert signed_in.post(f"/team/{owner.pk}/remove/").status_code == 403


def test_corrections_and_kpi_units(signed_in, workspace):
    user, _, _, grant = workspace
    kpi = KPI.objects.create(grant=grant, name="People", target=100)
    observation = Observation.objects.create(
        kpi=kpi, date=date(2026, 2, 1), value=10, evidence="Original log", created_by=user
    )
    expense = Expense.objects.create(
        grant=grant,
        date=date(2026, 2, 1),
        amount=10,
        description="Original receipt",
        created_by=user,
    )
    assert (
        signed_in.post(
            f"/results/{observation.pk}/edit/",
            {"date": "2026-02-01", "value": "12", "evidence": "Corrected log"},
        ).status_code
        == 302
    )
    observation.refresh_from_db()
    assert observation.value == 12 and observation.created_by == user
    assert (
        signed_in.post(
            f"/expenses/{expense.pk}/edit/",
            {"date": "2026-02-01", "amount": "12.34", "description": "Corrected receipt"},
        ).status_code
        == 302
    )
    expense.refresh_from_db()
    assert expense.amount == Decimal("12.34")
    assert (
        signed_in.post(
            f"/kpis/{kpi.pk}/edit/",
            {
                "name": "People",
                "unit": "percent",
                "baseline": "0",
                "target": "200",
                "direction": "increase",
                "aggregation": "average",
            },
        ).status_code
        == 200
    )
    kpi.refresh_from_db()
    assert kpi.unit == "people" and kpi.aggregation == "sum"
    assert (
        signed_in.post(
            f"/kpis/{kpi.pk}/edit/",
            {
                "name": "People",
                "unit": "people",
                "baseline": "0",
                "target": "200",
                "direction": "increase",
                "aggregation": "sum",
            },
        ).status_code
        == 302
    )
    Membership.objects.filter(user=user).delete()
    assert signed_in.get(f"/results/{observation.pk}/edit/").status_code == 302


def test_invalid_organization_switch(signed_in):
    assert (
        signed_in.post("/organization/switch/", {"organization": "not-a-number"}).status_code == 400
    )


def test_grant_dates_and_currency_protect_existing_records(signed_in, workspace):
    user, _, donor, grant = workspace
    Expense.objects.create(
        grant=grant, date=date(2026, 2, 1), amount=10, description="Receipt", created_by=user
    )
    payload = {
        "title": grant.title,
        "reference": grant.reference,
        "donor": donor.pk,
        "amount": "10000.50",
        "currency": "EUR",
        "start_date": "2026-01-01",
        "end_date": "2026-12-31",
        "status": "active",
    }
    assert signed_in.post(f"/grants/{grant.pk}/edit/", payload).status_code == 200
    grant.refresh_from_db()
    assert grant.currency == "USD"
    payload.update(currency="USD", start_date="2026-03-01")
    assert signed_in.post(f"/grants/{grant.pk}/edit/", payload).status_code == 200
    grant.refresh_from_db()
    assert grant.start_date == date(2026, 1, 1)
