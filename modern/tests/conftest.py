from datetime import date

import pytest

from grants.models import Donor, Grant, Membership, Organization


@pytest.fixture
def workspace(db, django_user_model):
    user = django_user_model.objects.create_user(username="owner", password="example-password-27")
    org = Organization.objects.create(name="River Foundation")
    Membership.objects.create(user=user, organization=org, role="owner")
    donor = Donor.objects.create(organization=org, name="Donor One")
    grant = Grant.objects.create(
        organization=org,
        donor=donor,
        reference="GR-1",
        title="Community health",
        amount="10000.50",
        currency="USD",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
        status="active",
    )
    return user, org, donor, grant


@pytest.fixture
def signed_in(client, workspace):
    client.force_login(workspace[0])
    return client
