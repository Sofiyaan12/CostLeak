"""Read-only page adapters for SAP OData and Oracle Fusion invoice collections."""

import json, os
from decimal import Decimal
from urllib.parse import urljoin, urlsplit, parse_qsl, urlencode


def origin(url):
    u = urlsplit(url)
    if (
        u.scheme != "https"
        or not u.hostname
        or u.username is not None
        or u.password is not None
        or u.fragment
    ):
        raise ValueError(
            "Configure a trusted HTTPS endpoint without credentials or fragments"
        )
    return u.hostname, u.port or 443


def records(job, client):
    kind = job["kind"]
    base = os.environ["COSTLEAK_" + kind.upper() + "_URL"]
    trusted = origin(base)
    token = os.environ["COSTLEAK_" + kind.upper() + "_TOKEN"]
    if not token.strip():
        raise ValueError("Bearer token required")
    headers = {"Authorization": "Bearer " + token, "Accept": "application/json"}
    url = base
    seen = set()
    offset = 0
    max_pages = job.get("max_pages", 1000)
    if not 1 <= max_pages <= 10000:
        raise ValueError("Invalid page limit")
    for _ in range(max_pages):
        if origin(url) != trusted or url in seen:
            raise ValueError("Refused inconsistent pagination")
        seen.add(url)
        with client.get(
            url, headers=headers, stream=True, allow_redirects=False, timeout=(8, 45)
        ) as response:
            if response.status_code != 200:
                raise ValueError(f"ERP HTTP {response.status_code}")
            body = bytearray()
            for chunk in response.iter_content(65536):
                body.extend(chunk)
                if len(body) > 8 * 1024 * 1024:
                    raise ValueError("Reduce ERP page size")
        page = json.loads(body, parse_float=Decimal)
        if kind == "sap":
            payload = page.get("d", page)
            rows = payload.get("results", payload.get("value"))
            nxt = payload.get("__next") or payload.get("@odata.nextLink")
        else:
            rows = page["items"]
            if (
                type(page["hasMore"]) is not bool
                or page.get("offset", offset) != offset
            ):
                raise ValueError("Invalid Oracle offset")
            nxt = None
            if page["hasMore"]:
                if not rows:
                    raise ValueError("Empty intermediate page")
                offset += len(rows)
                u = urlsplit(base)
                params = [
                    (k, v)
                    for k, v in parse_qsl(u.query, keep_blank_values=True)
                    if k != "offset"
                ]
                nxt = u._replace(
                    query=urlencode(params + [("offset", offset)])
                ).geturl()
        if not isinstance(rows, list):
            raise ValueError("Expected flat ERP records")
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError("Expected an ERP object")
            values = [row[c] for c in job["mapping"].values()]
            if any(isinstance(v, (dict, list, bool)) for v in values):
                raise ValueError("Use scalar fields only")
            yield values
        if not nxt:
            return
        url = urljoin(url, nxt)
    raise ValueError("Page limit exceeded. Incomplete pull discarded.")
