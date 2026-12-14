import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from grants.models import (
    Donor,
    Grant,
    Membership,
    Organization,
    Program,
    ProgramFunding,
    ProgramReport,
)


@pytest.fixture
def program(workspace):
    _, org, _, grant = workspace
    p = Program.objects.create(
        organization=org,
        title="Health",
        start_date=grant.start_date,
        end_date=grant.end_date,
        amount=500,
    )
    ProgramFunding.objects.create(program=p, grant=grant, amount=300)
    return p


def test_funding(program, workspace):
    _, org, donor, g = workspace
    for scope in (org, Organization.objects.create(name="Other")):
        grant = Grant.objects.create(
            organization=scope,
            donor=Donor.objects.create(organization=scope, name="Other"),
            reference="2",
            title="Other",
            amount=500,
            start_date=g.start_date,
            end_date=g.end_date,
        )
        if scope == org:
            ProgramFunding.objects.create(program=program, grant=grant, amount=200)
        with pytest.raises(ValidationError):
            ProgramFunding.objects.create(program=program, grant=grant, amount=100)
    assert program.funding.count() == 2


def test_flow(program, signed_in, workspace):
    c = signed_in
    url = f"/programs/{program.pk}/"
    assert c.get("/programs/").status_code == 200
    assert (
        c.post(
            url + "kpi/",
            dict(name="Delay", unit="days", baseline=10, target=2, aggregation="latest"),
        ).status_code
        == 302
    )
    assert b"No data" in c.get(url).content
    upload = c.post(
        url + "import/",
        dict(
            source="Partner",
            file=SimpleUploadedFile(
                "data.csv",
                b"when,site,count,id,metric,days\n2026-04-01,East,24,abc,Delay,6\n2026-05-01,West,13,def,Delay,2\n",
            ),
        ),
    )
    mapping = dict(
        date="when",
        location="site",
        beneficiaries="count",
        reference="id",
        kpi="metric",
        value="days",
        token=upload.context["token"],
    )
    preview = c.post(url + "import/", mapping)
    assert not program.results.exists()
    token = preview.context["token"]
    assert c.post(url + "import/", dict(token=token)).status_code == 302
    c.post(url + "import/", dict(token=token))
    assert program.results.count() == 2
    assert b"24 beneficiary contacts" in c.get(url + "?location=East").content
    assert (
        c.post(
            url + "schedule/",
            dict(
                donor=workspace[2].pk,
                start="2026-04-01",
                end="2026-04-30",
                due="2026-05-10",
                narrative="April",
            ),
        ).status_code
        == 302
    )
    item = ProgramReport.objects.get()
    path = f"/program-reports/{item.pk}/"
    assert b"50.0%" in c.get(path).content
    assert c.post(path + "finalize/").status_code == 302
    program.results.all().delete()
    assert b"24 beneficiary contacts" in c.get(path).content
    item.refresh_from_db()
    with pytest.raises(ValidationError):
        item.save()


def test_access(program, signed_in, workspace):
    url = f"/programs/{program.pk}/"
    Membership.objects.update(role="viewer")
    assert signed_in.post(url + "result/", {}).status_code == 403
    assert signed_in.get(url + "import/").status_code == 403
    Membership.objects.update(organization=Organization.objects.create(name="Other"), role="editor")
    assert signed_in.get(url).status_code == 404
    assert signed_in.get(url + "import/").status_code == 404


def test_entry_and_mapping_errors(signed_in, workspace):
    c = signed_in
    response = c.post(
        "/programs/new/",
        dict(
            title="Community",
            start_date="2026-01-01",
            end_date="2026-12-31",
            amount=300,
            currency="USD",
        ),
    )
    assert response.status_code == 302
    url = response.url
    assert c.post(url + "fund/", dict(grant=workspace[3].pk, amount=100)).status_code == 302
    assert (
        c.post(
            url + "result/",
            dict(
                date="2026-02-02",
                location="North",
                beneficiaries=12,
                source="Field",
                reference="01",
            ),
        ).status_code
        == 302
    )
    assert b"12 beneficiary contacts" in c.get(url).content
    upload = c.post(
        url + "import/",
        dict(
            source="Partner",
            file=SimpleUploadedFile(
                "data.csv", b"when,site,count,id\n2026-04-01,East,24,abc\nbad,West,13,def\n"
            ),
        ),
    )
    mapping = dict(
        date="when",
        location="site",
        beneficiaries="count",
        reference="id",
        token=upload.context["token"],
    )
    assert c.post(url + "import/", mapping).context["error"]
    assert Program.objects.get().results.count() == 1
    assert c.post(url + "import/", {"token": "bogus"}).context["error"]
