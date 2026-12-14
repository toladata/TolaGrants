import json
from unittest.mock import patch

import pytest

from grants import partner
from grants.models import Grant, Membership, Program, ProgramFunding, ProgramReport


@pytest.fixture
def connected(workspace, settings, monkeypatch):
    _, org, donor, g = workspace
    p = Program.objects.create(
        organization=org,
        title="Maternal health",
        amount=400,
        start_date=g.start_date,
        end_date=g.end_date,
    )
    other = Grant.objects.create(
        organization=org,
        donor=donor,
        reference="X2",
        title="Regional",
        start_date=g.start_date,
        end_date=g.end_date,
        amount=300,
    )
    for grant in [g, other]:
        ProgramFunding.objects.create(program=p, grant=grant, amount=200)
    settings.PROGRAM_FEEDS = {
        str(org.pk): {
            "Field": {
                "programs": [p.pk],
                "url": "https://reports.example.org/data",
                "token_env": "PARTNER_TEST_TOKEN",
            }
        }
    }
    monkeypatch.setenv("PARTNER_TEST_TOKEN", "secret-test-value")
    return p


def test_connected_report(connected, signed_in, workspace):
    p = connected
    url = f"/programs/{p.pk}/"
    path = url + "import/"
    assert b"Field" in signed_in.get(path).content
    p.indicators.create(name="Delay", unit="days", baseline=10, target=2, aggregation="latest")
    with patch("grants.partner.HTTPSConnection") as conn:
        response = conn.return_value.getresponse.return_value
        response.status = 200
        response.headers.get_content_type.return_value = "application/json"
        response.read.return_value = json.dumps(
            dict(
                results=[
                    dict(
                        program_id=p.pk,
                        when="2026-04-01",
                        site="East",
                        people=24,
                        id="abc",
                        delay=6,
                        metric="Delay",
                    )
                ]
            )
        ).encode()
        upload = signed_in.post(path, {"feed": "Field"})
        assert b"secret-test-value" not in upload.content
        conn.return_value.request.assert_called_once_with(
            "GET",
            f"/data?program_id={p.pk}",
            headers={"Accept": "application/json", "Authorization": "Bearer secret-test-value"},
        )
    preview = signed_in.post(
        path,
        dict(
            token=upload.context["token"],
            date="when",
            location="site",
            beneficiaries="people",
            reference="id",
            value="delay",
            kpi="metric",
        ),
    )
    assert not p.results.exists()
    token = preview.context["token"]
    assert signed_in.post(path, dict(token=token)).status_code == 302
    signed_in.post(path, dict(token=token))
    assert p.results.count() == 1
    r = ProgramReport.objects.create(
        program=p,
        donor=workspace[2],
        start=p.start_date,
        end=p.end_date,
        due=p.end_date,
        narrative="Annual",
    )
    report = f"/program-reports/{r.pk}/"
    assert signed_in.post(report + "finalize/").status_code == 302
    p.results.all().delete()
    body = signed_in.get(report).content
    for label in (
        b"API: Field",
        b"Regional",
        b"Community health",
        b"24 beneficiary contacts",
        b"50.0%",
    ):
        assert label in body


def test_access(connected, signed_in, settings):
    path = f"/programs/{connected.pk}/import/"
    with patch("grants.partner.fetch") as fetch:
        settings.PROGRAM_FEEDS = {}
        assert signed_in.post(path, dict(feed="Field")).context["error"]
        Membership.objects.update(role="viewer")
        assert signed_in.post(path, dict(feed="Field")).status_code == 403
        fetch.assert_not_called()


@pytest.mark.parametrize(
    "status,body",
    [
        (302, b""),
        (200, b"x" * 100001),
        (200, b"{}"),
        (200, b'{"results":[{"program_id":-1,"n":1}]}'),
    ],
)
def test_reject_bad_responses(connected, status, body):
    with patch("grants.partner.HTTPSConnection") as conn:
        response = conn.return_value.getresponse.return_value
        response.status = status
        response.headers.get_content_type.return_value = "application/json"
        response.read.return_value = body
        with pytest.raises(ValueError):
            partner.load(connected, "Field")
        conn.return_value.close.assert_called_once()
