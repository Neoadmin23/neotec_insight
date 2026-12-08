"""v3.9.13 — presentation currency for every report.

One rule for all reports (the one the Trial Balance, Balance Sheet and P&L
already use): every figure converts at one rate, the latest ERPNext Currency
Exchange rate on or before the report's end date, from the company's currency
to the chosen one. The result says which rate was used.

A missing rate is reported, never guessed: the figures then stay in the
company's currency and `rate_missing` is set, so the screen and the exports say
so. A genuine 1.0 rate is a rate, not a gap."""
from __future__ import annotations

import frappe
from frappe.utils import flt


def lookup_rate(from_currency: str, to_currency: str, as_of) -> float | None:
    """`to_currency` units per 1 `from_currency` on `as_of`: the latest rate on
    or before it, else the inverse of the latest opposite rate; None if none."""
    if not from_currency or not to_currency or from_currency == to_currency:
        return 1.0
    for a, b, invert in ((from_currency, to_currency, False), (to_currency, from_currency, True)):
        rows = frappe.get_all("Currency Exchange",
                              filters={"from_currency": a, "to_currency": b, "date": ["<=", str(as_of)]},
                              fields=["exchange_rate"], order_by="date desc", limit_page_length=1)
        r = flt(rows[0].exchange_rate) if rows else 0.0
        if r > 0:
            return 1.0 / r if invert else r
    return None


def presentation(company: str | None, currency: str | None, as_of) -> dict:
    """Which currency the figures are in, and at what rate."""
    company_currency = (frappe.db.get_value("Company", company, "default_currency") if company else None) or ""
    target = (currency or "").strip() or company_currency
    info = {"company_currency": company_currency, "presentation_currency": target,
            "conversion_rate": 1.0, "rate_missing": False, "as_of_date": str(as_of or "")}
    if target and company_currency and target != company_currency:
        rate = lookup_rate(company_currency, target, as_of)
        if rate is None:
            info.update(rate_missing=True, presentation_currency=company_currency, requested_currency=target)
        else:
            info["conversion_rate"] = rate
    return info


def convert(obj, rate: float, keys: frozenset | set):
    """Multiply, in place, every number held under one of `keys` (a number, or a
    list of numbers such as ageing buckets), at any depth. Returns `obj`."""
    if rate == 1.0:
        return obj
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in keys and isinstance(v, (int, float)) and not isinstance(v, bool):
                obj[k] = v * rate
            elif k in keys and isinstance(v, list) and all(
                    (isinstance(x, (int, float)) and not isinstance(x, bool)) or x is None for x in v):
                obj[k] = [None if x is None else x * rate for x in v]
            elif isinstance(v, (dict, list)):
                convert(v, rate, keys)
    elif isinstance(obj, list):
        for x in obj:
            if isinstance(x, (dict, list)):
                convert(x, rate, keys)
    return obj


def apply(result: dict, company: str | None, currency: str | None, as_of, keys) -> dict:
    """Convert a report result's money fields and attach `presentation`."""
    info = presentation(company, currency, as_of)
    if not info["rate_missing"]:
        convert(result, info["conversion_rate"], frozenset(keys))
    if isinstance(result, dict):
        result["presentation"] = info
        if "currency" in result and isinstance(result["currency"], str):
            result["currency"] = info["presentation_currency"] or result["currency"]
    return result


GL_KEYS = frozenset({"debit", "credit", "balance_raw", "opening_raw", "closing_raw"})
AGEING_KEYS = frozenset({"invoiced", "paid", "outstanding", "not_due", "buckets"})
BILLWISE_KEYS = frozenset({"amount", "allocated", "bill_balance", "cumulative", "balance", "remaining",
                           "unallocated_total", "buckets"})
