"""Server-configured, per-workspace partner feeds. No user-provided URLs."""

import json
import os
from decimal import Decimal
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlencode, urlsplit

from django.conf import settings

from .adapter import partner_rows
from .models import Program


def sources(program: Program) -> dict:
    configured = getattr(settings, "PROGRAM_FEEDS", {}).get(str(program.organization_id), {})
    return {name: feed for name, feed in configured.items() if program.pk in feed["programs"]}


def fetch(feed: dict, program_id: int) -> dict:
    url = urlsplit(feed["url"])
    token = os.environ.get(feed["token_env"])
    if (
        not token
        or url.scheme != "https"
        or not url.hostname
        or url.username
        or url.query
        or url.fragment
    ):
        raise ValueError("Check API configuration.")
    client = HTTPSConnection(url.hostname, url.port, timeout=8)
    try:
        client.request(
            "GET",
            (url.path or "/") + "?" + urlencode({"program_id": program_id}),
            headers={"Accept": "application/json", "Authorization": "Bearer " + token},
        )
        response = client.getresponse()
        if response.status != 200 or response.headers.get_content_type() != "application/json":
            raise ValueError("Partner unavailable.")
        body = response.read(100001)
        if len(body) > 100000:
            raise ValueError("Response too large.")
        return json.loads(body.decode("utf-8"), parse_float=Decimal)
    finally:
        client.close()


def load(program: Program, key: str) -> list[dict[str, str]]:
    try:
        feed = sources(program)[key]
        rows = partner_rows(lambda pk: fetch(feed, pk), program.pk)
        if len(rows[0]) > 100 or len(json.dumps(rows)) > 200000:
            raise ValueError("Too many columns or cells.")
        return rows
    except (
        OSError,
        HTTPException,
        KeyError,
        TypeError,
        ValueError,
        ArithmeticError,
        RecursionError,
    ) as exc:
        raise ValueError(
            "API data unavailable or invalid for this program. Check the feed and retry."
        ) from exc
