"""Every request to the QuantSet API goes through here.

The helpers resolve symbols, follow cursors, run several symbols at once and turn the API's errors
into messages an OpenBB user can act on.
"""

from __future__ import annotations

import asyncio
import os
import re
from typing import Any
from warnings import warn

from openbb_core.app.model.abstract.error import OpenBBError
from openbb_core.provider.utils.errors import EmptyDataError, UnauthorizedError

SANDBOX_KEY = "mw_demo"
SIGNUP_URL = "https://quantset.dev/signup"
PRICING_URL = "https://quantset.dev/pricing"
USER_AGENT = "openbb-quantset/0.1.0"
PAGE = {"prices": 20000, "intraday": 20000, "default": 1000}


def base_url() -> str:
    """The API address. QUANTSET_BASE_URL overrides it for testing."""
    return os.environ.get("QUANTSET_BASE_URL", "https://api.quantset.dev").rstrip("/")


def api_key(credentials: dict[str, str] | None) -> str:
    """The user's key, or the public sandbox key, which reads the sample listings with no signup."""
    return (credentials or {}).get("quantset_api_key") or os.environ.get("QUANTSET_API_KEY") or SANDBOX_KEY


def symbols(value: str | list[str] | None) -> list[str]:
    """Split "AAPL,MSFT" (or a list) into clean, upper-cased symbols, keeping a namespace prefix lower-cased."""
    items = value.split(",") if isinstance(value, str) else list(value or [])
    out = []
    for item in items:
        item = item.strip()
        if not item:
            continue
        prefix, sep, rest = item.partition(":")
        out.append(f"{prefix.lower()}:{rest.upper()}" if sep else item.upper())
    return out


def in_namespace(symbol: str, namespace: str | None) -> str:
    """Add a namespace to a bare symbol when the command implies one (crypto, index)."""
    return symbol if ":" in symbol or not namespace else f"{namespace}:{symbol}"


def display_symbol(record: dict) -> str | None:
    """The symbol to show a user: the plain ticker for US listings, the full ID elsewhere."""
    ident = record.get("instrument_id") or record.get("fund_instrument_id")
    if not ident:
        return record.get("symbol") or record.get("ticker")
    return ident[3:] if ident.startswith("us:") else ident


def clean(params: dict[str, Any]) -> dict[str, Any]:
    """Drop empty values and write lists, dates and booleans the way the API reads them."""
    out = {}
    for key, value in params.items():
        if value is None or value == "" or value == []:
            continue
        if isinstance(value, bool):
            value = "true" if value else "false"
        elif isinstance(value, (list, tuple)):
            value = ",".join(str(item) for item in value)
        elif hasattr(value, "isoformat"):
            value = value.isoformat()
        out[key] = value
    return out


def _message(status: int, body: Any) -> str:
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, list):
        detail = "; ".join(str(item.get("msg", item)) if isinstance(item, dict) else str(item) for item in detail)
    return str(detail or f"QuantSet returned HTTP {status}.")


def _raise(status: int, body: Any, key: str) -> None:
    text = _message(status, body)
    code = body.get("code") if isinstance(body, dict) else None
    if status == 401:
        raise UnauthorizedError(
            f"QuantSet did not accept the API key. Set credentials.quantset_api_key or QUANTSET_API_KEY. "
            f"Get a free key at {SIGNUP_URL}."
        )
    if status == 403 or code == "insufficient_access":
        hint = (
            f" You are on the public sandbox key, which reads the sample listings only. A free key from {SIGNUP_URL} "
            "opens every listing." if key == SANDBOX_KEY else ""
        )
        raise UnauthorizedError(text + hint)
    if status == 402:
        raise OpenBBError(f"{text} Add credits at {PRICING_URL}.")
    if status == 429:
        raise OpenBBError(f"{text} Wait a moment and retry." + (f" A free key from {SIGNUP_URL} has higher limits."
                                                                if key == SANDBOX_KEY else ""))
    raise OpenBBError(text)


async def request(path: str, params: dict[str, Any] | None, credentials: dict[str, str] | None,
                  *, prefer: tuple[str, ...] = ("us", "global", "index", "crypto")) -> dict:
    """One GET that returns the whole JSON body. A bare ticker that matches several listings is retried
    with the listing the command most likely means."""
    from openbb_core.provider.utils.helpers import amake_request

    key = api_key(credentials)
    query = clean(params or {})
    for _ in range(12):
        captured: dict[str, Any] = {}

        async def read(response, _session, captured=captured):
            captured["status"] = response.status
            try:
                return await response.json(content_type=None)
            except Exception:  # noqa: BLE001 - a non-JSON error page is reported by its status alone
                return {}

        body = await amake_request(
            base_url() + path, params=query, timeout=60, response_callback=read,
            headers={"X-API-Key": key, "User-Agent": USER_AGENT, "Accept": "application/json"},
        )
        status = captured.get("status", 0)
        if status == 200:
            return body if isinstance(body, dict) else {"data": body}
        if isinstance(body, dict) and body.get("code") == "ambiguous_instrument":
            asked = str(body.get("detail", "")).split(" ", 1)[0]
            # With no candidates listed, the listing the command most likely means is tried once.
            candidates = body.get("candidates") or [f"{prefer[0]}:{asked}"]
            chosen = next((item for space in prefer for item in candidates if item.startswith(space + ":")), candidates[0])
            field = next((name for name in (body.get("field"), "tickers", "ticker") if name in query), "ticker")
            current = str(query.get(field, ""))
            swapped = ",".join(chosen if part.upper() == asked.upper() else part for part in current.split(","))
            if swapped != current:
                query[field] = swapped
                continue
        _raise(status, body, key)
    raise OpenBBError("QuantSet could not resolve the symbols in this request.")


async def rows(path: str, params: dict[str, Any] | None, credentials: dict[str, str] | None,
               *, prefer=("us", "global", "index", "crypto")) -> list[dict]:
    """The rows of a dataset that answers in one page and takes no limit."""
    data = (await request(path, params, credentials, prefer=prefer)).get("data")
    return [data] if isinstance(data, dict) else list(data or [])


async def records(path: str, params: dict[str, Any] | None, credentials: dict[str, str] | None,
                  *, limit: int | None = None, page: int = PAGE["default"], prefer=("us", "global", "index", "crypto"),
                  limit_param: bool = True) -> list[dict]:
    """Every row of a dataset, following the cursor until `limit` rows are read or the data ends.
    Pass limit_param=False for a dataset that pages by cursor but takes no limit of its own."""
    query = dict(params or {})
    wanted = limit if limit and limit > 0 else None
    if limit_param and query.get("limit") is None:
        query["limit"] = min(page, wanted) if wanted else page
    rows: list[dict] = []
    for _ in range(50):
        body = await request(path, query, credentials, prefer=prefer)
        data = body.get("data")
        if isinstance(data, dict):
            return [data]
        rows.extend(data or [])
        cursor = body.get("next_cursor")
        if not cursor or not data or (wanted and len(rows) >= wanted):
            break
        query.update(cursor=cursor, snapshot_id=body.get("snapshot_id"))
    return rows[:wanted] if wanted else rows


async def per_symbol(items: list[str], fetch) -> list[dict]:
    """Run one request per symbol at the same time. A symbol that fails is reported and skipped, unless
    all of them fail, in which case the first error is raised."""
    results = await asyncio.gather(*(fetch(item) for item in items), return_exceptions=True)
    rows: list[dict] = []
    errors: list[BaseException] = []
    for item, result in zip(items, results):
        if isinstance(result, BaseException):
            errors.append(result)
            if len(items) > 1:
                warn(f"{item}: {result}")
            continue
        rows.extend(result)
    if not rows and errors:
        raise errors[0]
    return rows


def require(rows: list, what: str = "data") -> list:
    """Raise OpenBB's empty-data error when nothing came back."""
    if not rows:
        raise EmptyDataError(f"QuantSet returned no {what} for this request.")
    return rows


def ratio(value: Any) -> float | None:
    """A percent from the API (8.5 means 8.5%) as the fraction OpenBB's percent fields expect (0.085)."""
    return None if value is None else float(value) / 100


def fiscal(record: dict) -> dict:
    """Fill OpenBB's fiscal_year and fiscal_period from a statement row."""
    period = str(record.get("period") or "")
    end = str(record.get("period_end") or record.get("report_period") or "")
    year = int(end[:4]) if re.match(r"\d{4}", end) else None
    return {"fiscal_year": year, "fiscal_period": "FY" if period.startswith("annual") else ("Q" if period else None)}
