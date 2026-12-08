from __future__ import annotations

import base64
import calendar
from datetime import date
import hashlib
import json
import re
import time
from typing import Any

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate
from neotec_insight.neotec_insight.utils.access import insight_api

from neotec_insight.neotec_insight.utils.execution import (
    execute_report,
    load_flag_to_accounts,
    flag_binding_meta,
)
from neotec_insight.neotec_insight.utils.mapping_rules import (
    autosuggest_unmapped_for_report,
    suggest_flag_for_code,
)
from neotec_insight.neotec_insight.utils.map_importer import (
    apply_map_to_report,
    read_map_sheet,
)
from neotec_insight.neotec_insight.utils.report_structure_importer import (
    import_report_structure,
)
# v2.92.0 — shared helpers live in report_shared; imported here so every use
# in this module, and every `api.report.<helper>` reference elsewhere, works.
from neotec_insight.neotec_insight.api.report_shared import (  # noqa: F401
    _GROUP_VIEW_ROLES,
    _INSIGHT_EDIT_ROLES,
    _NATIVE_DIMENSION_DOCTYPES,
    _NATIVE_DIMENSION_FIELDS,
    _accounting_dimension_fieldnames,
    _all_valid_dimension_fieldnames,
    _can_edit_insight,
    _check_edit_permission,
    _check_group_view_access,
    _discover_accounting_dimensions_raw,
    _require_read,
    _require_write,
    _resolve_report_doc,
    _sanitise_dimension_filters,
    _user_roles,
)

EXECUTION_CACHE_TTL_SECONDS = 300








@insight_api()
def list_quick_links() -> list[dict]:
    """Return the enabled Insight Quick Links for the header menu.

    Ordered by sort_order then label. Used by the 'Back to ERP' dropdown in
    the Insight header — these are the user-configurable links (the fixed
    'Back to ERP Desk' item is hardcoded in the frontend).
    """
    rows = frappe.get_all(
        "Insight Quick Link",
        filters={"enabled": 1},
        fields=["label", "url", "icon", "open_in_new_tab", "sort_order"],
        order_by="sort_order asc, label asc",
    )
    # v2.93.0 — links stored as /app/... (v15) work on v16's /desk and back.
    from neotec_insight.neotec_insight.utils.compat import to_desk_path
    for r in rows:
        r["url"] = to_desk_path(r.get("url"))
    return rows


@insight_api()
def get_csrf():
    """Return a freshly-generated CSRF token for SPA clients.

    Whitelisted so GET works without a token, but auth still required —
    Guests get rejected upstream. The frontend retries failed POSTs after
    fetching here. Follows the documented frappe-react-sdk pattern: generate,
    commit, stamp into boot, return.
    """
    import frappe.sessions

    token = frappe.sessions.get_csrf_token() or ""
    try:
        frappe.db.commit()  # nosemgrep — required so the new token sticks
    except Exception:
        pass

    try:
        boot = frappe.sessions.get()
        if isinstance(boot, dict):
            sess = boot.get("session")
            if not isinstance(sess, dict):
                sess = {}
                boot["session"] = sess
            sess["csrf_token"] = token
            boot["csrf_token"] = token
    except Exception:
        pass

    return {"csrf_token": token, "user": frappe.session.user}


# ─── ERPNext master lookups ──────────────────────────────────────────────
#
# These endpoints power the filter dropdowns on the Run tab. They return the
# real masters (Company, Cost Center, Project, Department) from the user's
# ERPNext database, not hardcoded values. All return tuple-friendly shapes
# {name, label} so the frontend can render labels independently of IDs.


def _safe_columns(table: str) -> set[str]:
    """Return the set of column names on a table.

    Defensive helper: some Frappe versions don't have `frappe.db.has_column`,
    some return wrong values for child tables, and on a fresh install certain
    tables don't exist yet. This wraps the SQL DESCRIBE in a try/except and
    returns an empty set on any failure — callers can then treat "column
    absent" as the safe default.
    """
    try:
        cols = frappe.db.sql(f"SHOW COLUMNS FROM `{table}`", as_dict=True)
        return {c["Field"] for c in cols}
    except Exception:
        return set()


@insight_api()
def list_companies() -> list[dict]:
    """Return all companies the user can see. Used by the Company dropdown."""
    _require_read()
    try:
        if not frappe.db.exists("DocType", "Company"):
            return []
        # v2.90.0 — get_list, so User Permissions on Company apply. get_all
        # ignores permissions and listed every company to everyone.
        lister = frappe.get_all if frappe.session.user == "Administrator" else frappe.get_list
        rows = lister(
            "Company",
            fields=["name", "company_name", "abbr", "default_currency", "country"],
            order_by="company_name asc",
            limit_page_length=0,
        )
        return [
            {
                "name": r["name"],
                "label": r.get("company_name") or r["name"],
                "abbr": r.get("abbr") or "",
                "currency": r.get("default_currency") or "",
                "country": r.get("country") or "",
            }
            for r in rows
        ]
    except Exception as e:
        frappe.log_error(f"list_companies failed: {e}", "Neotec Insight: masters")
        return []


@insight_api()
def list_cost_centers(company: str | None = None, search: str = "", limit: int = 100) -> list[dict]:
    """Return Cost Centers, filtered by company and optional search term.

    Only returns non-group (leaf) cost centers. Returns [] on any error so
    the frontend dropdown never gets a 500.
    """
    _require_read()
    try:
        if not frappe.db.exists("DocType", "Cost Center"):
            return []
        cols = _safe_columns("tabCost Center")
        filters: dict = {}
        if "is_group" in cols:
            filters["is_group"] = 0
        if company and "company" in cols:
            filters["company"] = company

        or_filters: list = []
        if search and search.strip():
            s = search.strip()
            if "cost_center_name" in cols:
                or_filters.append(["cost_center_name", "like", f"%{s}%"])
            or_filters.append(["name", "like", f"%{s}%"])

        # Build the field list dynamically — never select a column that doesn't exist.
        fields = ["name"]
        for f in ("cost_center_name", "parent_cost_center", "company", "is_group"):
            if f in cols:
                fields.append(f)

        rows = frappe.get_all(
            "Cost Center",
            filters=filters,
            or_filters=or_filters,
            fields=fields,
            order_by=("cost_center_name asc" if "cost_center_name" in cols else "name asc"),
            limit_page_length=cint(limit) or 100,
        )
        return [
            {
                "name": r["name"],
                "label": r.get("cost_center_name") or r["name"],
                "parent": r.get("parent_cost_center") or "",
                "company": r.get("company") or "",
            }
            for r in rows
        ]
    except Exception as e:
        frappe.log_error(f"list_cost_centers failed: {e}", "Neotec Insight: masters")
        return []


@insight_api()
def list_projects(company: str | None = None, search: str = "", limit: int = 100, status: str | None = None) -> list[dict]:
    """Return Projects, filtered by company, search term, and status."""
    _require_read()
    try:
        if not frappe.db.exists("DocType", "Project"):
            return []
        cols = _safe_columns("tabProject")
        filters: dict = {}
        if company and "company" in cols:
            filters["company"] = company
        if "status" in cols:
            if status is None:
                filters["status"] = "Open"
            elif status:
                filters["status"] = status

        or_filters: list = []
        if search and search.strip():
            s = search.strip()
            if "project_name" in cols:
                or_filters.append(["project_name", "like", f"%{s}%"])
            or_filters.append(["name", "like", f"%{s}%"])

        fields = ["name"]
        for f in ("project_name", "status", "company"):
            if f in cols:
                fields.append(f)

        rows = frappe.get_all(
            "Project",
            filters=filters,
            or_filters=or_filters,
            fields=fields,
            order_by=("project_name asc" if "project_name" in cols else "name asc"),
            limit_page_length=cint(limit) or 100,
        )
        return [
            {
                "name": r["name"],
                "label": r.get("project_name") or r["name"],
                "status": r.get("status") or "",
                "company": r.get("company") or "",
            }
            for r in rows
        ]
    except Exception as e:
        frappe.log_error(f"list_projects failed: {e}", "Neotec Insight: masters")
        return []


@insight_api()
def list_departments(company: str | None = None, search: str = "", limit: int = 100) -> list[dict]:
    """Return Departments.

    Department doctype varies between Frappe HR (`is_group`, `company` present)
    and Frappe core (sometimes neither column exists). We probe columns first
    and only filter by what actually exists. Everything wraps in a top-level
    try/except so a missing column or table never 500s the endpoint.
    """
    _require_read()
    try:
        if not frappe.db.exists("DocType", "Department"):
            return []
        cols = _safe_columns("tabDepartment")
        if not cols:
            # Table doesn't physically exist yet — DocType registered but never migrated.
            return []

        filters: dict = {}
        if "is_group" in cols:
            filters["is_group"] = 0
        if "disabled" in cols:
            filters["disabled"] = 0
        if company and "company" in cols:
            filters["company"] = company

        or_filters: list = []
        if search and search.strip():
            s = search.strip()
            if "department_name" in cols:
                or_filters.append(["department_name", "like", f"%{s}%"])
            or_filters.append(["name", "like", f"%{s}%"])

        fields = ["name"]
        for f in ("department_name", "parent_department", "company"):
            if f in cols:
                fields.append(f)

        rows = frappe.get_all(
            "Department",
            filters=filters,
            or_filters=or_filters,
            fields=fields,
            order_by=("department_name asc" if "department_name" in cols else "name asc"),
            limit_page_length=cint(limit) or 100,
        )
        return [
            {
                "name": r["name"],
                "label": r.get("department_name") or r["name"],
                "parent": r.get("parent_department") or "",
                "company": r.get("company") or "",
            }
            for r in rows
        ]
    except Exception as e:
        frappe.log_error(f"list_departments failed: {e}", "Neotec Insight: masters")
        return []


@insight_api()
def list_branches(search: str = "", limit: int = 100) -> list[dict]:
    """Return Branches.

    Branch is an ERPNext doctype used as an accounting dimension. Like
    Department, it varies by ERPNext version — the table may not exist on
    older benches. We probe columns and fall back gracefully.
    """
    _require_read()
    try:
        if not frappe.db.exists("DocType", "Branch"):
            return []
        cols = _safe_columns("tabBranch")
        if not cols:
            return []

        or_filters: list = []
        if search and search.strip():
            s = search.strip()
            if "branch" in cols:
                or_filters.append(["branch", "like", f"%{s}%"])
            or_filters.append(["name", "like", f"%{s}%"])

        fields = ["name"]
        if "branch" in cols:
            fields.append("branch")

        rows = frappe.get_all(
            "Branch",
            or_filters=or_filters,
            fields=fields,
            order_by=("branch asc" if "branch" in cols else "name asc"),
            limit_page_length=cint(limit) or 100,
        )
        return [
            {
                "name": r["name"],
                "label": r.get("branch") or r["name"],
            }
            for r in rows
        ]
    except Exception as e:
        frappe.log_error(f"list_branches failed: {e}", "Neotec Insight: masters")
        return []


@insight_api()
def list_fiscal_years(limit: int = 12) -> list[dict]:
    """Return Fiscal Years from ERPNext, most-recent first."""
    _require_read()
    try:
        if not frappe.db.exists("DocType", "Fiscal Year"):
            return []
        rows = frappe.get_all(
            "Fiscal Year",
            fields=["name", "year_start_date", "year_end_date", "disabled"],
            filters={"disabled": 0},
            order_by="year_start_date desc",
            limit_page_length=cint(limit) or 12,
        )
        out = []
        for r in rows:
            year_int = None
            if r.get("year_end_date"):
                try:
                    year_int = int(str(r["year_end_date"])[:4])
                except Exception:
                    pass
            if year_int is None and r.get("year_start_date"):
                try:
                    year_int = int(str(r["year_start_date"])[:4])
                except Exception:
                    pass
            out.append({
                "name": r["name"],
                "year_int": year_int,
                "year_start_date": str(r.get("year_start_date") or ""),
                "year_end_date": str(r.get("year_end_date") or ""),
            })
        return out
    except Exception as e:
        frappe.log_error(f"list_fiscal_years failed: {e}", "Neotec Insight: masters")
        return []


@insight_api()
def list_reports(include_disabled: int = 0) -> list[dict]:
    """List all visible reports for the user's picker.

    By default, only `is_active = 1` reports are returned. Admins can pass
    `include_disabled=1` to see the full list (used by the Insight Report
    Definition desk view, not the chat UI).

    Sort order: default report first (so the frontend can use the first item
    as its default selection), then most recently modified.
    """
    _require_read()
    filters = {}
    # v2.90.0 — disabled reports only for those who manage reports, as the
    # docstring always said; and get_list, so the report's own permission
    # rules (and company User Permissions) apply.
    from neotec_insight.neotec_insight.doctype.insight_report_definition.insight_report_definition import can_manage
    if not cint(include_disabled) or not can_manage():
        filters["is_active"] = 1
    lister = frappe.get_all if frappe.session.user == "Administrator" else frappe.get_list
    rows = lister(
        "Insight Report Definition",
        filters=filters,
        fields=[
            "name",
            "report_name",
            "slug",
            "description",
            "is_active",
            "is_default",
            "presentation_format",
            "version",
            "company",
            "report_type",
            "comparison_mode",
            "prior_years",
            "default_expand",
            "hide_zero_accounts",
            "hide_group_accounts",
            "modified",
        ],
        order_by="is_default desc, modified desc",
    )
    return rows


@insight_api()
def get_report(report: str) -> dict:
    _require_read()
    doc = _resolve_report_doc(report)
    return _serialize_report(doc)


@insight_api(methods=["POST"])
def save_report(payload: str | dict) -> dict:
    _check_edit_permission()
    data = frappe.parse_json(payload)
    if not isinstance(data, dict):
        frappe.throw("Payload must be an object.")
    name = data.get("name")
    if name:
        doc = frappe.get_doc("Insight Report Definition", name)
    else:
        doc = frappe.new_doc("Insight Report Definition")
        doc.slug = data.get("slug") or frappe.scrub(data.get("report_name") or "")
    doc.report_name = data.get("report_name") or doc.report_name
    doc.description = data.get("description") or doc.description
    doc.is_active = cint(data.get("is_active", 1))
    doc.is_default = cint(data.get("is_default", 0))
    # v1.9.48 — presentation format (vertical | t_account). Defaults to
    # vertical to preserve existing behaviour. Constrained to known values.
    pf = (data.get("presentation_format") or "vertical").strip().lower()
    if pf not in ("vertical", "t_account"):
        pf = "vertical"
    doc.presentation_format = pf
    # v1.9.53 — optional default Letter Head for print/export.
    plh = (data.get("print_letter_head") or "").strip()
    if plh and frappe.db.exists("Letter Head", plh):
        doc.print_letter_head = plh
    elif not plh:
        doc.print_letter_head = ""
    # If a stale value comes through (Letter Head deleted), drop it silently
    # rather than throwing — the next save fixes it.
    doc.company = data.get("company") or doc.company
    doc.comparison_mode = data.get("comparison_mode") or "vs_budget"
    doc.prior_years = cint(data.get("prior_years", 1))
    doc.definition_json = json.dumps(data.get("definition") or {})
    doc.column_schema_json = json.dumps(data.get("columns") or [])
    doc.filter_schema_json = json.dumps(data.get("filters") or [])
    doc.version = cint(doc.version or 0) + 1
    if doc.is_new():
        doc.insert()
    else:
        doc.save()
    _bump_cache_gen(doc.name)
    return _serialize_report(doc)


@insight_api()
def run_report_dimension_pivot(
    report: str,
    fiscal_year: int,
    month_from: int = 0,
    month_to: int = 11,
    pivot_by: str = "cost_center",
    company: str | None = None,
    include_unassigned: int = 1,
    use_cache: int = 1,
) -> dict:
    """Run a P&L pivoted by dimension instead of by period.

    Reuses the existing execution engine — for each dimension value, runs
    `execute_report` with that value as the filter, then sums months into a
    single number per (row × dimension_value). Same flags, same formulas,
    same row definitions as the period view.

    `pivot_by` is one of: cost_center, department, project — OR any custom
    Accounting Dimension fieldname configured in this bench (validated
    server-side against the discovered dimension set).
    `company` filters which dimension values to include (and which GL entries
    each value pulls from).

    Returns:
        {
            "report": {name, report_name, slug},
            "filters": {fiscal_year, month_from, month_to, pivot_by, company},
            "dimensions": [{name, label, total}, ...]   # the column headers
            "rows": [
                {key, kind, label, formula?, by_dim: {dim_name: amount}, total: amount}
            ],
            "performance": {execution_ms, cache_hit},
        }

    The Total column is computed as the sum across all visible dimension
    values (not a separate query). When include_unassigned=1, GL entries
    with NO value for the chosen dimension get bucketed as "(Unassigned)".
    """
    _require_read()
    doc = _resolve_report_doc(report)
    fy = cint(fiscal_year)
    mf = max(0, min(cint(month_from), 11))
    mt = max(mf, min(cint(month_to), 11))
    pivot_by = (pivot_by or "cost_center").strip()
    # v1.9.52 — accept any fieldname in the valid dimension set (natives +
    # configured custom Accounting Dimensions).
    valid_pivots = _all_valid_dimension_fieldnames()
    if pivot_by not in valid_pivots:
        frappe.throw(
            f"Invalid pivot_by '{pivot_by}'. Use one of the native dimensions "
            "(cost_center, department, project, branch) or a configured "
            "Accounting Dimension fieldname."
        )

    cache_key = _execution_cache_key(
        report_name=doc.name,
        user=frappe.session.user,
        fiscal_year=fy,
        month_from=mf,
        month_to=mt,
        pivot_by=pivot_by,
        company=company,
        kind="dim_pivot",
    )
    if cint(use_cache):
        cached = frappe.cache().get_value(cache_key)
        if isinstance(cached, dict):
            cached["performance"] = {**cached.get("performance", {}), "cache_hit": True}
            return cached

    started = time.perf_counter()
    flag_to_accounts = load_flag_to_accounts(doc.name)
    definition = json.loads(doc.definition_json or "{}")

    # Resolve which dimension values to include. Fetch from the same masters
    # endpoints the frontend uses so the list matches.
    dim_values = _list_dimension_values(pivot_by, company)

    # Run the report once per dimension value. Each call is one round-trip but
    # the queries are narrow (small GL slice for that one cost center / project).
    # For very large dimension lists this could be slow; we cap at 100 to be safe.
    if len(dim_values) > 100:
        dim_values = dim_values[:100]

    months = list(range(mf, mt + 1))

    def _run_one(dim_filter: dict) -> dict:
        # Split native vs custom dimension filter routing. Natives go to the
        # engine's named params; customs go through dimension_filters dict.
        native = {k: v for k, v in dim_filter.items() if k in ("cost_center", "project", "department", "branch")}
        custom = {k: v for k, v in dim_filter.items() if k not in native}
        return execute_report(
            report_def=definition,
            fiscal_year=fy,
            month_from=mf,
            month_to=mt,
            segment="total",
            cost_center=native.get("cost_center"),
            project=native.get("project"),
            department=native.get("department"),
            branch=native.get("branch"),
            company=company,
            flag_to_accounts=flag_to_accounts,
            dimension_filters=custom or None,
        )

    # Per-dimension execution. Result shape: {dim_name: {row_key: total_amount}}
    by_dim: dict[str, dict[str, float]] = {}
    for dv in dim_values:
        result = _run_one({pivot_by: dv["name"]})
        per_row: dict[str, float] = {}
        for r in result.get("rows", []):
            mvals = r.get("monthly") or {}
            total = sum(float(mvals.get(m, 0.0) or 0.0) for m in months)
            per_row[r["key"]] = round(total, 2)
        by_dim[dv["name"]] = per_row

    # The "Total" column. Run once with NO dimension filter — that's the true
    # company-wide number, not the sum of visible dim values (which would
    # exclude GL entries that have no dimension set at all).
    total_result = _run_one({})
    total_per_row: dict[str, float] = {}
    for r in total_result.get("rows", []):
        mvals = r.get("monthly") or {}
        total_per_row[r["key"]] = round(sum(float(mvals.get(m, 0.0) or 0.0) for m in months), 2)

    # Build the output rows in the same order as the report definition.
    out_rows: list[dict] = []
    for row in definition.get("rows", []):
        out_rows.append({
            "key": row.get("key"),
            "kind": row.get("kind"),
            "label": row.get("label"),
            "formula": row.get("formula"),
            "flag": row.get("flag"),
            "by_dim": {dv["name"]: by_dim.get(dv["name"], {}).get(row["key"], 0.0) for dv in dim_values},
            "total": total_per_row.get(row.get("key"), 0.0),
        })

    # Column metadata — labels + per-column total (sum of all data rows under that column).
    # Helps the frontend show a "column total" without re-summing.
    dim_meta = []
    for dv in dim_values:
        # Use the first source row's "Revenue"-equivalent if it exists, else 0
        col_total = 0.0
        for r in out_rows:
            if r.get("key") in {"total_revenue", "revenue"}:
                col_total = r["by_dim"].get(dv["name"], 0.0)
                break
        dim_meta.append({
            "name": dv["name"],
            "label": dv.get("label") or dv["name"],
            "company": dv.get("company") or "",
            "revenue": col_total,
        })

    payload = {
        "report": {"name": doc.name, "report_name": doc.report_name, "slug": doc.slug},
        "filters": {
            "fiscal_year": fy,
            "month_from": mf,
            "month_to": mt,
            "pivot_by": pivot_by,
            "company": company,
        },
        "dimensions": dim_meta,
        "rows": out_rows,
        "binding_meta": flag_binding_meta(doc.name, flag_to_accounts, definition.get("rows", [])),
        "performance": {"execution_ms": int((time.perf_counter() - started) * 1000), "cache_hit": False},
    }
    frappe.cache().set_value(cache_key, payload, expires_in_sec=EXECUTION_CACHE_TTL_SECONDS)
    return payload


def _list_dimension_values(pivot_by: str, company: str | None) -> list[dict]:
    """Return the list of dimension values for the pivot, mirroring the
    masters endpoints used by the Run tab filters. Pass an empty list when
    the underlying DocType is missing on this bench (e.g. no Frappe HR).

    v1.9.52 — supports custom Accounting Dimensions: pivot_by may be any
    discovered fieldname; we look up the dimension's DocType and read values
    via list_dimension_values (defensive on label column).
    """
    if pivot_by == "cost_center":
        return list_cost_centers(company=company, limit=200)
    if pivot_by == "project":
        return list_projects(company=company, limit=200, status="")
    if pivot_by == "department":
        return list_departments(company=company, limit=200)
    if pivot_by == "branch":
        return list_branches(limit=200)
    # Custom Accounting Dimension — look up by fieldname and pull values.
    try:
        return list_dimension_values(fieldname=pivot_by, limit=200)
    except Exception:
        return []


@insight_api()
def run_trial_balance(
    report: str,
    company: str,
    fiscal_year: str | int,
    as_of_date: str,
    from_date: str | None = None,
    cost_center: str | list | None = None,
    project: str | list | None = None,
    department: str | list | None = None,
    branch: str | list | None = None,
    root_types: str | list[str] | None = None,
    finance_book: str | None = None,
    dimension_filters: str | dict | None = None,
    show_group_accounts: int = 1,
    show_zero_values: int = 0,
    presentation_currency: str | None = None,
    use_cache: int = 1,
    # v3.8.5 — ERPNext's Trial Balance options
    with_period_closing_entry_for_opening: int = 1,
    period_closing_entry_for_current_period: int = 1,
    show_unclosed_fy_pl_balances: int = 0,
    include_default_book_entries: int = 1,
    engine: str = "insight",   # v3.9.5 — Insight by default; "erpnext" runs the ERP's own report
) -> dict:
    """Run a trial balance.

    Args:
        report: slug or name of an Insight Report Definition.
        company: ERPNext Company.
        fiscal_year: Fiscal Year doctype name or year as int.
        as_of_date: end of the period.
        cost_center / project / department: built-in dimension filters.
        root_types: optional list of root types to include.
        finance_book: optional Finance Book filter.
        dimension_filters: JSON object {gl_column: value} for custom
            Accounting Dimensions discovered at runtime.
        show_group_accounts: 1 to include group rollup rows.
        show_zero_values: 1 to keep all-zero rows.
        presentation_currency: convert all figures to this currency at the
            as-of-date single rate. Empty = company currency, no conversion.
        use_cache: 1 to use the 5-minute execution cache.
    """
    _require_read()
    from neotec_insight.neotec_insight.utils.balance_execution import run_trial_balance_engine

    doc = _resolve_report_doc(report)
    if not company:
        frappe.throw("company is required.")
    if not as_of_date:
        frappe.throw("as_of_date is required (YYYY-MM-DD).")

    fy_start = _resolve_fiscal_year_start(fiscal_year, company)
    rt_list = _parse_root_types(root_types)
    dim_filters = _parse_dimension_filters(dimension_filters)
    # v1.9.58 — normalise native dim params (multi-select).
    cost_center = _normalise_dim_param(cost_center)
    project = _normalise_dim_param(project)
    department = _normalise_dim_param(department)
    branch = _normalise_dim_param(branch)
    # `department` is itself a custom dimension on most ERPNext setups, but it
    # also frequently exists as a built-in GL column — fold it into the
    # dimension filter dict so the engine handles it uniformly.
    if department:
        dim_filters = {**dim_filters, "department": department}
    if branch:
        dim_filters = {**dim_filters, "branch": branch}

    cache_key = _execution_cache_key(
        report_name=doc.name, user=frappe.session.user,
        company=company, fy_start=fy_start, as_of_date=as_of_date,
        from_date=from_date or "",
        cost_center=sorted(cost_center) if cost_center else cost_center,
        project=sorted(project) if project else project,
        root_types=",".join(rt_list) if rt_list else "",
        finance_book=finance_book or "",
        dims=json.dumps(dim_filters, sort_keys=True, default=str),
        sga=cint(show_group_accounts), szv=cint(show_zero_values),
        pc=presentation_currency or "",
        erp=f"{cint(with_period_closing_entry_for_opening)}{cint(period_closing_entry_for_current_period)}"
            f"{cint(show_unclosed_fy_pl_balances)}{cint(include_default_book_entries)}",
        engine=engine or "insight",
        kind="trial_balance",
    )
    if cint(use_cache):
        cached = frappe.cache().get_value(cache_key)
        if isinstance(cached, dict):
            cached["performance"] = {**cached.get("performance", {}), "cache_hit": True}
            return cached

    started = time.perf_counter()
    try:
        # v3.9.1 — ERPNext's own Trial Balance (exact figures) when the selection fits;
        # Insight's engine (ERPNext rules since v3.8.6) for what ERPNext's report cannot do.
        from neotec_insight.neotec_insight.utils import erpnext_engine as _erp
        ok, why = _erp.fits(cost_center, project, rt_list) if (engine or "insight") == "erpnext" else (False, "")
        result = None
        if ok:
            try:
                result = _erp.trial_balance(
                    company=company, fiscal_year_start=fy_start, as_of_date=as_of_date, from_date=from_date or None,
                    cost_center=cost_center, project=project, finance_book=finance_book,
                    dimension_filters=dim_filters, show_group_accounts=bool(cint(show_group_accounts)),
                    show_zero_values=bool(cint(show_zero_values)), presentation_currency=presentation_currency or None,
                    with_pcv_opening=bool(cint(with_period_closing_entry_for_opening)),
                    pcv_current=bool(cint(period_closing_entry_for_current_period)),
                    show_unclosed_pl=bool(cint(show_unclosed_fy_pl_balances)),
                    include_default_fb=bool(cint(include_default_book_entries)))
            except Exception:
                frappe.log_error(frappe.get_traceback(), "Trial balance: ERPNext engine failed; Insight engine used")
                why, result = "ERPNext's report failed (see Error Log)", None
        if result is None:
            result = run_trial_balance_engine(
                company=company, fiscal_year_start=fy_start,
                as_of_date=as_of_date, from_date=from_date or None,
                cost_center=cost_center,
                project=project, root_types=rt_list,
                finance_book=finance_book, dimension_filters=dim_filters,
                show_group_accounts=bool(cint(show_group_accounts)),
                show_zero_values=bool(cint(show_zero_values)),
                presentation_currency=presentation_currency or None,
                with_pcv_opening=bool(cint(with_period_closing_entry_for_opening)),
                pcv_current=bool(cint(period_closing_entry_for_current_period)),
                show_unclosed_pl=bool(cint(show_unclosed_fy_pl_balances)),
                include_default_fb=bool(cint(include_default_book_entries)),
            )
            result["engine"] = "insight"
            if why:
                result["engine_note"] = f"Calculated by Insight's engine: {why}."
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Trial balance failed")
        frappe.throw(f"Trial balance failed: {e}")

    payload = {
        "report": {
            "name": doc.name, "report_name": doc.report_name,
            "slug": doc.slug, "report_type": getattr(doc, "report_type", "trial_balance"),
        },
        "filters": {
            "company": company, "fiscal_year": fiscal_year,
            "fiscal_year_start": fy_start, "as_of_date": as_of_date,
            "from_date": from_date,
            "cost_center": cost_center, "project": project, "department": department,
            "root_types": rt_list, "finance_book": finance_book,
            "dimension_filters": dim_filters,
            "show_group_accounts": cint(show_group_accounts),
            "show_zero_values": cint(show_zero_values),
            "presentation_currency": presentation_currency or None,
        },
        "result": result,
        "performance": {"execution_ms": int((time.perf_counter() - started) * 1000), "cache_hit": False},
    }
    frappe.cache().set_value(cache_key, payload, expires_in_sec=EXECUTION_CACHE_TTL_SECONDS)
    return payload


def _parse_dimension_filters(raw: str | dict | None) -> dict:
    """Parse the dimension_filters argument into a clean {column: value} dict."""
    if not raw:
        return {}
    if isinstance(raw, str):
        try:
            parsed = frappe.parse_json(raw)
        except Exception:
            return {}
    else:
        parsed = raw
    if not isinstance(parsed, dict):
        return {}
    return {str(k): v for k, v in parsed.items() if v}


@insight_api()
def list_report_filter_options(company: str | None = None) -> dict:
    """One call that returns everything the TB/BS filter strip needs:
    custom accounting dimensions, finance books, and currencies.

    Bundled into a single endpoint so the frontend filter strip can populate
    in one round-trip rather than three.
    """
    _require_read()
    from neotec_insight.neotec_insight.utils.balance_execution import (
        list_accounting_dimensions, get_company_currency,
    )

    # Custom accounting dimensions (Business Division, etc.) discovered live.
    dimensions = list_accounting_dimensions()
    # For each dimension, fetch its selectable values so the UI can show a
    # dropdown. The dimension's document_type is the source doctype.
    for d in dimensions:
        try:
            vals = frappe.get_all(
                d["document_type"],
                fields=["name"],
                limit_page_length=200,
                order_by="name asc",
            )
            d["options"] = [v["name"] for v in vals]
        except Exception:
            d["options"] = []

    # Finance Books.
    try:
        finance_books = frappe.get_all(
            "Finance Book", fields=["name"], limit_page_length=0, order_by="name asc",
        )
        finance_books = [fb["name"] for fb in finance_books]
    except Exception:
        finance_books = []

    # Currencies — enabled ones only.
    try:
        currencies = frappe.get_all(
            "Currency",
            filters={"enabled": 1},
            fields=["name", "currency_name", "symbol"],
            limit_page_length=0,
            order_by="name asc",
        )
    except Exception:
        currencies = []

    company_currency = get_company_currency(company) if company else ""

    # Default decimal precision — read from System Settings' float_precision.
    # The report header lets the user override per view; this is just the
    # starting value. Falls back to 2 if unset.
    try:
        float_precision = cint(frappe.db.get_single_value("System Settings", "float_precision")) or 2
    except Exception:
        float_precision = 2

    # v1.9.59 — surface the company's FY start month so the From/To month
    # dropdowns in the filter strip can label themselves in fiscal-year
    # order (Apr-Mar for India, Jan-Dec for KSA, etc.) before any report
    # has been run.
    from neotec_insight.neotec_insight.utils.fiscal_year import get_company_fy_start_month
    fy_start_month = get_company_fy_start_month(company) if company else 1

    # v1.9.60 — reporting calendar catalogue for the group-reporting toggle.
    # "local" reflects the company's configured FY; "group" lets a Saudi
    # subsidiary render its books as Apr-Mar for parent-company reporting
    # without changing Company.year_start_date. Hardcoded two-option list
    # for now; later releases may expose this as a configurable DocType
    # for clients with more complex group structures.
    reporting_calendars = [
        {
            "key": "local",
            "label": "Local",
            "start_month": fy_start_month,
            "override": None,  # null = use company's configured calendar
        },
    ]
    # Only add the alternate option when it differs from local — no point
    # offering "Group: Apr-Mar" when local IS Apr-Mar.
    if fy_start_month != 4:
        reporting_calendars.append({
            "key": "group_apr_mar",
            "label": "Group (Apr–Mar)",
            "start_month": 4,
            "override": 4,
        })
    if fy_start_month != 1:
        reporting_calendars.append({
            "key": "local_jan_dec",
            "label": "Calendar (Jan–Dec)",
            "start_month": 1,
            "override": 1,
        })

    return {
        "dimensions": dimensions,
        "finance_books": finance_books,
        "currencies": currencies,
        "company_currency": company_currency,
        "float_precision": float_precision,
        "fy_start_month": fy_start_month,
        "reporting_calendars": reporting_calendars,
    }


@insight_api()
def run_trial_balance_parties(
    report: str,
    account: str,
    company: str,
    fiscal_year: str | int,
    as_of_date: str,
    cost_center: str | None = None,
    project: str | None = None,
    presentation_currency: str | None = None,
    use_cache: int = 1,
    # v3.8.6 — the same period and options as the Trial Balance row being expanded
    from_date: str | None = None,
    finance_book: str | None = None,
    include_default_book_entries: int = 1,
    period_closing_entry_for_current_period: int = 1,
) -> dict:
    """Per-party breakdown for one Receivable/Payable account in a trial balance.

    Lazy-loaded: the frontend only calls this when the user clicks the +
    on a specific control account row.
    """
    _require_read()
    from neotec_insight.neotec_insight.utils.balance_execution import run_trial_balance_parties_engine

    doc = _resolve_report_doc(report)
    if not company or not account:
        frappe.throw("company and account are required.")

    fy_start = _resolve_fiscal_year_start(fiscal_year, company)
    cache_key = _execution_cache_key(
        report_name=doc.name, user=frappe.session.user,
        company=company, fy_start=fy_start, as_of_date=as_of_date,
        cost_center=cost_center, project=project, account=account,
        pc=presentation_currency or "",
        from_date=from_date or "", finance_book=finance_book or "",
        erp=f"{cint(include_default_book_entries)}{cint(period_closing_entry_for_current_period)}",
        kind="trial_balance_parties",
    )
    if cint(use_cache):
        cached = frappe.cache().get_value(cache_key)
        if isinstance(cached, dict):
            cached["performance"] = {**cached.get("performance", {}), "cache_hit": True}
            return cached

    started = time.perf_counter()
    try:
        parties = run_trial_balance_parties_engine(
            company=company, account=account,
            fiscal_year_start=fy_start, as_of_date=as_of_date,
            cost_center=_normalise_dim_param(cost_center), project=_normalise_dim_param(project),
            presentation_currency=presentation_currency or None,
            from_date=from_date or None, finance_book=finance_book or None,
            include_default_fb=bool(cint(include_default_book_entries)),
            pcv_current=bool(cint(period_closing_entry_for_current_period)),
        )
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Trial balance parties failed")
        frappe.throw(f"Per-party breakdown failed: {e}")

    payload = {
        "report": {
            "name": doc.name, "report_name": doc.report_name,
            "slug": doc.slug, "report_type": getattr(doc, "report_type", "trial_balance"),
        },
        "filters": {
            "company": company, "account": account,
            "fiscal_year": fiscal_year, "fiscal_year_start": fy_start,
            "as_of_date": as_of_date,
            "cost_center": cost_center, "project": project,
            "presentation_currency": presentation_currency or None,
        },
        "result": {"parties": parties},
        "performance": {"execution_ms": int((time.perf_counter() - started) * 1000), "cache_hit": False},
    }
    frappe.cache().set_value(cache_key, payload, expires_in_sec=EXECUTION_CACHE_TTL_SECONDS)
    return payload


@insight_api()
def run_balance_sheet(
    report: str,
    company: str,
    as_of_date: str,
    prior_as_of_date: str | None = None,
    cost_center: str | list | None = None,
    project: str | list | None = None,
    department: str | list | None = None,
    branch: str | list | None = None,
    finance_book: str | None = None,
    dimension_filters: str | dict | None = None,
    show_group_accounts: int = 1,
    show_zero_values: int = 0,
    show_unclosed_pl: int = 1,
    presentation_currency: str | None = None,
    use_cache: int = 1,
) -> dict:
    """Run a balance sheet. Optional `prior_as_of_date` adds a comparison column."""
    _require_read()
    from neotec_insight.neotec_insight.utils.balance_execution import run_balance_sheet_engine

    doc = _resolve_report_doc(report)
    if not company:
        frappe.throw("company is required.")
    if not as_of_date:
        frappe.throw("as_of_date is required (YYYY-MM-DD).")

    dim_filters = _parse_dimension_filters(dimension_filters)
    # v1.9.58 — normalise native dim params.
    cost_center = _normalise_dim_param(cost_center)
    project = _normalise_dim_param(project)
    department = _normalise_dim_param(department)
    branch = _normalise_dim_param(branch)
    if department:
        dim_filters = {**dim_filters, "department": department}
    if branch:
        dim_filters = {**dim_filters, "branch": branch}

    cache_key = _execution_cache_key(
        report_name=doc.name, user=frappe.session.user,
        company=company, as_of_date=as_of_date,
        prior_as_of_date=prior_as_of_date or "",
        cost_center=sorted(cost_center) if cost_center else cost_center,
        project=sorted(project) if project else project,
        finance_book=finance_book or "",
        dims=json.dumps(dim_filters, sort_keys=True, default=str),
        sga=cint(show_group_accounts), szv=cint(show_zero_values),
        sup=cint(show_unclosed_pl), pc=presentation_currency or "",
        kind="balance_sheet",
    )
    if cint(use_cache):
        cached = frappe.cache().get_value(cache_key)
        if isinstance(cached, dict):
            cached["performance"] = {**cached.get("performance", {}), "cache_hit": True}
            return cached

    started = time.perf_counter()
    try:
        result = run_balance_sheet_engine(
            company=company, as_of_date=as_of_date,
            prior_as_of_date=prior_as_of_date,
            cost_center=cost_center, project=project,
            finance_book=finance_book, dimension_filters=dim_filters,
            show_group_accounts=bool(cint(show_group_accounts)),
            show_zero_values=bool(cint(show_zero_values)),
            show_unclosed_pl=bool(cint(show_unclosed_pl)),
            presentation_currency=presentation_currency or None,
        )
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Balance sheet failed")
        frappe.throw(f"Balance sheet failed: {e}")

    payload = {
        "report": {
            "name": doc.name, "report_name": doc.report_name,
            "slug": doc.slug, "report_type": getattr(doc, "report_type", "balance_sheet"),
        },
        "filters": {
            "company": company, "as_of_date": as_of_date,
            "prior_as_of_date": prior_as_of_date,
            "cost_center": cost_center, "project": project, "department": department,
            "finance_book": finance_book, "dimension_filters": dim_filters,
            "show_group_accounts": cint(show_group_accounts),
            "show_zero_values": cint(show_zero_values),
            "show_unclosed_pl": cint(show_unclosed_pl),
            "presentation_currency": presentation_currency or None,
        },
        "result": result,
        "performance": {"execution_ms": int((time.perf_counter() - started) * 1000), "cache_hit": False},
    }
    frappe.cache().set_value(cache_key, payload, expires_in_sec=EXECUTION_CACHE_TTL_SECONDS)
    return payload


@insight_api()
def run_trial_balance_pivot(
    report: str,
    company: str,
    fiscal_year: str | int,
    as_of_date: str,
    pivot_by: str = "cost_center",
    finance_book: str | None = None,
    show_group_accounts: int = 1,
    show_zero_values: int = 0,
    presentation_currency: str | None = None,
    use_cache: int = 1,
) -> dict:
    """Trial Balance pivoted by dimension — one closing balance per dimension."""
    _require_read()
    from neotec_insight.neotec_insight.utils.balance_execution import run_trial_balance_pivot_engine

    doc = _resolve_report_doc(report)
    if not company or not as_of_date:
        frappe.throw("company and as_of_date are required.")
    fy_start = _resolve_fiscal_year_start(fiscal_year, company)
    pivot_by = (pivot_by or "cost_center").strip()

    cache_key = _execution_cache_key(
        report_name=doc.name, user=frappe.session.user,
        company=company, fy_start=fy_start, as_of_date=as_of_date,
        pivot_by=pivot_by, finance_book=finance_book or "",
        sga=cint(show_group_accounts), szv=cint(show_zero_values),
        pc=presentation_currency or "", kind="trial_balance_pivot",
    )
    if cint(use_cache):
        cached = frappe.cache().get_value(cache_key)
        if isinstance(cached, dict):
            cached["performance"] = {**cached.get("performance", {}), "cache_hit": True}
            return cached

    started = time.perf_counter()
    try:
        result = run_trial_balance_pivot_engine(
            company=company, fiscal_year_start=fy_start, as_of_date=as_of_date,
            pivot_by=pivot_by, finance_book=finance_book,
            show_group_accounts=bool(cint(show_group_accounts)),
            show_zero_values=bool(cint(show_zero_values)),
            presentation_currency=presentation_currency or None,
        )
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Trial balance pivot failed")
        frappe.throw(f"Trial balance pivot failed: {e}")

    payload = {
        "report": {
            "name": doc.name, "report_name": doc.report_name,
            "slug": doc.slug, "report_type": getattr(doc, "report_type", "trial_balance"),
        },
        "filters": {
            "company": company, "fiscal_year": fiscal_year,
            "fiscal_year_start": fy_start, "as_of_date": as_of_date,
            "pivot_by": pivot_by, "finance_book": finance_book,
            "show_group_accounts": cint(show_group_accounts),
            "show_zero_values": cint(show_zero_values),
            "presentation_currency": presentation_currency or None,
        },
        "result": result,
        "performance": {"execution_ms": int((time.perf_counter() - started) * 1000), "cache_hit": False},
    }
    frappe.cache().set_value(cache_key, payload, expires_in_sec=EXECUTION_CACHE_TTL_SECONDS)
    return payload


@insight_api()
def run_balance_sheet_pivot(
    report: str,
    company: str,
    as_of_date: str,
    pivot_by: str = "cost_center",
    finance_book: str | None = None,
    show_group_accounts: int = 1,
    show_zero_values: int = 0,
    presentation_currency: str | None = None,
    use_cache: int = 1,
) -> dict:
    """Balance Sheet pivoted by dimension — one balance column per dimension."""
    _require_read()
    from neotec_insight.neotec_insight.utils.balance_execution import run_balance_sheet_pivot_engine

    doc = _resolve_report_doc(report)
    if not company or not as_of_date:
        frappe.throw("company and as_of_date are required.")
    pivot_by = (pivot_by or "cost_center").strip()

    cache_key = _execution_cache_key(
        report_name=doc.name, user=frappe.session.user,
        company=company, as_of_date=as_of_date,
        pivot_by=pivot_by, finance_book=finance_book or "",
        sga=cint(show_group_accounts), szv=cint(show_zero_values),
        pc=presentation_currency or "", kind="balance_sheet_pivot",
    )
    if cint(use_cache):
        cached = frappe.cache().get_value(cache_key)
        if isinstance(cached, dict):
            cached["performance"] = {**cached.get("performance", {}), "cache_hit": True}
            return cached

    started = time.perf_counter()
    try:
        result = run_balance_sheet_pivot_engine(
            company=company, as_of_date=as_of_date,
            pivot_by=pivot_by, finance_book=finance_book,
            show_group_accounts=bool(cint(show_group_accounts)),
            show_zero_values=bool(cint(show_zero_values)),
            presentation_currency=presentation_currency or None,
        )
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Balance sheet pivot failed")
        frappe.throw(f"Balance sheet pivot failed: {e}")

    payload = {
        "report": {
            "name": doc.name, "report_name": doc.report_name,
            "slug": doc.slug, "report_type": getattr(doc, "report_type", "balance_sheet"),
        },
        "filters": {
            "company": company, "as_of_date": as_of_date,
            "pivot_by": pivot_by, "finance_book": finance_book,
            "show_group_accounts": cint(show_group_accounts),
            "show_zero_values": cint(show_zero_values),
            "presentation_currency": presentation_currency or None,
        },
        "result": result,
        "performance": {"execution_ms": int((time.perf_counter() - started) * 1000), "cache_hit": False},
    }
    frappe.cache().set_value(cache_key, payload, expires_in_sec=EXECUTION_CACHE_TTL_SECONDS)
    return payload


@insight_api()
def run_balance_sheet_combo_pivot(
    report: str,
    company: str,
    as_of_date: str,
    dim1: str = "cost_center",
    dim2: str = "project",
    finance_book: str | None = None,
    show_group_accounts: int = 1,
    show_zero_values: int = 0,
    presentation_currency: str | None = None,
    use_cache: int = 1,
) -> dict:
    """Combo (two-dimension) Balance Sheet pivot — same account-tree structure
    as the dimension pivot, one column per (dim1 × dim2). Lets the Combo view
    reuse the Dimension view's renderer, Excel and Print."""
    _require_read()
    from neotec_insight.neotec_insight.utils.balance_execution import run_balance_sheet_combo_pivot_engine

    doc = _resolve_report_doc(report)
    if not company or not as_of_date:
        frappe.throw("company and as_of_date are required.")
    dim1 = (dim1 or "cost_center").strip()
    dim2 = (dim2 or "project").strip()

    cache_key = _execution_cache_key(
        report_name=doc.name, user=frappe.session.user,
        company=company, as_of_date=as_of_date,
        dim1=dim1, dim2=dim2, finance_book=finance_book or "",
        sga=cint(show_group_accounts), szv=cint(show_zero_values),
        pc=presentation_currency or "", kind="balance_sheet_combo_pivot",
    )
    if cint(use_cache):
        cached = frappe.cache().get_value(cache_key)
        if isinstance(cached, dict):
            cached["performance"] = {**cached.get("performance", {}), "cache_hit": True}
            return cached

    started = time.perf_counter()
    try:
        result = run_balance_sheet_combo_pivot_engine(
            company=company, as_of_date=as_of_date,
            dim1=dim1, dim2=dim2, finance_book=finance_book,
            show_group_accounts=bool(cint(show_group_accounts)),
            show_zero_values=bool(cint(show_zero_values)),
            presentation_currency=presentation_currency or None,
        )
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Balance sheet combo pivot failed")
        frappe.throw(f"Balance sheet combo failed: {e}")

    payload = {
        "report": {
            "name": doc.name, "report_name": doc.report_name,
            "slug": doc.slug, "report_type": getattr(doc, "report_type", "balance_sheet"),
        },
        "filters": {
            "company": company, "as_of_date": as_of_date,
            "dim1": dim1, "dim2": dim2, "finance_book": finance_book,
            "show_group_accounts": cint(show_group_accounts),
            "show_zero_values": cint(show_zero_values),
            "presentation_currency": presentation_currency or None,
        },
        "result": result,
        "performance": {"execution_ms": int((time.perf_counter() - started) * 1000), "cache_hit": False},
    }
    frappe.cache().set_value(cache_key, payload, expires_in_sec=EXECUTION_CACHE_TTL_SECONDS)
    return payload


@insight_api()
def run_pnl_statement(
    report: str,
    company: str,
    from_date: str,
    to_date: str,
    cost_center: str | None = None,
    project: str | None = None,
    department: str | None = None,
    branch: str | None = None,
    finance_book: str | None = None,
    dimension_filters: str | dict | None = None,
    show_group_accounts: int = 1,
    show_zero_values: int = 0,
    presentation_currency: str | None = None,
    use_cache: int = 1,
) -> dict:
    """Run the chart-of-accounts Profit & Loss Statement for a date range."""
    _require_read()
    from neotec_insight.neotec_insight.utils.balance_execution import run_pnl_statement_engine

    doc = _resolve_report_doc(report)
    if not company:
        frappe.throw("company is required.")
    if not from_date or not to_date:
        frappe.throw("from_date and to_date are required (YYYY-MM-DD).")

    dim_filters = _parse_dimension_filters(dimension_filters)
    if department:
        dim_filters = {**dim_filters, "department": department}
    if branch:
        dim_filters = {**dim_filters, "branch": branch}

    cache_key = _execution_cache_key(
        report_name=doc.name, user=frappe.session.user,
        company=company, from_date=from_date, to_date=to_date,
        cost_center=cost_center, project=project,
        finance_book=finance_book or "",
        dims=json.dumps(dim_filters, sort_keys=True),
        sga=cint(show_group_accounts), szv=cint(show_zero_values),
        pc=presentation_currency or "",
        kind="pnl_statement",
    )
    if cint(use_cache):
        cached = frappe.cache().get_value(cache_key)
        if isinstance(cached, dict):
            cached["performance"] = {**cached.get("performance", {}), "cache_hit": True}
            return cached

    started = time.perf_counter()
    try:
        result = run_pnl_statement_engine(
            company=company, from_date=from_date, to_date=to_date,
            cost_center=cost_center, project=project,
            finance_book=finance_book, dimension_filters=dim_filters,
            show_group_accounts=bool(cint(show_group_accounts)),
            show_zero_values=bool(cint(show_zero_values)),
            presentation_currency=presentation_currency or None,
        )
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "P&L statement failed")
        frappe.throw(f"Profit & Loss Statement failed: {e}")

    payload = {
        "report": {
            "name": doc.name, "report_name": doc.report_name,
            "slug": doc.slug, "report_type": getattr(doc, "report_type", "pnl_statement"),
        },
        "filters": {
            "company": company, "from_date": from_date, "to_date": to_date,
            "cost_center": cost_center, "project": project, "department": department,
            "finance_book": finance_book, "dimension_filters": dim_filters,
            "show_group_accounts": cint(show_group_accounts),
            "show_zero_values": cint(show_zero_values),
            "presentation_currency": presentation_currency or None,
        },
        "result": result,
        "performance": {"execution_ms": int((time.perf_counter() - started) * 1000), "cache_hit": False},
    }
    frappe.cache().set_value(cache_key, payload, expires_in_sec=EXECUTION_CACHE_TTL_SECONDS)
    return payload


# ── P&L Statement by period (v2.65.0) ──────────────────────────────────────


def _pnl_period_slices(from_date: str, to_date: str, granularity: str) -> list[dict]:
    """Column definitions for a granularity, plus the months each rolls up.

    P&L figures are *flows*, so a quarter is the sum of its months. The engine
    is therefore run once per calendar month in range and every other column —
    quarter, half, YTD — is derived by addition. Twelve queries at worst,
    whatever combination of columns is asked for; re-running the engine per
    column would have been up to twenty-eight.

    Month slices are clamped to the requested range, so a report from 15 Feb
    to 20 Aug gives a part-month first and last column rather than silently
    widening to whole months.
    """
    fd, td = getdate(from_date), getdate(to_date)
    if td < fd:
        return []

    months: list[dict] = []
    y, m = fd.year, fd.month
    while (y, m) <= (td.year, td.month):
        first = date(y, m, 1)
        last = date(y, m, calendar.monthrange(y, m)[1])
        months.append({
            "key": f"{y:04d}-{m:02d}",
            "label": f"{calendar.month_abbr[m]} {y}",
            "from": str(max(first, fd)),
            "to": str(min(last, td)),
            "y": y, "m": m,
        })
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)

    g = (granularity or "month").lower()
    want_month = "month" in g
    want_quarter = "quarter" in g
    want_half = "half" in g
    # 'total' is what the client sends for the classic single-column report.
    # Without this alias it fell through to the monthly default and returned
    # twelve columns to a caller that asked for one.
    want_ytd = g in ("ytd", "total") or "ytd" in g
    if not any([want_month, want_quarter, want_half, want_ytd]):
        want_month = True

    cols: list[dict] = []
    if want_month:
        for mo in months:
            # from/to travel with the column. They were previously left on the
            # internal month list only, so the caller — which runs the engine
            # per month column — raised KeyError: 'from'.
            cols.append({"key": mo["key"], "label": mo["label"], "months": [mo["key"]],
                         "kind": "month", "from": mo["from"], "to": mo["to"]})

    def _bucket(size: int, kind: str, namer):
        seen: dict[tuple, list] = {}
        for mo in months:
            idx = (mo["m"] - 1) // size
            seen.setdefault((mo["y"], idx), []).append(mo["key"])
        for (yy, idx), keys in seen.items():
            cols.append({"key": f"{kind}-{yy}-{idx + 1}", "label": namer(yy, idx),
                         "months": keys, "kind": kind})

    if want_quarter:
        _bucket(3, "quarter", lambda yy, i: f"Q{i + 1} {yy}")
    if want_half:
        _bucket(6, "half", lambda yy, i: f"H{i + 1} {yy}")

    # A total column always closes the report — a statement whose columns do
    # not add to the period figure invites the reader to add them up by hand.
    if want_ytd or len(cols) != 1:
        cols.append({"key": "total", "label": "Total",
                     "months": [mo["key"] for mo in months], "kind": "total"})

    # Interleave rather than grouping by kind: a quarter column belongs
    # immediately after the last month it covers, which is how a comparative
    # statement is read. Sorting by (last month covered, kind) gives
    # Jan Feb Mar Q1 Apr May Jun Q2 H1 Total.
    order = {"month": 0, "quarter": 1, "half": 2, "total": 3}
    cols.sort(key=lambda c: (c["months"][-1] if c["months"] else "",
                             order.get(c["kind"], 9)))
    return cols


@insight_api()
def run_pnl_statement_periods(
    report: str,
    company: str,
    from_date: str,
    to_date: str,
    granularity: str = "month",
    cost_center: str | None = None,
    project: str | None = None,
    department: str | None = None,
    branch: str | None = None,
    finance_book: str | None = None,
    dimension_filters: str | dict | None = None,
    show_group_accounts: int = 1,
    show_zero_values: int = 0,
    presentation_currency: str | None = None,
    use_cache: int = 1,
) -> dict:
    """Profit & Loss Statement split into period columns.

    Same accounts and the same tree as the single-column report; each account
    carries an amount per column instead of one figure.
    """
    _require_read()
    started = time.perf_counter()
    cols = _pnl_period_slices(from_date, to_date, granularity)
    if not cols:
        frappe.throw("from_date must not be after to_date.")

    month_keys = sorted({k for c in cols for k in c["months"]})
    if len(month_keys) > 36:
        frappe.throw("That range spans too many months. Narrow it to three years or less.")

    # One engine run per month; everything else is addition.
    by_month: dict[str, dict] = {}
    base = None
    # Always run every calendar month in range, whatever columns were asked
    # for — quarters and halves are sums of these. Built with an explicit
    # month granularity so the set does not depend on the requested one.
    month_slices = [c for c in _pnl_period_slices(from_date, to_date, "month")
                    if c["kind"] == "month"]
    for sl in month_slices:
        run = run_pnl_statement(
            report=report, company=company, from_date=sl["from"], to_date=sl["to"],
            cost_center=cost_center, project=project, department=department, branch=branch,
            finance_book=finance_book, dimension_filters=dimension_filters,
            show_group_accounts=show_group_accounts, show_zero_values=1,
            presentation_currency=presentation_currency, use_cache=use_cache,
        )
        by_month[sl["key"]] = run["result"]
        if base is None:
            base = run

    if base is None:
        frappe.throw("No periods in range.")

    # Union of accounts across months, keeping the first month's tree order so
    # an account that only transacts in December still appears in its proper
    # place rather than being appended at the end.
    order: list[str] = []
    meta: dict[str, dict] = {}
    for mk in sorted(by_month):
        for a in by_month[mk].get("accounts", []):
            if a["name"] not in meta:
                meta[a["name"]] = a
                order.append(a["name"])

    accounts = []
    for name in order:
        a = meta[name]
        amounts = {}
        for c in cols:
            amounts[c["key"]] = flt(sum(
                next((x["amount"] for x in by_month.get(mk, {}).get("accounts", [])
                      if x["name"] == name), 0.0)
                for mk in c["months"]), 2)
        if not cint(show_zero_values) and not any(abs(v) > 0.005 for v in amounts.values()):
            continue
        accounts.append({**a, "amounts": amounts})

    def _sum(field):
        out = {}
        for c in cols:
            out[c["key"]] = flt(sum(
                (by_month.get(mk, {}).get("summary", {}) or {}).get(field, 0.0)
                for mk in c["months"]), 2)
        return out

    income, expense = _sum("total_income"), _sum("total_expense")
    net = {k: flt(income.get(k, 0.0) - expense.get(k, 0.0), 2) for k in income}

    return {
        "report": base["report"],
        "filters": {**base["filters"], "from_date": from_date, "to_date": to_date,
                    "granularity": granularity},
        "columns": cols,
        "result": {
            "accounts": accounts,
            "currency": base["result"].get("currency"),
            "summary": {"total_income": income, "total_expense": expense, "net_profit": net},
        },
        "performance": {"execution_ms": int((time.perf_counter() - started) * 1000),
                        "months_run": len(by_month)},
    }


@insight_api()
def run_pnl_statement_pivot(
    report: str,
    company: str,
    from_date: str,
    to_date: str,
    pivot_by: str = "cost_center",
    finance_book: str | None = None,
    show_group_accounts: int = 1,
    show_zero_values: int = 0,
    presentation_currency: str | None = None,
    use_cache: int = 1,
) -> dict:
    """Dimension-pivot variant of the CoA P&L — account tree rows, one column
    per cost center / department / project."""
    _require_read()
    from neotec_insight.neotec_insight.utils.balance_execution import run_pnl_statement_pivot_engine

    doc = _resolve_report_doc(report)
    if not company:
        frappe.throw("company is required.")
    if not from_date or not to_date:
        frappe.throw("from_date and to_date are required.")
    pivot_by = (pivot_by or "cost_center").strip()

    cache_key = _execution_cache_key(
        report_name=doc.name, user=frappe.session.user,
        company=company, from_date=from_date, to_date=to_date,
        pivot_by=pivot_by, finance_book=finance_book or "",
        sga=cint(show_group_accounts), szv=cint(show_zero_values),
        pc=presentation_currency or "",
        kind="pnl_statement_pivot",
    )
    if cint(use_cache):
        cached = frappe.cache().get_value(cache_key)
        if isinstance(cached, dict):
            cached["performance"] = {**cached.get("performance", {}), "cache_hit": True}
            return cached

    started = time.perf_counter()
    try:
        result = run_pnl_statement_pivot_engine(
            company=company, from_date=from_date, to_date=to_date,
            pivot_by=pivot_by, finance_book=finance_book,
            show_group_accounts=bool(cint(show_group_accounts)),
            show_zero_values=bool(cint(show_zero_values)),
            presentation_currency=presentation_currency or None,
        )
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "P&L statement pivot failed")
        frappe.throw(f"Profit & Loss pivot failed: {e}")

    payload = {
        "report": {
            "name": doc.name, "report_name": doc.report_name,
            "slug": doc.slug, "report_type": getattr(doc, "report_type", "pnl_statement"),
        },
        "filters": {
            "company": company, "from_date": from_date, "to_date": to_date,
            "pivot_by": pivot_by, "finance_book": finance_book,
            "show_group_accounts": cint(show_group_accounts),
            "show_zero_values": cint(show_zero_values),
            "presentation_currency": presentation_currency or None,
        },
        "result": result,
        "performance": {"execution_ms": int((time.perf_counter() - started) * 1000), "cache_hit": False},
    }
    frappe.cache().set_value(cache_key, payload, expires_in_sec=EXECUTION_CACHE_TTL_SECONDS)
    return payload


@insight_api()
def run_pnl_statement_combo_pivot(
    report: str,
    company: str,
    from_date: str,
    to_date: str,
    dim1: str = "cost_center",
    dim2: str = "project",
    finance_book: str | None = None,
    show_group_accounts: int = 1,
    show_zero_values: int = 0,
    presentation_currency: str | None = None,
    use_cache: int = 1,
) -> dict:
    """Combo (two-dimension) P&L statement pivot. Same account-tree structure
    as the dimension pivot, with one column per (dim1 × dim2) combination, so
    the Combo view shares the Dimension view's renderer, Excel and Print."""
    _require_read()
    from neotec_insight.neotec_insight.utils.balance_execution import run_pnl_statement_combo_pivot_engine

    doc = _resolve_report_doc(report)
    if not company:
        frappe.throw("company is required.")
    if not from_date or not to_date:
        frappe.throw("from_date and to_date are required.")
    dim1 = (dim1 or "cost_center").strip()
    dim2 = (dim2 or "project").strip()

    cache_key = _execution_cache_key(
        report_name=doc.name, user=frappe.session.user,
        company=company, from_date=from_date, to_date=to_date,
        dim1=dim1, dim2=dim2, finance_book=finance_book or "",
        sga=cint(show_group_accounts), szv=cint(show_zero_values),
        pc=presentation_currency or "",
        kind="pnl_statement_combo_pivot",
    )
    if cint(use_cache):
        cached = frappe.cache().get_value(cache_key)
        if isinstance(cached, dict):
            cached["performance"] = {**cached.get("performance", {}), "cache_hit": True}
            return cached

    started = time.perf_counter()
    try:
        result = run_pnl_statement_combo_pivot_engine(
            company=company, from_date=from_date, to_date=to_date,
            dim1=dim1, dim2=dim2, finance_book=finance_book,
            show_group_accounts=bool(cint(show_group_accounts)),
            show_zero_values=bool(cint(show_zero_values)),
            presentation_currency=presentation_currency or None,
        )
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "P&L statement combo pivot failed")
        frappe.throw(f"Profit & Loss combo failed: {e}")

    payload = {
        "report": {
            "name": doc.name, "report_name": doc.report_name,
            "slug": doc.slug, "report_type": getattr(doc, "report_type", "pnl_statement"),
        },
        "filters": {
            "company": company, "from_date": from_date, "to_date": to_date,
            "dim1": dim1, "dim2": dim2, "finance_book": finance_book,
            "show_group_accounts": cint(show_group_accounts),
            "show_zero_values": cint(show_zero_values),
            "presentation_currency": presentation_currency or None,
        },
        "result": result,
        "performance": {"execution_ms": int((time.perf_counter() - started) * 1000), "cache_hit": False},
    }
    frappe.cache().set_value(cache_key, payload, expires_in_sec=EXECUTION_CACHE_TTL_SECONDS)
    return payload


def _resolve_fiscal_year_start(fiscal_year: str | int, company: str | None = None) -> str:
    """Accept either a Fiscal Year DocType name ('FY-2026') or an integer
    year (2026). Returns the start date as 'YYYY-MM-DD'.

    v1.9.59 — when a `company` is supplied, prefer that company's
    fiscal_year_bounds so non-Jan-start companies (India: Apr-start, etc.)
    get correct boundaries. Without `company`, falls back to the legacy
    behaviour for backward compatibility with old callers.
    """
    if company:
        from neotec_insight.neotec_insight.utils.fiscal_year import fiscal_year_bounds
        try:
            s, _ = fiscal_year_bounds(company, fiscal_year)
            return s.isoformat()
        except Exception:
            pass  # fall through to legacy resolution
    if isinstance(fiscal_year, int) or (isinstance(fiscal_year, str) and fiscal_year.isdigit()):
        # Treat as a calendar year. Try to find a matching Fiscal Year.
        yr = int(fiscal_year)
        try:
            rows = frappe.get_all(
                "Fiscal Year",
                filters=[["year_start_date", ">=", f"{yr - 1}-12-31"], ["year_start_date", "<=", f"{yr}-12-31"]],
                fields=["year_start_date"], limit_page_length=1,
                order_by="modified desc",
            )
            if rows:
                return str(rows[0]["year_start_date"])
        except Exception:
            pass
        return f"{yr}-01-01"
    # Treat as a Fiscal Year name.
    try:
        d = frappe.db.get_value("Fiscal Year", fiscal_year, "year_start_date")
        if d:
            return str(d)
    except Exception:
        pass
    return f"{fiscal_year}-01-01"


def _parse_root_types(root_types: str | list[str] | None) -> list[str]:
    if not root_types:
        return []
    if isinstance(root_types, str):
        parsed = frappe.parse_json(root_types) if root_types.startswith("[") else [s.strip() for s in root_types.split(",")]
        if isinstance(parsed, list):
            return [str(s) for s in parsed if s]
        return []
    if isinstance(root_types, list):
        return [str(s) for s in root_types if s]
    return []


@insight_api()
def run_report_row_drill(
    report: str,
    row_key: str,
    fiscal_year: int,
    month_from: int = 0,
    month_to: int = 11,
    cost_center: str | list | None = None,
    project: str | list | None = None,
    department: str | list | None = None,
    branch: str | list | None = None,
    company: str | None = None,
    period_mode: str = "fiscal_year",
    period_from_date: str | None = None,
    period_to_date: str | None = None,
    use_cache: int = 1,
) -> dict:
    """Per-account monthly breakdown for one P&L source row.

    Returns the accounts mapped to this row's flag, each with their own
    {0..11: amount} monthly map for actuals. Group bindings are expanded to
    leaves via the same lft/rgt resolution used by the main engine.

    Per-account budget is NOT returned because Insight Budget Cells are
    keyed by row_key, not by account — budget lives at the P&L line level,
    not the chart-of-accounts level. The frontend should show empty cells
    in the Budget column for drill rows.

    Returns:
        {
            "row_key": "...",
            "flag": "...",                  # the flag bound to this row
            "accounts": [
                {
                    "account": "11200002 - ...", "account_code": "11200002",
                    "account_name": "...", "monthly": {0: 1000.0, 1: 1500.0, ...},
                    "is_group_binding_leaf": false,
                    "parent_group": null,    # populated if this account came from a group binding
                }, ...
            ],
            "totals": {0: ..., 11: ...},     # sum across accounts; should match parent row's monthly
            "performance": {execution_ms, cache_hit},
        }
    """
    _require_read()
    doc = _resolve_report_doc(report)
    if not row_key:
        frappe.throw("row_key is required.")

    # Resolve the row's flag from the report definition.
    definition = json.loads(doc.definition_json or "{}")
    target_row = None
    for r in definition.get("rows", []):
        if r.get("key") == row_key:
            target_row = r
            break
    if not target_row:
        frappe.throw(f"Row '{row_key}' not found in report '{doc.name}'.")
    if target_row.get("kind") != "source":
        frappe.throw(f"Row '{row_key}' is a {target_row.get('kind')} row — only source rows can be drilled.")
    flag = (target_row.get("flag") or target_row.get("label") or "").strip()
    if not flag:
        frappe.throw(f"Row '{row_key}' has no flag — nothing to drill.")

    fy = cint(fiscal_year)
    mf = max(0, min(cint(month_from), 11))
    mt = max(mf, min(cint(month_to), 11))

    # v1.9.58 — multi-select native dims. Normalise then sort for cache key.
    cost_center = _normalise_dim_param(cost_center)
    project = _normalise_dim_param(project)
    department = _normalise_dim_param(department)
    branch = _normalise_dim_param(branch)

    cache_key = _execution_cache_key(
        report_name=doc.name, user=frappe.session.user,
        row_key=row_key, fy=fy, mf=mf, mt=mt,
        cost_center=sorted(cost_center) if cost_center else cost_center,
        project=sorted(project) if project else project,
        department=sorted(department) if department else department,
        branch=sorted(branch) if branch else branch,
        company=company, kind="row_drill",
        period_mode=period_mode,
        period_from_date=period_from_date if period_mode == "date_range" else None,
        period_to_date=period_to_date if period_mode == "date_range" else None,
        hide_zero=cint(getattr(doc, "hide_zero_accounts", 0)),
        hide_group=cint(getattr(doc, "hide_group_accounts", 0)),
    )
    if cint(use_cache):
        cached = frappe.cache().get_value(cache_key)
        if isinstance(cached, dict):
            cached["performance"] = {**cached.get("performance", {}), "cache_hit": True}
            return cached

    started = time.perf_counter()

    # Get the accounts bound to this flag. load_flag_to_accounts already
    # resolves group bindings to their leaves, so we get a flat list.
    flag_map = load_flag_to_accounts(doc.name)
    accounts = flag_map.get(flag) or []
    if not accounts:
        payload = {
            "row_key": row_key, "flag": flag, "accounts": [], "totals": {m: 0.0 for m in range(mf, mt + 1)},
            "performance": {"execution_ms": int((time.perf_counter() - started) * 1000), "cache_hit": False},
        }
        frappe.cache().set_value(cache_key, payload, expires_in_sec=EXECUTION_CACHE_TTL_SECONDS)
        return payload

    # Also fetch the raw mapping rows so we can mark which accounts came from
    # a group binding (purely for UI hinting — we never group-display them).
    raw_mappings = frappe.get_all(
        "Account Flag Mapping",
        filters={"report": doc.name, "flag": flag},
        fields=["account", "is_group_binding"],
        limit_page_length=0,
    )
    group_bind_parents: set[str] = set()
    for m in raw_mappings:
        if m.get("is_group_binding"):
            group_bind_parents.add(m["account"])

    # Pull account metadata in one query.
    acc_meta = frappe.get_all(
        "Account",
        filters={"name": ["in", accounts]},
        fields=["name", "account_number", "account_name", "parent_account", "is_group"],
        limit_page_length=0,
    )
    acc_meta_by_name = {a["name"]: a for a in acc_meta}

    # Query GL Entry once for all accounts in this drill, grouped by
    # (account, month). Reuses the company filter from cost_center if needed.
    months_in_window = list(range(mf, mt + 1))

    # We need a company filter; if the caller didn't supply one, infer from
    # the report's company field (fallback to the accounts' company).
    effective_company = company or doc.company
    if not effective_company and acc_meta:
        effective_company = acc_meta[0].get("company") or None

    per_account_monthly = _gl_sums_per_account_month(
        company=effective_company,
        fiscal_year=fy,
        months=months_in_window,
        cost_center=cost_center, project=project,
        department=department, branch=branch,
        accounts=accounts,
        row_scope=target_row.get("dimension_scope"),
        period_mode=period_mode,
        period_from_date=period_from_date,
        period_to_date=period_to_date,
    )

    # v2.34.0 — prior-year actuals per account, so drill rows carry the FY-1
    # comparison column and growth %. Budget stays row-level by design
    # (Insight Budget Cells key on row_key, not account).
    try:
        per_account_prev = _gl_sums_per_account_month(
            company=effective_company,
            fiscal_year=fy - 1,
            months=months_in_window,
            cost_center=cost_center, project=project,
            department=department, branch=branch,
            accounts=accounts,
            row_scope=target_row.get("dimension_scope"),
            period_mode="fiscal_year",
        )
    except Exception:
        # v3.9.9 — prior year unavailable: no comparison column, never zeros
        frappe.log_error(title="Insight row drill: prior year failed")
        per_account_prev = None

    # Build the response.
    rows = []
    totals = {m: 0.0 for m in months_in_window}
    for acc_name in accounts:
        meta = acc_meta_by_name.get(acc_name) or {}
        monthly = per_account_monthly.get(acc_name) or {}
        for m in months_in_window:
            v = float(monthly.get(m) or 0.0)
            totals[m] = totals[m] + v
        # Find which group (if any) this leaf came from. Walk the parent chain
        # and stop at the first parent that matches a group_bind_parents entry.
        parent_group = None
        cur_parent = meta.get("parent_account")
        guard = 0
        while cur_parent and guard < 20:
            if cur_parent in group_bind_parents:
                parent_group = cur_parent
                break
            cur_parent = frappe.db.get_value("Account", cur_parent, "parent_account")
            guard += 1
        rows.append({
            "account": acc_name,
            "account_code": meta.get("account_number") or "",
            "account_name": meta.get("account_name") or acc_name,
            "monthly": {m: round(float(monthly.get(m) or 0.0), 2) for m in months_in_window},
            # None when the prior year could not be read: no comparison is shown
            "monthly_prev": (None if per_account_prev is None else
                             {m: round(float((per_account_prev.get(acc_name) or {}).get(m) or 0.0), 2)
                              for m in months_in_window}),
            "is_group_binding_leaf": parent_group is not None,
            "parent_group": parent_group,
            "is_group": bool(meta.get("is_group")),
        })

    # v1.9.92 — apply the report's display defaults so the drill matches what
    # the definition asks for. Group accounts hold no GL postings and zero
    # rows contribute nothing, so filtering them never changes the parent
    # total — it only removes noise.
    if cint(getattr(doc, "hide_group_accounts", 0)):
        rows = [r for r in rows if not r["is_group"]]
    if cint(getattr(doc, "hide_zero_accounts", 0)):
        rows = [r for r in rows if any(abs(float(v)) > 0.005 for v in r["monthly"].values())]

    # Sort by account_code to give a stable, scannable order.
    rows.sort(key=lambda r: r["account_code"] or r["account"])

    payload = {
        "row_key": row_key,
        "flag": flag,
        "accounts": rows,
        "totals": {m: round(v, 2) for m, v in totals.items()},
        "performance": {"execution_ms": int((time.perf_counter() - started) * 1000), "cache_hit": False},
    }
    frappe.cache().set_value(cache_key, payload, expires_in_sec=EXECUTION_CACHE_TTL_SECONDS)
    return payload


@insight_api()
def gl_drill_entries(
    report,
    row_key=None,
    account=None,
    fiscal_year=None,
    month_from=0,
    month_to=11,
    cost_center=None,
    project=None,
    department=None,
    branch=None,
    company=None,
    period_mode="fiscal_year",
    period_from_date=None,
    period_to_date=None,
    limit=500,
):
    """Raw GL Entry rows behind one Insight row (or one account within it).

    Applies the EXACT population that produced the displayed value: the row's
    bound accounts (or a single clicked account), the row's dimension scope,
    the global dimension filters, and the resolved date bounds (honouring
    date_range). Returns the entries, their net total (credit-debit, which
    reconciles with the figure on screen), a filter summary, and a deep link
    to ERPNext's General Ledger report with the same filters pre-applied.
    """
    _require_read()
    from neotec_insight.neotec_insight.utils.fiscal_year import resolve_date_bounds
    from urllib.parse import urlencode

    doc = _resolve_report_doc(report)
    definition = json.loads(doc.definition_json or "{}")
    target_row = None
    for r in definition.get("rows", []):
        if r.get("key") == row_key:
            target_row = r
            break
    row_scope = (target_row or {}).get("dimension_scope") or {}
    flag = ((target_row or {}).get("flag") or (target_row or {}).get("label") or "").strip()

    flag_map = load_flag_to_accounts(doc.name)
    bound_accounts = flag_map.get(flag) or []
    accounts = [account] if account else list(bound_accounts)
    if not accounts:
        return {"entries": [], "total": 0.0, "count": 0, "shown": 0, "filters": {}, "gl_report_url": ""}

    cost_center = _normalise_dim_param(cost_center)
    project = _normalise_dim_param(project)
    department = _normalise_dim_param(department)
    branch = _normalise_dim_param(branch)

    fy = cint(fiscal_year)
    mf = max(0, min(cint(month_from), 11))
    mt = max(mf, min(cint(month_to), 11))
    eff_company = company or doc.company

    ds, de = resolve_date_bounds(
        eff_company, fy, mf, mt,
        period_mode=period_mode,
        period_from_date=period_from_date,
        period_to_date=period_to_date,
    )

    filters = {
        "is_cancelled": 0,
        "account": ["in", accounts],
        "posting_date": ["between", [str(ds), str(de)]],
    }
    if eff_company:
        filters["company"] = eff_company

    def _add(col, val):
        if val in (None, "", []):
            return
        if isinstance(val, list):
            vals = [v for v in val if v]
            if vals:
                filters[col] = ["in", vals]
        else:
            filters[col] = val

    _add("cost_center", cost_center)
    _add("project", project)
    _add("department", department)
    _add("branch", branch)

    # Row-level dimension scope (e.g. Department IN [Assessment]).
    dim_col, dim_vals = None, []
    or_filters = None
    if isinstance(row_scope, dict):
        dt = (row_scope.get("dimension_type") or "").strip().lower()
        raw_vals = row_scope.get("dimension_values") or []
        include_blank = any(str(v).strip() == "__BLANK__" for v in raw_vals)
        dim_vals = [v for v in raw_vals if v and str(v).strip() != "__BLANK__"]
        dim_col = {
            "department": "department", "cost center": "cost_center",
            "cost_center": "cost_center", "project": "project", "branch": "branch",
        }.get(dt, dt.replace(" ", "_") if dt else None)
        try:
            if dim_col and frappe.db.has_column("GL Entry", dim_col):
                if include_blank:
                    or_filters = []
                    if dim_vals:
                        or_filters.append([dim_col, "in", dim_vals])
                    or_filters.append([dim_col, "is", "not set"])
                    or_filters.append([dim_col, "=", ""])
                elif dim_vals:
                    filters[dim_col] = ["in", dim_vals]
        except Exception:
            pass

    fields = ["posting_date", "account", "debit", "credit", "voucher_type",
              "voucher_no", "against", "party_type", "party", "cost_center",
              "project", "remarks"]
    if frappe.db.has_column("GL Entry", "department"):
        fields.append("department")

    entries = frappe.get_all(
        "GL Entry", filters=filters, or_filters=or_filters, fields=fields,
        order_by="posting_date asc, creation asc",
        limit_page_length=cint(limit) or 500,
    )
    total = sum(float(e.get("credit") or 0) - float(e.get("debit") or 0) for e in entries)
    try:
        cnt = frappe.db.count("GL Entry", filters=filters) if not or_filters else len(entries)
    except Exception:
        cnt = len(entries)

    # Deep link to ERPNext General Ledger query report (same filters).
    gl_params = {"company": eff_company or "", "from_date": str(ds), "to_date": str(de)}
    if account:
        gl_params["account"] = account
    if isinstance(cost_center, str) and cost_center:
        gl_params["cost_center"] = cost_center
    if isinstance(project, str) and project:
        gl_params["project"] = project
    from neotec_insight.neotec_insight.utils.compat import desk_url
    gl_report_url = desk_url("query-report/General Ledger") + "?" + urlencode(gl_params)

    return {
        "entries": entries,
        "total": total,
        "count": cnt,
        "shown": len(entries),
        "filters": {
            "accounts": accounts,
            "date_from": str(ds),
            "date_to": str(de),
            "scope_dimension": dim_col if (dim_col and dim_vals) else None,
            "scope_values": dim_vals if (dim_col and dim_vals) else [],
            "company": eff_company,
        },
        "gl_report_url": gl_report_url,
    }















# ── GL: document description + party grouping (v2.56.0) ─────────────────────


_DOCFIELD_SKIP = {"Section Break", "Column Break", "Tab Break", "HTML", "Button",
                  "Image", "Fold", "Heading", "Table", "Table MultiSelect",
                  "Signature", "Password", "Attach Image"}


@insight_api()
def voucher_field_options(voucher_types=None):
    """Fields that can be pulled from each source document onto ledger rows.

    Discovered from the live DocType meta rather than hard-coded, so custom
    fields — which is where site-specific narration usually lives — are offered
    alongside the standard ones. Layout elements and child tables are dropped:
    they carry no scalar value a ledger cell could hold.
    """
    types = _normalise_dim_param(voucher_types) or []
    out = {}
    for dt in types:
        if not frappe.db.exists("DocType", dt) or not frappe.has_permission(dt, "read"):
            continue
        try:
            meta = frappe.get_meta(dt)
        except Exception:
            continue
        fields = []
        for df in meta.fields:
            if df.fieldtype in _DOCFIELD_SKIP or not df.fieldname:
                continue
            fields.append({"fieldname": df.fieldname,
                           "label": df.label or df.fieldname,
                           "fieldtype": df.fieldtype,
                           "custom": bool(getattr(df, "is_custom_field", 0))})
        fields.sort(key=lambda f: (not f["custom"], f["label"].lower()))
        out[dt] = fields
    return out


def _gl_ignored_journals(company, ignore_err, ignore_cr_dr_notes) -> list[str]:
    """Journal Entries ERPNext's General Ledger leaves out on request (v3.8.6).

    ignore_err: Exchange Rate Revaluation and Exchange Gain Or Loss journals.
    ignore_cr_dr_notes: Credit / Debit Note journals the system generated.
    """
    out: list[str] = []
    base = {"docstatus": 1}
    if company:
        base["company"] = company
    try:
        if ignore_err:
            out += frappe.get_all(
                "Journal Entry", pluck="name", limit_page_length=0,
                filters={**base, "voucher_type": ["in", ["Exchange Rate Revaluation", "Exchange Gain Or Loss"]]})
        if ignore_cr_dr_notes and frappe.db.has_column("Journal Entry", "is_system_generated"):
            out += frappe.get_all(
                "Journal Entry", pluck="name", limit_page_length=0,
                filters={**base, "voucher_type": ["in", ["Credit Note", "Debit Note"]], "is_system_generated": 1})
    except Exception:
        frappe.log_error(frappe.get_traceback(), "General Ledger: ignored journals lookup failed")
    return list(dict.fromkeys(out))


def _gl_voucher_types(where: str, params: dict, from_date, to_date) -> list[str]:
    """Distinct voucher types in the window, ignoring exclusions."""
    try:
        rows = frappe.db.sql(
            f"""SELECT DISTINCT g.voucher_type AS vt FROM `tabGL Entry` g
                WHERE {where} AND g.posting_date BETWEEN %(fd)s AND %(td)s""",
            {**params, "fd": from_date, "td": to_date}, as_dict=True)
    except Exception:
        return []
    return sorted({r["vt"] for r in rows if r.get("vt")})


def _gl_doc_fields(tx_rows: list[dict], wanted: dict) -> dict[tuple, dict]:
    """Requested source-document fields, keyed by (voucher_type, voucher_no).

    One query per voucher type, never per row — the same batching as
    `_gl_descriptions`, which this generalises. A ledger over a quarter can
    carry thousands of rows across a handful of doctypes; per-row fetching
    would make the feature unusable at exactly the sizes it is wanted for.

    Fields that do not exist on the doctype are dropped rather than throwing:
    a saved column set outliving a customisation should degrade to a blank
    column, not break the report.
    """
    if not wanted:
        return {}
    by_type: dict[str, set] = {}
    for r in tx_rows:
        vt, vno = r.get("voucher_type"), r.get("voucher_no")
        if vt and vno and vt in wanted:
            by_type.setdefault(vt, set()).add(vno)

    out: dict[tuple, dict] = {}
    for vt, vnos in by_type.items():
        names = [f for f in (wanted.get(vt) or []) if f]
        if not names:
            continue
        try:
            if not frappe.has_permission(vt, "read"):
                continue
            live = [f for f in names if frappe.db.has_column(vt, f)]
            if not live:
                continue
            rows = frappe.get_all(vt, filters={"name": ["in", list(vnos)]},
                                  fields=["name"] + live, limit_page_length=0)
        except Exception:
            continue
        for row in rows:
            out[(vt, row["name"])] = {f"{vt}::{f}": row.get(f) for f in live}
    return out


def _gl_descriptions(tx_rows: list[dict]) -> dict[tuple, str]:
    """The narration a human typed on the source voucher, per (type, no).

    GL Entry's own `remarks` is machine-written — "Amount SAR 172.5 to X
    Transaction…" — which is what the Particular column shows. The narration
    the accountant actually entered lives on the source document under a
    different fieldname for almost every doctype, so we look up the right one
    per type and batch the fetch. One query per voucher type, never per row.
    """
    # Preference order per doctype; the first field that exists and is
    # non-empty wins. `user_remark` is the Journal Entry's typed narration,
    # distinct from its auto-built `remark`.
    CANDIDATES = {
        "Journal Entry": ["user_remark", "remark"],
        "Payment Entry": ["remarks"],
        "Sales Invoice": ["remarks"],
        "Purchase Invoice": ["remarks"],
        "Purchase Receipt": ["remarks"],
        "Delivery Note": ["remarks"],
        "Stock Entry": ["remarks"],
        "Expense Claim": ["remark"],
    }
    by_type: dict[str, set] = {}
    for r in tx_rows:
        vt, vno = r.get("voucher_type"), r.get("voucher_no")
        if vt and vno:
            by_type.setdefault(vt, set()).add(vno)

    out: dict[tuple, str] = {}
    for vt, vnos in by_type.items():
        try:
            if not frappe.db.exists("DocType", vt):
                continue
            meta = frappe.get_meta(vt)
            fields = [f for f in CANDIDATES.get(vt, ["remarks", "remark", "user_remark"])
                      if meta.get_field(f)]
            if not fields:
                continue
            names = list(vnos)
            CH = 900
            for i in range(0, len(names), CH):
                chunk = names[i:i + CH]
                rows = frappe.get_all(vt, filters={"name": ["in", chunk]},
                                      fields=["name"] + fields, limit_page_length=0)
                for row in rows:
                    val = ""
                    for f in fields:
                        v = (row.get(f) or "").strip()
                        if v:
                            val = v
                            break
                    if val:
                        # Narration fields are Text/Small Text and some sites
                        # store HTML in them; the ledger cell wants plain text.
                        val = re.sub(r"<[^>]+>", " ", val)
                        val = re.sub(r"\s+", " ", val).strip()
                        out[(vt, row["name"])] = val[:500]
        except Exception:
            # A description is a nicety. Never let it take the ledger down.
            continue
    return out


def _gl_regroup_by_party(blocks: list[dict], base_where: str, params: dict,
                         from_date: str, opening_cond: str | None = "g.posting_date < %(fd)s") -> list[dict]:
    """Re-bucket the ledger by party instead of by account.

    Filtering by a supplier and then reading a block headed "Creditors" tells
    you nothing you didn't already type. When a party filter is active the
    party is the subject of the report, so it becomes the block heading and
    the account moves into the rows.

    Running balances and sub-totals are recomputed per party — carrying the
    per-account running balance across would be meaningless in the new order.
    """
    opening: dict[str, float] = {}
    try:
        # v3.8.6 — the same opening rule as the account ledger (None = no opening)
        op_rows = [] if not opening_cond else frappe.db.sql(
            f"""SELECT g.party_type AS party_type, g.party AS party,
                       SUM(g.debit - g.credit) AS bal
                FROM `tabGL Entry` g
                WHERE {base_where} AND {opening_cond}
                  AND g.party IS NOT NULL AND g.party != ''
                GROUP BY g.party_type, g.party""",
            {**params, "fd": from_date}, as_dict=True,
        )
        for r in op_rows:
            opening[r["party"] or ""] = float(r["bal"] or 0.0)
    except Exception:
        # v3.9.9 — a party ledger without its opening balances would print wrong
        # running balances that look right: fail the ledger instead
        frappe.log_error(title="Insight ledger: party openings failed")
        raise

    buckets: dict[str, list] = {}
    for b in blocks:
        for tx in b.get("transactions", []):
            # Entries with no party (the bank leg of a payment, say) would
            # otherwise vanish; they group under an explicit bucket instead.
            key = tx.get("party") or ""
            buckets.setdefault(key, []).append(tx)

    out: list[dict] = []
    for party, txns in buckets.items():
        txns.sort(key=lambda r: (str(r.get("posting_date") or ""), str(r.get("voucher_no") or "")))
        running = opening.get(party, 0.0)
        deb = cred = 0.0
        for tx in txns:
            d = float(tx.get("debit") or 0.0)
            c = float(tx.get("credit") or 0.0)
            running += d - c
            deb += d
            cred += c
            tx["balance_raw"] = running
        ptype = next((t.get("party_type") for t in txns if t.get("party_type")), "")
        out.append({
            "account": party or _("Without party"),
            "account_number": "",
            "account_name": party or _("Without party"),
            "party": party,
            "party_type": ptype,
            "group_kind": "party",
            "root_type": "",
            "opening_raw": opening.get(party, 0.0),
            "transactions": txns,
            "sub_total": {"debit": deb, "credit": cred},
            "closing_raw": running,
        })
    out.sort(key=lambda b: (b["account"] == _("Without party"), b["account"]))
    return out



@insight_api()
def party_control_accounts(company=None, party_type="Supplier"):
    """The receivable/payable control accounts a party ledger should span.

    A Supplier Ledger shouldn't make the user hunt for "Creditors" in the
    account tree — the account set is implied by the party type. Returns leaf
    accounts of the matching account_type so the ledger can preselect them,
    while leaving the picker available for sites with several control
    accounts (retention payable, related-party payable, and so on).
    """
    _require_read()
    atype = "Receivable" if str(party_type or "").strip().lower() == "customer" else "Payable"
    company = company or frappe.defaults.get_user_default("Company") \
        or frappe.defaults.get_global_default("company") or None
    filters = {"account_type": atype, "is_group": 0}
    if company:
        filters["company"] = company
    try:
        rows = frappe.get_all("Account", filters=filters,
                              fields=["name", "account_number", "account_name"],
                              order_by="account_number asc, account_name asc",
                              limit_page_length=0)
    except Exception:
        rows = []
    return [{"name": r["name"],
             "label": ((r.get("account_number") + " - ") if r.get("account_number") else "")
                      + (r.get("account_name") or r["name"])}
            for r in rows]


@insight_api()
def list_parties(party_type="Supplier", search=None, company=None, limit=50):
    """Type-ahead source for the party ledger's Supplier/Customer picker."""
    _require_read()
    dt = "Customer" if str(party_type or "").strip().lower() == "customer" else "Supplier"
    name_field = "customer_name" if dt == "Customer" else "supplier_name"
    filters = {}
    if search:
        filters["name"] = ["like", f"%{search}%"]
    try:
        rows = frappe.get_all(dt, filters=filters, fields=["name", name_field],
                              order_by=f"{name_field} asc",
                              limit_page_length=min(int(limit or 50), 200))
    except Exception:
        return []
    return [{"name": r["name"], "label": r.get(name_field) or r["name"]} for r in rows]



def _present(res, company, currency, as_of, keys):
    """v3.9.13 — the report in the chosen presentation currency (see utils.presentation)."""
    from neotec_insight.neotec_insight.utils.presentation import apply
    return apply(res, company, currency, as_of, keys)


@insight_api()
def general_ledger(
    company=None,
    accounts=None,
    from_date=None,
    to_date=None,
    cost_center=None,
    project=None,
    department=None,
    branch=None,
    supplier=None,
    customer=None,
    show_without_transactions=0,
    show_zero_closing=0,
    show_only_opening=0,
    split_by_against=1,
    report=None,
    limit=0,
    group_by=None,
    with_description=0,
    exclude_voucher_types=None,
    exclude_vouchers=None,
    doc_fields=None,
    # v3.8.6 — ERPNext's General Ledger options
    finance_book=None,
    include_default_book_entries=1,
    show_opening_entries=0,
    disable_opening_balance_calculation=0,
    show_cancelled_entries=0,
    ignore_err=0,
    ignore_cr_dr_notes=0,
    voucher_no=None,
    against_voucher_no=None,
    presentation_currency=None,         # v3.9.13 — any currency, at the to-date rate
):
    """ERPNext-style grouped General Ledger.

    Returns one block per (leaf) account: opening balance, the transactions in
    the window with a running balance, a period sub-total, and the closing
    balance — plus a final report total. Mirrors the attached Excel layout.

    Balance sign convention matches the Excel: raw = Σ(debit − credit) from the
    opening forward; displayed as abs(raw) with a 'Dr' suffix when raw ≥ 0 and
    'Cr' when raw < 0.

    Options (all default off):
      - show_without_transactions: include accounts with no entries in the window
      - show_zero_closing: keep accounts whose closing balance is exactly 0
      - show_only_opening: include accounts that have only an opening balance

    ERPNext's options (v3.8.6), with ERPNext's defaults:
      - finance_book / include_default_book_entries (on): entries with no book
        always count, plus the selected book, plus the company's default book
        when the option is on. Entries only in another book are left out.
      - show_opening_entries (off): entries marked "Is Opening" dated inside the
        window are part of the opening balance; on, they are listed as rows.
      - disable_opening_balance_calculation (off): on, every account opens at 0.
      - show_cancelled_entries (off): on, cancelled entries are listed too.
      - ignore_err: leave out Exchange Rate Revaluation and Exchange Gain Or
        Loss journals. ignore_cr_dr_notes: leave out system-generated Credit /
        Debit Note journals.
      - voucher_no / against_voucher_no: only that voucher.
    """
    # v3.8.4 — request values arrive as text: "0" is truthy in Python, so an
    # unticked box behaved as ticked and empty accounts were listed.
    from frappe.utils import cint as _cint
    show_without_transactions = _cint(show_without_transactions)
    show_zero_closing = _cint(show_zero_closing)
    show_only_opening = _cint(show_only_opening)
    include_default_book_entries = _cint(include_default_book_entries)
    show_opening_entries = _cint(show_opening_entries)
    disable_opening_balance_calculation = _cint(disable_opening_balance_calculation)
    show_cancelled_entries = _cint(show_cancelled_entries)
    ignore_err = _cint(ignore_err)
    ignore_cr_dr_notes = _cint(ignore_cr_dr_notes)
    split_by_against = _cint(split_by_against)
    voucher_no = (voucher_no or "").strip() if isinstance(voucher_no, str) else None
    against_voucher_no = (against_voucher_no or "").strip() if isinstance(against_voucher_no, str) else None
    _require_read()
    from neotec_insight.neotec_insight.utils import presentation as _pres
    if isinstance(accounts, str):
        try:
            accounts = json.loads(accounts)
        except Exception:
            accounts = [accounts] if accounts else []
    accounts = [a for a in (accounts or []) if a]
    def _named(v):
        if isinstance(v, str):
            try:
                v = json.loads(v) if v.strip().startswith("[") else [v]
            except Exception:
                v = [v]
        return [x for x in (v or []) if x]
    if not accounts and (_named(customer) or _named(supplier)):
        # v3.4.1 — a party statement needs no account choice: use the company's
        # receivable (customers) / payable (suppliers) ledger accounts.
        atypes = (["Receivable"] if _named(customer) else []) + (["Payable"] if _named(supplier) else [])
        flt_ = {"account_type": ["in", atypes], "is_group": 0}
        if company:
            flt_["company"] = company
        accounts = frappe.get_all("Account", filters=flt_, pluck="name", order_by="lft asc",
                                  limit_page_length=0)
    if not accounts:
        frappe.throw("Select at least one account.")
    if not from_date or not to_date:
        frappe.throw("from_date and to_date are required.")

    eff_company = company
    if not eff_company and report:
        try:
            eff_company = _resolve_report_doc(report).company
        except Exception:
            eff_company = None

    cost_center = _normalise_dim_param(cost_center)
    project = _normalise_dim_param(project)
    department = _normalise_dim_param(department)
    branch = _normalise_dim_param(branch)

    # Expand any group accounts to their leaves (via lft/rgt), like ERPNext.
    meta_rows = frappe.get_all(
        "Account", filters={"name": ["in", accounts]},
        fields=["name", "account_number", "account_name", "root_type", "is_group", "lft", "rgt", "company"],
    )
    leaf_accounts: list[str] = []
    acc_meta: dict[str, dict] = {}
    for m in meta_rows:
        if m.get("is_group"):
            leaves = frappe.get_all(
                "Account",
                filters={"lft": [">", m["lft"]], "rgt": ["<", m["rgt"]], "is_group": 0,
                         **({"company": m["company"]} if m.get("company") else {})},
                fields=["name", "account_number", "account_name", "root_type", "company"],
            )
            for lf in leaves:
                acc_meta[lf["name"]] = lf
                leaf_accounts.append(lf["name"])
        else:
            acc_meta[m["name"]] = m
            leaf_accounts.append(m["name"])
    leaf_accounts = list(dict.fromkeys(leaf_accounts))  # de-dup
    # v3.9.11 — the ledger (screen, print, PDF, Excel) follows the chart-of-accounts
    # tree, not the order the accounts were picked in
    from neotec_insight.neotec_insight.utils.account_order import in_tree_order
    leaf_accounts = in_tree_order(leaf_accounts)
    if not leaf_accounts:
        return {"accounts": [], "report_total": {"debit": 0.0, "credit": 0.0, "balance_raw": 0.0},
                "filters": {"from_date": from_date, "to_date": to_date, "company": eff_company}}

    # ── Common WHERE fragments ───────────────────────────────────────────
    from neotec_insight.neotec_insight.utils.balance_execution import (
        _erp_finance_book_clause,
        _has_finance_books,
        _ignore_is_opening_check,
    )
    base_conds = ["g.account IN %(accs)s"]
    params: dict[str, Any] = {"accs": tuple(leaf_accounts)}
    if not show_cancelled_entries:
        base_conds.append("g.is_cancelled = 0")
    else:
        # A cancelled voucher's entries and their reversals cannot be attributed
        # to its other accounts line by line, so they are listed as posted.
        split_by_against = 0
    if eff_company:
        base_conds.append("g.company = %(company)s")
        params["company"] = eff_company
    # v3.8.6 — ERPNext's finance-book rule
    if _has_finance_books():
        base_conds.append(_erp_finance_book_clause(params, finance_book or None,
                                                   bool(include_default_book_entries)))
    if voucher_no:
        base_conds.append("g.voucher_no = %(f_voucher_no)s")
        params["f_voucher_no"] = voucher_no
    if against_voucher_no:
        base_conds.append("g.against_voucher = %(f_against_voucher)s")
        params["f_against_voucher"] = against_voucher_no
    ignored_journals = _gl_ignored_journals(eff_company, ignore_err, ignore_cr_dr_notes)
    if ignored_journals:
        base_conds.append("g.voucher_no NOT IN %(ignored_journals)s")
        params["ignored_journals"] = tuple(ignored_journals)

    def _dim(col, val):
        if val in (None, "", []):
            return
        if isinstance(val, list):
            include_blank = any(str(v).strip() == "__BLANK__" for v in val)
            vals = [v for v in val if v and str(v).strip() != "__BLANK__"]
            ors = []
            if vals:
                ph = ", ".join(f"%({col}_{i})s" for i in range(len(vals)))
                ors.append(f"g.`{col}` IN ({ph})")
                for i, v in enumerate(vals):
                    params[f"{col}_{i}"] = v
            if include_blank:
                ors.append(f"(g.`{col}` IS NULL OR g.`{col}` = '')")
            if ors:
                base_conds.append("(" + " OR ".join(ors) + ")")
        else:
            base_conds.append(f"g.`{col}` = %({col})s")
            params[col] = val

    _dim("cost_center", cost_center)
    _dim("project", project)
    _dim("department", department)
    _dim("branch", branch)

    # Party (Supplier / Customer) filter. A GL Entry's party is identified by
    # party_type + party. If both supplier and customer are given we OR the
    # two party clauses (a single entry can only be one or the other).
    supplier = _normalise_dim_param(supplier)
    customer = _normalise_dim_param(customer)
    party_ors = []
    for ptype, pval in (("Supplier", supplier), ("Customer", customer)):
        vals = pval if isinstance(pval, list) else ([pval] if pval else [])
        vals = [v for v in vals if v]
        if vals:
            ph = ", ".join(f"%(p_{ptype}_{i})s" for i in range(len(vals)))
            party_ors.append(f"(g.party_type = %(pt_{ptype})s AND g.party IN ({ph}))")
            params[f"pt_{ptype}"] = ptype
            for i, v in enumerate(vals):
                params[f"p_{ptype}_{i}"] = v
    if party_ors:
        base_conds.append("(" + " OR ".join(party_ors) + ")")

    # ── Exclusions (v2.74.0) — by voucher type, or by individual voucher.
    #
    # Applied to the OPENING balance as well as the window, deliberately. An
    # exclusion that only hit the window would leave closing = a real opening
    # plus a filtered movement, which is a figure that describes nothing. Both
    # ends filtered gives a coherent "as if these documents did not exist"
    # ledger that foots against itself.
    #
    # It does NOT foot against the account's true balance any more, and it
    # cannot — that is inherent to excluding documents, not a defect. The
    # response flags it so the screen and every export can say so.
    ex_types = _normalise_dim_param(exclude_voucher_types) or []
    ex_vouchers = _normalise_dim_param(exclude_vouchers) or []
    # Kept before the exclusions are appended: the picker must offer every type
    # the window CONTAINS, not every type that survived filtering. Reading the
    # list off the filtered rows would make an exclusion irreversible — the type
    # you just hid would disappear from the control that hid it.
    where_before_exclusions = " AND ".join(base_conds)

    if ex_types:
        ph = ", ".join(f"%(xvt_{i})s" for i in range(len(ex_types)))
        base_conds.append(f"g.voucher_type NOT IN ({ph})")
        for i, v in enumerate(ex_types):
            params[f"xvt_{i}"] = v
    if ex_vouchers:
        ph = ", ".join(f"%(xvn_{i})s" for i in range(len(ex_vouchers)))
        base_conds.append(f"g.voucher_no NOT IN ({ph})")
        for i, v in enumerate(ex_vouchers):
            params[f"xvn_{i}"] = v

    base_where = " AND ".join(base_conds)

    # ── Opening balances (everything strictly before from_date) ──────────
    # v3.8.6 — as ERPNext: entries marked "Is Opening" dated inside the window
    # belong to the opening balance unless "Show Opening Entries" lists them as
    # rows (Accounts Settings → "Ignore Is Opening check for reporting" makes
    # them ordinary entries). With the opening calculation disabled every
    # account opens at zero and every entry in the window is listed.
    opening_by_flag = (not show_opening_entries and not disable_opening_balance_calculation
                       and not _ignore_is_opening_check())
    if opening_by_flag:
        opening_cond = "(g.posting_date < %(fd)s OR (g.is_opening = 'Yes' AND g.posting_date <= %(td)s))"
        window_cond = "g.posting_date BETWEEN %(fd)s AND %(td)s AND IFNULL(g.is_opening, 'No') != 'Yes'"
    else:
        opening_cond = "g.posting_date < %(fd)s"
        window_cond = "g.posting_date BETWEEN %(fd)s AND %(td)s"
    opening: dict[str, float] = {a: 0.0 for a in leaf_accounts}
    op_rows = [] if disable_opening_balance_calculation else frappe.db.sql(
        f"""SELECT g.account AS account, SUM(g.debit - g.credit) AS bal
            FROM `tabGL Entry` g
            WHERE {base_where} AND {opening_cond}
            GROUP BY g.account""",
        {**params, "fd": from_date, "td": to_date}, as_dict=True,
    )
    for r in op_rows:
        opening[r["account"]] = float(r["bal"] or 0.0)

    # ── In-window transactions ───────────────────────────────────────────
    has_dept = frappe.db.has_column("GL Entry", "department")
    dept_sel = ", g.department AS department" if has_dept else ""
    tx_rows = frappe.db.sql(
        f"""SELECT g.account AS account, g.posting_date AS posting_date,
                   g.voucher_type AS voucher_type, g.voucher_no AS voucher_no,
                   g.against AS against, g.party_type AS party_type, g.party AS party,
                   g.cost_center AS cost_center, g.project AS project,
                   g.debit AS debit, g.credit AS credit, g.remarks AS remarks{dept_sel},
                   g.against_voucher_type AS against_voucher_type, g.against_voucher AS against_voucher,
                   g.finance_book AS finance_book, g.is_opening AS is_opening,
                   g.is_cancelled AS is_cancelled,
                   g.account_currency AS account_currency,
                   g.debit_in_account_currency AS debit_in_account_currency,
                   g.credit_in_account_currency AS credit_in_account_currency
            FROM `tabGL Entry` g
            WHERE {base_where} AND {window_cond}
            ORDER BY g.account ASC, g.posting_date ASC, g.creation ASC""",
        {**params, "fd": from_date, "td": to_date}, as_dict=True,
    )
    tx_by_account: dict[str, list] = {}
    for r in tx_rows:
        tx_by_account.setdefault(r["account"], []).append(r)

    # ── Contra legs: for each voucher, the OTHER accounts it touched, so we
    # can list each affected account on its own row (invoice-wise) instead of
    # cramming them into one "against" cell. (v1.9.65 feature add.)
    contra_map: dict[tuple, list] = {}
    if split_by_against:
        vno_list = list({r["voucher_no"] for r in tx_rows if r.get("voucher_no")})
        leaf_set = set(leaf_accounts)
        leg_rows: list[dict] = []
        CH = 900
        for i in range(0, len(vno_list), CH):
            chunk = vno_list[i:i + CH]
            ph = ", ".join(["%s"] * len(chunk))
            args: list = list(chunk)
            comp_clause = ""
            if eff_company:
                comp_clause = " AND company = %s"
                args.append(eff_company)
            leg_rows += frappe.db.sql(
                f"""SELECT voucher_type, voucher_no, account, party, debit, credit
                    FROM `tabGL Entry`
                    WHERE is_cancelled = 0 AND voucher_no IN ({ph}){comp_clause}
                    ORDER BY creation ASC""",
                tuple(args), as_dict=True,
            )
        # account display names for contra accounts
        contra_accts = list({l["account"] for l in leg_rows if l["account"] not in leaf_set})
        name_map = {}
        if contra_accts:
            for a in frappe.get_all("Account", filters={"name": ["in", contra_accts]},
                                    fields=["name", "account_number", "account_name"]):
                name_map[a["name"]] = a
        for l in leg_rows:
            if l["account"] in leaf_set:
                continue
            key = (l["voucher_type"] or "", l["voucher_no"] or "")
            am = name_map.get(l["account"], {})
            num = am.get("account_number")
            disp = (f"{num} - {am.get('account_name')}" if num else (am.get("account_name") or l["account"]))
            contra_map.setdefault(key, []).append({
                "account": l["account"], "display": disp, "party": l.get("party") or "",
                "debit": float(l.get("debit") or 0.0), "credit": float(l.get("credit") or 0.0),
            })

    # ── Assemble per-account blocks ──────────────────────────────────────
    blocks = []
    tot_debit = tot_credit = 0.0
    for acc in leaf_accounts:
        m = acc_meta.get(acc, {})
        op = opening.get(acc, 0.0)
        txns = tx_by_account.get(acc, [])
        running = op
        per_debit = per_credit = 0.0
        out_txns = []
        for tr in txns:
            d = float(tr.get("debit") or 0.0)
            c = float(tr.get("credit") or 0.0)
            vt = tr.get("voucher_type") or ""
            vno = tr.get("voucher_no") or ""
            # v2.56.0 — the row carries its own account. When the ledger is
            # grouped by party the account is no longer implied by the block
            # heading, so it has to travel with the transaction.
            am = acc_meta.get(acc, {})
            common = {
                "posting_date": str(tr.get("posting_date") or ""),
                "voucher_type": vt,
                "voucher_no": vno,
                "account": acc,
                "account_label": (f"{am.get('account_number')} - " if am.get("account_number") else "")
                                 + (am.get("account_name") or acc),
                "party": tr.get("party") or "",
                "party_type": tr.get("party_type") or "",
                "cost_center": tr.get("cost_center") or "",
                "project": tr.get("project") or "",
                "department": tr.get("department") or "",
                "remarks": tr.get("remarks") or "",
                "description": "",
                # v3.4.1 — the rest of the GL Entry fields, for statements and pickers
                "against": tr.get("against") or "",
                "against_voucher_type": tr.get("against_voucher_type") or "",
                "against_voucher": tr.get("against_voucher") or "",
                "finance_book": tr.get("finance_book") or "",
                "is_opening": tr.get("is_opening") or "",
                "is_cancelled": 1 if tr.get("is_cancelled") else 0,
                "account_currency": tr.get("account_currency") or "",
                "debit_in_account_currency": flt(tr.get("debit_in_account_currency")),
                "credit_in_account_currency": flt(tr.get("credit_in_account_currency")),
            }
            legs = contra_map.get((vt, vno), []) if split_by_against else []
            if legs:
                # Split this voucher into one row per other account. The portion
                # attributable to each contra leg = (its credit − its debit),
                # which maps to this account's movement; portions sum to d − c
                # for a balanced voucher, so the running balance stays exact.
                emitted = 0.0
                for leg in legs:
                    portion = leg["credit"] - leg["debit"]
                    rdeb = portion if portion > 0 else 0.0
                    rcred = -portion if portion < 0 else 0.0
                    running += rdeb - rcred
                    per_debit += rdeb
                    per_credit += rcred
                    emitted += rdeb - rcred
                    out_txns.append({
                        **common,
                        "against": leg["display"],
                        "contra_party": leg["party"],
                        "debit": rdeb, "credit": rcred,
                        "balance_raw": running,
                    })
                # Residual guard: if legs didn't balance to the bank movement
                # (e.g. multi-bank voucher), add a correcting line so totals tie.
                resid = (d - c) - emitted
                if abs(resid) >= 0.005:
                    rdeb = resid if resid > 0 else 0.0
                    rcred = -resid if resid < 0 else 0.0
                    running += rdeb - rcred
                    per_debit += rdeb
                    per_credit += rcred
                    out_txns.append({
                        **common, "against": tr.get("against") or "",
                        "debit": rdeb, "credit": rcred, "balance_raw": running,
                    })
            else:
                running += d - c
                per_debit += d
                per_credit += c
                out_txns.append({
                    **common,
                    "against": tr.get("against") or "",
                    "debit": d, "credit": c,
                    "balance_raw": running,
                })
        closing = op + (per_debit - per_credit)

        # Visibility rules.
        has_txn = len(out_txns) > 0
        if not has_txn:
            if op != 0.0:
                if not (show_without_transactions or show_only_opening):
                    continue
            else:
                if not show_without_transactions:
                    continue
        if show_only_opening and has_txn:
            # show_only_opening narrows to opening-only accounts when set alone,
            # but we still honour accounts WITH transactions unless the user also
            # cleared the default set. Keep transactional accounts visible.
            pass
        if abs(closing) < 0.005 and not show_zero_closing:
            # hide zero-closing accounts unless explicitly requested
            if not (show_only_opening and op != 0.0 and not has_txn):
                continue

        blocks.append({
            "account": acc,
            "account_number": m.get("account_number") or "",
            "account_name": m.get("account_name") or acc,
            "root_type": m.get("root_type") or "",
            "opening_raw": op,
            "transactions": out_txns,
            "sub_total": {"debit": per_debit, "credit": per_credit},
            "closing_raw": closing,
        })
        tot_debit += per_debit
        tot_credit += per_credit

    # ── Description (v2.56.0) — opt-in, because it costs one query per
    # voucher type and most runs don't display the column.
    if int(with_description or 0):
        desc = _gl_descriptions(tx_rows)
        if desc:
            for b in blocks:
                for tx in b["transactions"]:
                    tx["description"] = desc.get((tx.get("voucher_type"), tx.get("voucher_no")), "")

    # ── Source-document fields (v2.74.0) — the same batching, generalised.
    # Values land in tx["doc"] under "Doctype::fieldname" keys so two doctypes
    # can contribute a field of the same name without colliding.
    want = doc_fields
    if isinstance(want, str):
        try:
            want = json.loads(want)
        except Exception:
            want = None
    if isinstance(want, dict) and want:
        docmap = _gl_doc_fields(tx_rows, want)
        for b in blocks:
            for tx in b["transactions"]:
                tx["doc"] = docmap.get((tx.get("voucher_type"), tx.get("voucher_no")), {})

    # ── Grouping (v2.56.0). 'party' is the default when a supplier or
    # customer filter is active — that filter says the party is the subject
    # of the report, so it heads the block and the account moves into the
    # rows. 'account' forces the classic layout back.
    # v2.57.0 — grouping is explicit. An earlier build flipped to party
    # grouping automatically whenever a party filter was present, which
    # silently changed the behaviour of the existing General Ledger. The
    # Supplier and Customer ledgers ask for party grouping by name; the
    # account-grouped ledger is left exactly as it was.
    has_party_filter = bool(party_ors)
    gb = (group_by or "").strip().lower()
    if gb not in ("account", "party"):
        gb = "account"
    if gb == "party":
        blocks = _gl_regroup_by_party(
            blocks, base_where, {**params, "td": to_date}, from_date,
            opening_cond=None if disable_opening_balance_calculation else opening_cond)

    _res = {
        "accounts": blocks,
        "report_total": {
            "debit": tot_debit, "credit": tot_credit,
            "balance_raw": sum(b["closing_raw"] for b in blocks),
        },
        "filters": {
            "from_date": from_date, "to_date": to_date, "company": eff_company,
            "account_count": len(blocks),
            "group_by": gb,
            "has_party_filter": 1 if has_party_filter else 0,
            # What the user excluded, echoed back so every export can print it.
            # A ledger with documents removed must say so on its face — a
            # printed statement that silently omits credit notes is the kind of
            # artefact that gets handed to an auditor and misread.
            "excluded_voucher_types": ex_types,
            "excluded_vouchers": ex_vouchers,
            "is_filtered": 1 if (ex_types or ex_vouchers or ignored_journals or voucher_no
                                 or against_voucher_no) else 0,
            # v3.8.6 — ERPNext's options, echoed back for the screen and exports
            "finance_book": finance_book or "",
            "include_default_book_entries": include_default_book_entries,
            "show_opening_entries": show_opening_entries,
            "disable_opening_balance_calculation": disable_opening_balance_calculation,
            "show_cancelled_entries": show_cancelled_entries,
            "ignore_err": ignore_err, "ignore_cr_dr_notes": ignore_cr_dr_notes,
            "voucher_no": voucher_no or "", "against_voucher_no": against_voucher_no or "",
            "ignored_journal_count": len(ignored_journals),
            # Voucher types actually present in the window, so the exclusion
            # picker offers what this ledger contains rather than a generic list.
            "voucher_types": _gl_voucher_types(where_before_exclusions, params, from_date, to_date),
        },
    }
    return _present(_res, eff_company, presentation_currency, to_date, _pres.GL_KEYS)


def _gl_sums_per_account_month(
    *,
    company: str | None,
    fiscal_year: int,
    months: list[int],
    cost_center: str | list | None,
    project: str | list | None,
    accounts: list[str],
    department: str | list | None = None,
    branch: str | list | None = None,
    row_scope: dict | None = None,
    period_mode: str = "fiscal_year",
    period_from_date: str | None = None,
    period_to_date: str | None = None,
    fy_start_month_override: int | None = None,
) -> dict[str, dict[int, float]]:
    """SUM(credit - debit) per (account, month) for one fiscal year.

    Returns {account_name: {month_int: amount}}. month_int is 0-indexed
    (0=Jan, 11=Dec) to match the rest of the codebase.

    `row_scope` (v1.9.10) is the source row's dimension scope
    {"dimension_type","dimension_values"}. It MUST be applied here so the
    drilldown reconciles with the parent row total — the main engine's
    _fetch_monthly_for_accounts applies the same scope, and a drilldown that
    ignored it would show unscoped (whole-company) account figures that don't
    sum to the scoped parent.

    v1.9.58 — native dim params accept lists (multi-select) and expand to
    IN(...) clauses. Scalar fallback preserved for backward compat.
    """
    if not accounts:
        return {}
    # v1.9.67 — use the SAME date resolver as the main engine so the drill
    # reconciles with the parent row in EVERY period mode (fiscal_year AND
    # date_range). Previously this hardcoded YEAR(posting_date)=fiscal_year +
    # a month window, which ignored date_range entirely — making expanded
    # account values span the wrong period and exceed their own parent total.
    from neotec_insight.neotec_insight.utils.fiscal_year import resolve_date_bounds
    _ds, _de = resolve_date_bounds(
        company, fiscal_year, min(months), max(months),
        fy_start_month_override=fy_start_month_override,
        period_mode=period_mode,
        period_from_date=period_from_date,
        period_to_date=period_to_date,
    )
    placeholders = ", ".join(f"%(a{i})s" for i in range(len(accounts)))
    conds = [
        "g.is_cancelled = 0",
        f"g.account IN ({placeholders})",
        "g.posting_date BETWEEN %(ds)s AND %(de)s",
        # v2.43.1 — closed years: drill accounts are P&L accounts; exclude
        # the Period Closing Voucher reversal so prior-year columns survive.
        "g.voucher_type != 'Period Closing Voucher'",
    ]
    params: dict[str, Any] = {"ds": _ds, "de": _de}
    for i, a in enumerate(accounts):
        params[f"a{i}"] = a
    if company:
        conds.append("g.company = %(company)s")
        params["company"] = company

    # v1.9.58 — native dim filters: scalar or list. Apply in one helper.
    def _apply_native(col: str, val) -> None:
        if val is None or val == "" or val == []:
            return
        if isinstance(val, list):
            include_blank = any(str(v).strip() == "__BLANK__" for v in val)
            vals = [v for v in val if v and str(v).strip() != "__BLANK__"]
            ors = []
            if vals:
                ph = ", ".join(f"%({col}_{i})s" for i in range(len(vals)))
                ors.append(f"g.`{col}` IN ({ph})")
                for i, v in enumerate(vals):
                    params[f"{col}_{i}"] = v
            if include_blank:
                ors.append(f"(g.`{col}` IS NULL OR g.`{col}` = '')")
            if ors:
                conds.append("(" + " OR ".join(ors) + ")")
        else:
            conds.append(f"g.`{col}` = %({col})s")
            params[col] = val
    _apply_native("cost_center", cost_center)
    _apply_native("project", project)
    _apply_native("department", department)
    _apply_native("branch", branch)

    # Row-level dimension scope — dimension IN (values). Same logic as the
    # main engine, so parent row and drilldown reconcile.
    if row_scope and isinstance(row_scope, dict):
        dim_type = (row_scope.get("dimension_type") or "").strip().lower()
        raw_vals = row_scope.get("dimension_values") or []
        include_blank = any(str(v).strip() == "__BLANK__" for v in raw_vals)
        dim_values = [v for v in raw_vals if v and str(v).strip() != "__BLANK__"]
        if dim_type and (dim_values or include_blank):
            col = {
                "department": "department",
                "cost center": "cost_center",
                "cost_center": "cost_center",
                "project": "project",
            }.get(dim_type, dim_type.replace(" ", "_"))
            try:
                gl_cols = set(frappe.db.get_table_columns("GL Entry"))
            except Exception:
                gl_cols = set()
            if col in gl_cols:
                ors = []
                if dim_values:
                    vph = ", ".join(f"%(sv{i})s" for i in range(len(dim_values)))
                    ors.append(f"g.`{col}` IN ({vph})")
                    for i, v in enumerate(dim_values):
                        params[f"sv{i}"] = v
                if include_blank:
                    ors.append(f"(g.`{col}` IS NULL OR g.`{col}` = '')")
                if ors:
                    conds.append("(" + " OR ".join(ors) + ")")

    sql = f"""
        SELECT g.account AS account,
               MONTH(g.posting_date) AS month_1based,
               SUM(g.credit - g.debit) AS amount
        FROM `tabGL Entry` g
        WHERE {' AND '.join(conds)}
        GROUP BY g.account, MONTH(g.posting_date)
    """
    rows = frappe.db.sql(sql, params, as_dict=True)
    out: dict[str, dict[int, float]] = {}
    for r in rows:
        acc = r["account"]
        m = int(r["month_1based"]) - 1
        out.setdefault(acc, {})[m] = float(r["amount"] or 0.0)
    return out


@insight_api()
def run_report(
    report: str,
    fiscal_year: int,
    month_from: int = 0,
    month_to: int = 11,
    segment: str = "total",
    cost_center: str | list | None = None,
    project: str | list | None = None,
    department: str | list | None = None,
    branch: str | list | None = None,
    prior_years: int = 1,
    comparison_mode: str = "vs_budget",
    granularity: str = "month_quarter",
    compare_to_book: str | None = None,
    sel_from=None,
    sel_to=None,
    use_cache: int = 1,
    dimension_filters: dict | str | None = None,
    fy_start_month_override: int | None = None,
    # v1.9.65 — period mode and date-range bounds.
    period_mode: str = "fiscal_year",
    period_from_date: str | None = None,
    period_to_date: str | None = None,
    alloc_multi: str | None = None,   # v3.8.3 — allocation with several cost centres (read in execution)
    presentation_currency: str | None = None,   # v3.9.13 — any currency, at the period-end rate
) -> dict:
    _require_read()
    from neotec_insight.neotec_insight.utils.periods import build_period_groups

    doc = _resolve_report_doc(report)
    fy = cint(fiscal_year)
    mf = max(0, min(cint(month_from), 11))
    mt = max(mf, min(cint(month_to), 11))
    py = max(0, min(cint(prior_years), 5))
    # v1.9.52 — sanitise custom-dimension filters. Whitelist-only; anything
    # not on the configured set is silently dropped before SQL.
    dim_filters_safe = _sanitise_dimension_filters(dimension_filters)
    # v1.9.58 — normalise native dim params. Frontend sends arrays (multi-
    # select) or scalars (legacy/integration); either works.
    cost_center = _normalise_dim_param(cost_center)
    project = _normalise_dim_param(project)
    department = _normalise_dim_param(department)
    branch = _normalise_dim_param(branch)

    # v1.9.60 — validate the reporting-calendar override. Frontend sends
    # this when the user has picked "Group: Apr-Mar" (or similar) to view
    # the company's books through a different fiscal calendar without
    # changing Company.year_start_date. Accept ints 1-12; coerce anything
    # invalid back to None so the company's configured calendar prevails.
    fy_override = None
    if fy_start_month_override is not None:
        try:
            _m = int(fy_start_month_override)
            if 1 <= _m <= 12:
                fy_override = _m
        except (TypeError, ValueError):
            pass

    # v1.9.65 — validate period_mode. Two values: 'fiscal_year' (default,
    # preserves all prior behavior) or 'date_range'. When in date_range
    # mode, period_from_date + period_to_date take over and the FY-based
    # bounds are ignored. Invalid mode silently coerced back to fiscal_year.
    pm = period_mode if period_mode in ("fiscal_year", "date_range") else "fiscal_year"
    pfd = period_from_date if pm == "date_range" else None
    ptd = period_to_date if pm == "date_range" else None

    # v3.9.13 — presentation currency: one rate, at the end of the period shown
    from neotec_insight.neotec_insight.utils.presentation import presentation as _presentation
    if pm == "date_range" and ptd:
        _pres_end = ptd
    else:
        from neotec_insight.neotec_insight.utils.fiscal_year import fy_month_range_to_date_range
        _pres_end = fy_month_range_to_date_range(doc.company, fy, mf, mt,
                                                 fy_start_month_override=fy_override)[1]
    _pres_info = _presentation(doc.company, presentation_currency, _pres_end)
    _rate = 1.0 if _pres_info["rate_missing"] else float(_pres_info["conversion_rate"])

    cache_key = _execution_cache_key(
        report_name=doc.name,
        user=frappe.session.user,
        fiscal_year=fy,
        month_from=mf,
        month_to=mt,
        segment=segment,
        cost_center=sorted(cost_center) if cost_center else cost_center,
        project=sorted(project) if project else project,
        department=sorted(department) if department else department,
        branch=sorted(branch) if branch else branch,
        prior_years=py,
        comparison_mode=comparison_mode,
        granularity=granularity,
        sel_from=sel_from,
        sel_to=sel_to,
        compare_to_book=compare_to_book,
        dimension_filters=dim_filters_safe,
        # v1.9.60 — override must be part of the cache key so the same
        # (report, fy, dim filters) computed for "local Jan-Dec" doesn't
        # collide with the "group Apr-Mar" view of the same span.
        fy_override=fy_override,
        # v1.9.65 — period mode + dates also part of the key so date-
        # range runs don't collide with FY runs for the same span.
        period_mode=pm,
        period_from_date=pfd,
        period_to_date=ptd,
        presentation=[_pres_info["presentation_currency"], _rate],
    )
    if cint(use_cache):
        cached = frappe.cache().get_value(cache_key)
        if isinstance(cached, dict):
            cached["cache_hit"] = True
            return cached

    started = time.perf_counter()
    flag_to_accounts = load_flag_to_accounts(doc.name)
    definition = json.loads(doc.definition_json or "{}")

    current = execute_report(
        report_def=definition,
        fiscal_year=fy,
        month_from=mf,
        month_to=mt,
        segment=segment,
        cost_center=cost_center,
        project=project,
        department=department,
        branch=branch,
        company=doc.company,
        flag_to_accounts=flag_to_accounts,
        dimension_filters=dim_filters_safe,
        fy_start_month_override=fy_override,
        period_mode=pm,
        period_from_date=pfd,
        period_to_date=ptd,
        conversion_rate=_rate,
    )

    priors = []
    # v1.9.65 — prior years only make sense in fiscal_year mode. In
    # date_range mode the concept of "prior year" doesn't have a clean
    # mapping (which year does "prior" mean when the range is Mar-May?).
    # Skip prior-year computation entirely in date_range mode; the
    # response just has the current span and no comparatives.
    if pm == "fiscal_year":
        for offset in range(1, py + 1):
            pry = fy - offset
            # v2.42.2 — the error message Noor asked for: resolve and RETURN
            # the exact date window each prior year queried, and log loudly if
            # a prior computes empty while the current year has data.
            try:
                from neotec_insight.neotec_insight.utils.fiscal_year import fy_month_range_to_date_range
                _pds, _pde = fy_month_range_to_date_range(doc.company, pry, mf, mt,
                                                          fy_start_month_override=fy_override)
                _pdbg = {"from": str(_pds), "to": str(_pde)}
            except Exception as _e:
                _pdbg = {"error": str(_e)}
                frappe.log_error(frappe.get_traceback(),
                                 f"Insight priors: date resolution failed fy={pry}")
            priors.append(
                {
                    "fiscal_year": pry,
                    "debug": _pdbg,
                    "rows": execute_report(
                        report_def=definition,
                        fiscal_year=pry,
                        month_from=mf,
                        month_to=mt,
                        segment=segment,
                        cost_center=cost_center,
                        project=project,
                        department=department,
                        branch=branch,
                        company=doc.company,
                        flag_to_accounts=flag_to_accounts,
                        dimension_filters=dim_filters_safe,
                        fy_start_month_override=fy_override,
                        conversion_rate=_rate,
                    )["rows"],
                }
            )
        for pr in priors:
            try:
                tot = 0.0
                for r in pr.get("rows") or []:
                    for v in (r.get("monthly") or {}).values():
                        tot += abs(float(v or 0))
                pr["debug"]["rows_abs_sum"] = round(tot, 2)
                if tot < 1:
                    frappe.log_error(
                        f"prior fy={pr['fiscal_year']} dates={pr['debug']} mf={mf} mt={mt} "
                        f"segment={segment} company={doc.company} override={fy_override}",
                        "Insight priors: EMPTY prior-year result")
            except Exception:
                pass

    # v1.9.66 — date-range comparative: compute ONE prior period that is the
    # SAME span shifted back exactly one year (e.g. 01-Apr-2025→31-Mar-2026
    # compares to 01-Apr-2024→31-Mar-2025). Only when the caller asked for at
    # least one prior year. This is purely additive — fiscal_year mode is
    # untouched above.
    elif pm == "date_range" and pfd and ptd and py >= 1:
        from frappe.utils import add_to_date, getdate
        try:
            ppfd = str(add_to_date(getdate(pfd), years=-1))
            pptd = str(add_to_date(getdate(ptd), years=-1))
            priors.append(
                {
                    "fiscal_year": getdate(ppfd).year,
                    "period_from_date": ppfd,
                    "period_to_date": pptd,
                    "rows": execute_report(
                        report_def=definition,
                        fiscal_year=getdate(ppfd).year,
                        month_from=mf,
                        month_to=mt,
                        segment=segment,
                        cost_center=cost_center,
                        project=project,
                        department=department,
                        branch=branch,
                        company=doc.company,
                        flag_to_accounts=flag_to_accounts,
                        dimension_filters=dim_filters_safe,
                        fy_start_month_override=fy_override,
                        period_mode="date_range",
                        period_from_date=ppfd,
                        period_to_date=pptd,
                        conversion_rate=_rate,
                    )["rows"],
                }
            )
        except Exception:
            frappe.log_error(frappe.get_traceback(), "Neotec Insight · date-range prior")

    budget = None
    if comparison_mode == "vs_budget" and pm == "fiscal_year":
        budget = _load_budget(
            report=doc.name,
            fiscal_year=fy,
            month_from=mf,
            month_to=mt,
            book_slug=compare_to_book,
            cost_center=cost_center,
            project=project,
            department=department,
            branch=branch,
            rows=definition.get("rows", []),
            prior_year_rows=priors[0]["rows"] if priors else None,
            company=doc.company,
            fy_start_month_override=fy_override,
            conversion_rate=_rate,
        )

    # v1.9.59/v1.9.60 — pass company AND optional override so month labels
    # honour either the company's configured FY (default) or the
    # group-reporting override calendar when active.
    period_groups = build_period_groups(mf, mt, granularity, company=doc.company, fy_start_month_override=fy_override, sel_from=cint(sel_from) if sel_from is not None and str(sel_from) != '' else None, sel_to=cint(sel_to) if sel_to is not None and str(sel_to) != '' else None)

    # v1.9.59 — surface FY orientation so the frontend can label tabular
    # columns in the company's fiscal-year order (Apr-Mar for India,
    # Jan-Dec for KSA, etc.) and display the canonical FY label.
    # v1.9.60 — when override is active, surface that orientation instead
    # of the company's configured one so the UI reflects what was rendered.
    from neotec_insight.neotec_insight.utils.fiscal_year import (
        get_company_fy_start_month, format_fy_label,
    )
    _fy_start_month = get_company_fy_start_month(doc.company, override=fy_override)
    _fy_label = format_fy_label(doc.company, fy, fy_start_month_override=fy_override)

    payload = {
        "report": {"name": doc.name, "report_name": doc.report_name, "slug": doc.slug},
        "filters": {
            "fiscal_year": fy,
            "month_from": mf,
            "month_to": mt,
            "segment": segment,
            "company": doc.company or None,
            "cost_center": cost_center,
            "project": project,
            "department": department,
            "branch": branch,
            "dimension_filters": dim_filters_safe,
            "prior_years": py,
            "comparison_mode": comparison_mode,
            "granularity": period_groups["granularity"],
            "sel_from": cint(sel_from) if sel_from is not None and str(sel_from) != "" else None,
            "sel_to": cint(sel_to) if sel_to is not None and str(sel_to) != "" else None,
            "compare_to_book": compare_to_book,
            "compare_to_book_resolved": (budget or {}).get("book") if budget else None,
            "fy_start_month": _fy_start_month,    # effective FY start month (override or company config)
            "fy_label": _fy_label,                # "FY 2025" or "FY 2024-25", reflects effective calendar
            # v1.9.60 — surface the override so the frontend can render
            # the calendar-mode toggle in its active state on subsequent
            # page loads. None = local calendar (company config).
            "fy_start_month_override": fy_override,
            # v1.9.65 — period mode echo so the frontend can render its
            # active selector state and exports can use the right header.
            "period_mode": pm,
            "period_from_date": pfd,
            "period_to_date": ptd,
        },
        "current": current,
        "priors": priors,
        "budget": budget,
        # v2.90.0 — formulas that could not be computed (shown as 0) per row
        # and month, so a failed calculation is never read as a real zero.
        "formula_errors": {**(current.get("formula_errors") or {}),
                           **{f"budget:{k}": v for k, v in ((budget or {}).get("formula_errors") or {}).items()}},
        "presentation": _pres_info,           # v3.9.13 — currency and rate of every figure
        "binding_meta": flag_binding_meta(doc.name, flag_to_accounts, definition.get("rows", [])),
        "period_groups": period_groups["groups"],
        "performance": {"execution_ms": int((time.perf_counter() - started) * 1000), "cache_hit": False},
    }
    if cint(use_cache):
        frappe.cache().set_value(cache_key, payload, expires_in_sec=EXECUTION_CACHE_TTL_SECONDS)
    return payload


@insight_api()
def report_integrity(
    report: str,
    fiscal_year: int,
    month_from: int = 0,
    month_to: int = 11,
    period_mode: str = "fiscal_year",
    period_from_date: str | None = None,
    period_to_date: str | None = None,
    fy_start_month_override: int | None = None,
) -> dict:
    """Read-only integrity & coverage audit for a report over the chosen period.

    Surfaces unmapped active accounts (coverage gaps), double-count risk, orphan
    mappings, empty rows and accounts that auto-joined live group rows. See
    neotec_insight.utils.integrity for the finding definitions. Writes nothing.
    """
    _require_write("Insight Report Definition")
    from neotec_insight.neotec_insight.utils.integrity import analyze_report_integrity

    doc = _resolve_report_doc(report)
    fy = cint(fiscal_year)
    mf = max(0, min(cint(month_from), 11))
    mt = max(mf, min(cint(month_to), 11))
    fy_override = None
    if fy_start_month_override is not None:
        try:
            _m = int(fy_start_month_override)
            if 1 <= _m <= 12:
                fy_override = _m
        except (TypeError, ValueError):
            pass
    pm = period_mode if period_mode in ("fiscal_year", "date_range") else "fiscal_year"
    return analyze_report_integrity(
        report_name=doc.name,
        fiscal_year=fy,
        month_from=mf,
        month_to=mt,
        period_mode=pm,
        period_from_date=period_from_date if pm == "date_range" else None,
        period_to_date=period_to_date if pm == "date_range" else None,
        fy_start_month_override=fy_override,
    )


def _allocation_budget_monthly(*, rule: str, fiscal_year: int, months: list[int],
                               cost_center=None, company: str | None = None,
                               fy_start_month_override: int | None = None) -> tuple[dict, dict]:
    """Budget for one allocation row, from the rule's own entries.

    Returns (monthly, has_cell). `has_cell` is True only where a budget was
    actually entered, so a month with no budget shows blank rather than a zero —
    the same distinction the Budget Book makes between "budgeted nil" and "not
    budgeted".

    `cost_center` may be a single name, a list, or None. None means consolidated
    and sums every cost centre on the rule.

    `months` is FY-month position (0..11), the same convention every other
    row in this report uses — NOT the calendar month. `Insight Allocation
    Entry.period_month` is a real calendar date, so every entry read here
    must be converted from calendar month to FY position before it can be
    used as a key into `monthly`/`has_cell`. Skipping that conversion (as an
    earlier version of this function did) puts a calendar-January entry
    under key 1 rather than key 0 for a January-start company — FY position 1
    is February, so every entered month printed one column late on the
    statement.
    """
    from neotec_insight.neotec_insight.utils.allocation import month_end, month_start
    from neotec_insight.neotec_insight.utils.fiscal_year import fy_month_for_calendar_month

    ccs = None
    if isinstance(cost_center, str) and cost_center.strip():
        ccs = [cost_center]
    elif isinstance(cost_center, (list, tuple)) and cost_center:
        ccs = [c for c in cost_center if c]

    filters = {"rule": rule,
               "period_month": ["between", [month_start(fiscal_year, 1),
                                            month_end(fiscal_year, 12)]]}
    if ccs:
        filters["cost_center"] = ["in", ccs]

    monthly = {m: 0.0 for m in months}
    has_cell = {m: False for m in months}
    try:
        entries = frappe.get_all("Insight Allocation Entry", filters=filters,
                                 fields=["period_month", "budget_amount"],
                                 limit_page_length=0)
    except Exception:
        # A missing rule or a pre-upgrade table must not take down the whole
        # P&L — the row simply carries no budget, same as any unbudgeted line.
        return monthly, has_cell

    for e in entries:
        amt = flt(e.get("budget_amount"))
        if not amt:
            continue
        pm = e["period_month"]
        cal_month = pm.month if hasattr(pm, "month") else int(str(pm)[5:7])
        m = fy_month_for_calendar_month(company, cal_month, fy_start_month_override)
        if m in monthly:
            monthly[m] = flt(monthly[m] + amt, 2)
            has_cell[m] = True
    return monthly, has_cell


def _load_budget(
    *,
    report: str,
    fiscal_year: int,
    month_from: int,
    month_to: int,
    book_slug: str | None,
    rows: list[dict],
    prior_year_rows: list[dict] | None,
    cost_center: str | None = None,
    project: str | None = None,
    department: str | None = None,
    branch: str | None = None,
    company: str | None = None,
    fy_start_month_override: int | None = None,
    conversion_rate: float = 1.0,      # v3.9.13 — presentation currency
) -> dict:
    """Load the budget for a report by resolving a Budget Book.

    The book selection algorithm:

    1. If `book_slug` was passed, use that exact book.
    2. Otherwise infer from the dimension filters on the active run:
         cost_center → look for FY's cost_center book matching that value
         project    → same for project, department → same for department
         (nothing) → Total Company book
    3. If the resolved book is the report's Total book AND the report has a
       primary axis, sum every book on that axis instead of reading Total cells
       directly. Lets users budget per-CC and see a roll-up automatically.
    """
    months = list(range(month_from, month_to + 1))

    report_doc = frappe.get_doc("Insight Report Definition", report)
    company = company or report_doc.company
    primary_axis = (getattr(report_doc, "primary_budget_axis", None) or "none").strip()

    # Step 1/2: resolve the active book.
    active_book = _resolve_active_book(
        report=report,
        fiscal_year=fiscal_year,
        book_slug=book_slug,
        cost_center=cost_center,
        project=project,
        department=department,
    )

    # Step 3 (v2.35.1 — priority FIXED): the Total book's OWN cells always win
    # when they exist; the automatic roll-up of primary-axis books applies
    # ONLY when the Total book is empty. Previously the roll-up ran first, so
    # creating a single cost-center book silently replaced the Total budget
    # the user had entered — the "budget not refreshing" bug.
    by_row: dict[str, dict[int, float]] = {}
    budget_source = None
    if active_book and active_book.dimension_type == "total" and primary_axis != "none":
        cells = frappe.get_all(
            "Insight Budget Cell",
            filters={"book": active_book.name},
            fields=["row_key", "month", "amount"],
            limit_page_length=0,
        ) if active_book.name else []
        if cells:
            for c in cells:
                by_row.setdefault(c["row_key"], {})[int(c["month"])] = float(c["amount"] or 0.0)
            budget_source = "book"
        else:
            contributing = frappe.get_all(
                "Insight Budget Book",
                filters={
                    "report": report,
                    "fiscal_year": fiscal_year,
                    "dimension_type": primary_axis,
                },
                pluck="name",
                limit_page_length=0,
            )
            if contributing:
                cells = frappe.get_all(
                    "Insight Budget Cell",
                    filters={"book": ["in", contributing]},
                    fields=["row_key", "month", "amount"],
                    limit_page_length=0,
                )
                for c in cells:
                    m = int(c["month"])
                    by_row.setdefault(c["row_key"], {}).setdefault(m, 0.0)
                    by_row[c["row_key"]][m] += float(c["amount"] or 0.0)
                budget_source = {"rollup": primary_axis, "books": len(contributing)}
    elif active_book:
        cells = frappe.get_all(
            "Insight Budget Cell",
            filters={"book": active_book.name},
            fields=["row_key", "month", "amount"],
            limit_page_length=0,
        )
        for c in cells:
            by_row.setdefault(c["row_key"], {})[int(c["month"])] = float(c["amount"] or 0.0)
        budget_source = "book"
    # else: no book at all → by_row stays empty, all rows fall back to FY-1 × 1.10.
    if conversion_rate != 1.0:          # v3.9.13 — budget cells in the presentation currency
        by_row = {k: {m: v * conversion_rate for m, v in ms.items()} for k, ms in by_row.items()}

    # v1.9.56 — the FY-1 × 1.10 in-memory fallback is REMOVED. Every value in
    # a BUDGET column now comes from a real Insight Budget Cell document. If
    # no cell exists for a (row, month), the budget for that cell is left at
    # 0.0 — the frontend renders this as '—' (em dash), not as a number, so
    # the user can tell that no budget was entered. Admins can populate
    # cells via manual entry, the Derive action, or the Copy action.
    out_rows = []
    ctx: dict[str, dict[int, float]] = {}
    has_cell_by_key: dict[str, dict[int, bool]] = {}
    budget_errors: dict[str, dict] = {}
    from neotec_insight.neotec_insight.utils.formula import evaluate_row_formula

    for row in rows:
        key = row.get("key")
        kind = row.get("kind")
        monthly: dict[int, float] = {m: 0.0 for m in months}
        # has_cell[m] tracks whether a real budget cell exists for (row, m).
        # Source rows: True iff the (row, m) cell is stored.
        # Formula rows: True iff at least one source row contributing to
        # the formula has a cell at m. Conservative: if no source rows have
        # cells, the formula result is meaningless and we mark it empty.
        has_cell: dict[int, bool] = {m: False for m in months}

        # ── Allocation rows (v2.79.0) ───────────────────────────────────────
        # An allocation row's budget does NOT live in a Budget Book. It is
        # entered per cost centre per month on the rule itself, because that is
        # the grain the business budgets an allocation at — a single Budget Cell
        # against the P&L line could not express "27,382 to Financial & Admin
        # and nothing to the others."
        #
        # So it is read from Insight Allocation Entry and filtered to the SAME
        # cost centre the run is filtered to. Consolidated, every cost centre's
        # budget sums, which matches the actual: consolidated, the row shows the
        # whole pool spread across all of them.
        if kind == "allocation" and row.get("allocation_rule"):
            monthly, has_cell = _allocation_budget_monthly(
                rule=row["allocation_rule"], fiscal_year=fiscal_year,
                months=months, cost_center=cost_center,
                company=company, fy_start_month_override=fy_start_month_override)
            if conversion_rate != 1.0:
                monthly = {m: v * conversion_rate for m, v in monthly.items()}
            # v2.85.0 — the same visibility rule the actuals obey.
            #
            # `_load_budget` had no notion of show_when, so a row hidden on the
            # actual side still carried a budget. On a consolidated P&L that
            # printed as Actual 0 against a real Budget figure — which reads as
            # "budgeted and not spent" rather than "not applicable at this
            # level", and the % Achieved beside it was computed from it.
            from neotec_insight.neotec_insight.utils.execution import is_row_hidden
            single_cc = cost_center if isinstance(cost_center, str) and cost_center.strip() else None
            if isinstance(cost_center, (list, tuple)) and len(cost_center) == 1:
                single_cc = cost_center[0]
            if is_row_hidden(row, "allocation", single_cc):
                monthly = {m: 0.0 for m in months}
                has_cell = {m: False for m in months}
            ctx[key] = monthly
            has_cell_by_key[key] = has_cell
            out_rows.append({**row, "monthly": monthly, "has_cell": has_cell})
            continue

        if kind == "source":
            stored = by_row.get(key, {})
            for m in months:
                if m in stored:
                    monthly[m] = stored[m]
                    has_cell[m] = True
        elif kind == "formula":
            formula = row.get("formula") or "0"
            for m in months:
                sub = {k: v.get(m, 0.0) for k, v in ctx.items()}
                try:
                    monthly[m] = evaluate_row_formula(formula, sub)
                except Exception as exc:
                    # v3.9.9 — still 0 so the budget totals compute, but reported
                    # (as for actuals) instead of passing for a real zero
                    monthly[m] = 0.0
                    budget_errors.setdefault(key, {"label": "Budget: " + str(row.get("label") or key),
                                                   "formula": formula, "months": {}})
                    budget_errors[key]["months"][str(m)] = str(exc)[:160] or type(exc).__name__
                # has_cell[m] = True iff any prior source row had a real
                # cell at m. Defensible heuristic — formula results aren't
                # entered, they're computed, so they "exist" iff their
                # inputs do.
                has_cell[m] = any(hc.get(m, False) for hc in has_cell_by_key.values())

        ctx[key] = monthly
        has_cell_by_key[key] = has_cell
        out_rows.append({**row, "monthly": monthly, "has_cell": has_cell})

    return {
        "rows": out_rows,
        "months": months,
        "formula_errors": budget_errors,
        "book": _book_summary(active_book) if active_book else None,
        "source": budget_source,
    }


def _resolve_active_book(
    *,
    report: str,
    fiscal_year: int,
    book_slug: str | None,
    cost_center: str | None = None,
    project: str | None = None,
    department: str | None = None,
):
    """Return the Insight Budget Book document chosen for this run.

    Resolution order:
      explicit book_slug → cost_center filter → project filter → department filter → Total book.
    Auto-creates the Total book the first time someone runs a report without
    one — so a fresh install can render Actual vs Budget without setup.
    """
    if book_slug:
        name = frappe.db.get_value("Insight Budget Book", {"slug": book_slug}, "name")
        if name:
            return frappe.get_doc("Insight Budget Book", name)

    candidates = []
    if cost_center:
        candidates.append(("cost_center", cost_center))
    if project:
        candidates.append(("project", project))
    if department:
        candidates.append(("department", department))

    for dim_type, dim_value in candidates:
        name = frappe.db.get_value(
            "Insight Budget Book",
            {
                "report": report,
                "fiscal_year": fiscal_year,
                "dimension_type": dim_type,
                "dimension_value": dim_value,
            },
            "name",
        )
        if name:
            return frappe.get_doc("Insight Budget Book", name)

    # Fall back to the Total book; auto-create if missing.
    total_name = frappe.db.get_value(
        "Insight Budget Book",
        {
            "report": report,
            "fiscal_year": fiscal_year,
            "dimension_type": "total",
        },
        "name",
    )
    if total_name:
        return frappe.get_doc("Insight Budget Book", total_name)

    # Auto-create on first read so the UI always has a book to attach to.
    from neotec_insight.neotec_insight.doctype.insight_budget_book.insight_budget_book import (
        auto_label,
        auto_slug,
    )
    book = frappe.new_doc("Insight Budget Book")
    book.report = report
    book.fiscal_year = fiscal_year
    book.dimension_type = "total"
    book.dimension_value = None
    book.label = auto_label(fiscal_year, "total", None)
    book.slug = auto_slug(report, fiscal_year, "total", None)
    book.status = "approved"
    book.is_primary_axis_book = 1
    book.insert(ignore_permissions=True)
    frappe.db.commit()
    return book


def _book_summary(book) -> dict:
    return {
        "name": book.name,
        "slug": book.slug,
        "label": book.label,
        "dimension_type": book.dimension_type,
        "dimension_value": book.dimension_value or None,
        "fiscal_year": int(book.fiscal_year),
        "status": book.status,
        "owner_user": book.owner_user or None,
        "is_primary_axis_book": int(book.is_primary_axis_book or 0),
    }


@insight_api(methods=["POST"])
def save_budget_cells(book: str, cells: str | list) -> dict:
    """Bulk save budget cells against a Budget Book.

    `book` is the book name (or slug). Each cell only needs row_key, month,
    amount; report and fiscal_year are inherited from the book.
    """
    _require_write("Insight Budget Book")
    _check_edit_permission()
    book_doc = _resolve_book_doc(book)
    if not book_doc.can_user_edit():
        frappe.throw(f"You don't have permission to edit book '{book_doc.label}' (status: {book_doc.status}).")

    parsed = frappe.parse_json(cells)
    if not isinstance(parsed, list):
        frappe.throw("cells must be a list.")
    written = 0
    deleted = 0
    for c in parsed:
        if not isinstance(c, dict):
            continue
        row_key = str(c.get("row_key") or "").strip()
        if not row_key:
            continue
        month = cint(c.get("month"))
        if not 0 <= month <= 11:
            continue
        amount = float(c.get("amount") or 0.0)
        filters = {
            "book": book_doc.name,
            "row_key": row_key,
            "month": month,
        }
        existing = frappe.db.get_value("Insight Budget Cell", filters, "name")
        if amount == 0.0 and existing:
            # Treat zero as a delete to keep the table compact.
            frappe.delete_doc("Insight Budget Cell", existing, ignore_permissions=True, force=True)
            deleted += 1
            continue
        if existing:
            d = frappe.get_doc("Insight Budget Cell", existing)
            d.amount = amount
            d.save(ignore_permissions=True)
        else:
            d = frappe.new_doc("Insight Budget Cell")
            d.book = book_doc.name
            d.report = book_doc.report
            d.fiscal_year = book_doc.fiscal_year
            d.month = month
            d.row_key = row_key
            d.segment = book_doc.dimension_value or "total"  # legacy mirror
            d.amount = amount
            d.insert(ignore_permissions=True)
        written += 1
    _bump_cache_gen(book_doc.report)
    return {"written": written, "deleted": deleted, "book": _book_summary(book_doc)}


def _resolve_book_doc(book: str):
    """Accept either a Frappe doc name or a slug."""
    if not book or not book.strip():
        frappe.throw("book is required.")
    book = book.strip()
    if frappe.db.exists("Insight Budget Book", book):
        return frappe.get_doc("Insight Budget Book", book)
    name = frappe.db.get_value("Insight Budget Book", {"slug": book}, "name")
    if not name:
        frappe.throw(f"Budget Book '{book}' not found.")
    return frappe.get_doc("Insight Budget Book", name)





@insight_api()
def list_account_mappings(report: str) -> list[dict]:
    _require_read()
    doc = _resolve_report_doc(report)
    rows = frappe.get_all(
        "Account Flag Mapping",
        filters={"report": doc.name},
        fields=["name", "account", "account_code", "account_name", "flag",
                "source", "auto_suggested", "is_group_binding",
                "dimension_filters_json", "scope_summary"],
        limit_page_length=0,
        order_by="account_code asc",
    )
    # Parse the JSON scope into a list the frontend can render directly.
    for r in rows:
        raw = r.get("dimension_filters_json")
        try:
            r["dimension_filters"] = json.loads(raw) if raw else []
        except Exception:
            r["dimension_filters"] = []
    return rows


@insight_api(methods=["POST"])
def save_account_mapping(
    report: str,
    account: str,
    flag: str,
    is_group_binding: int = 0,
    dimension_filters: str | list | None = None,
    mapping_name: str | None = None,
) -> dict:
    """Create or update one Account Flag Mapping row, scope included.

    `mapping_name` — when given, updates that specific row (needed because one
    account can now have several rows under different flags/scopes). When
    omitted, creates a new row.

    `dimension_filters` — JSON array (or list) of {dimension_type, dimension_value}.
    Empty / null = whole company.
    """
    _require_write("Insight Report Definition")
    doc = _resolve_report_doc(report)
    if not account or not (flag or "").strip():
        frappe.throw("account and flag are required.")

    # Normalize the filters argument to a JSON string.
    if dimension_filters is None:
        filters_json = ""
    elif isinstance(dimension_filters, str):
        filters_json = dimension_filters
    else:
        filters_json = json.dumps(dimension_filters)

    if mapping_name:
        d = frappe.get_doc("Account Flag Mapping", mapping_name)
        if d.report != doc.name:
            frappe.throw("Mapping does not belong to this report.")
    else:
        d = frappe.new_doc("Account Flag Mapping")
        d.report = doc.name
        d.account = account
    d.account = account
    d.flag = flag.strip()
    d.is_group_binding = cint(is_group_binding)
    d.dimension_filters_json = filters_json
    d.source = "manual"
    d.auto_suggested = 0
    if mapping_name:
        d.save(ignore_permissions=True)
    else:
        d.insert(ignore_permissions=True)
    _bump_cache_gen(doc.name)
    return {"saved": True, "name": d.name, "scope_summary": d.scope_summary or ""}


@insight_api(methods=["POST"])
def delete_account_mapping(report: str, mapping_name: str) -> dict:
    """Delete one Account Flag Mapping row by name."""
    _require_write("Insight Report Definition")
    doc = _resolve_report_doc(report)
    if not mapping_name:
        frappe.throw("mapping_name is required.")
    existing = frappe.db.get_value("Account Flag Mapping", mapping_name, "report")
    if existing != doc.name:
        frappe.throw("Mapping does not belong to this report.")
    frappe.delete_doc("Account Flag Mapping", mapping_name, ignore_permissions=True)
    _bump_cache_gen(doc.name)
    return {"deleted": True}


@insight_api()
def list_available_accounts(
    report: str, search: str = "", limit: int = 50, include_groups: int = 1
) -> list[dict]:
    """Return Frappe Accounts the user could map to this report.

    Behavior:
      - Searches across account_number, account_name, and the auto-generated
        Account `name` (which is "{code} - {name} - {abbr}") so a user pasting
        any of those finds the row.
      - Filters by the report's company when set. If that filter yields zero
        results AND the user typed a search term, falls back to a no-company
        search — better to over-show than to leave them stuck.
      - Returns up to `limit` rows. Group accounts included by default for
        bulk-binding via expand_account_group.
    """
    _require_read()
    doc = _resolve_report_doc(report)
    s = (search or "").strip()
    lim = cint(limit) or 50

    def _query(company_filter: str | None) -> list[dict]:
        filters: dict = {}
        if company_filter:
            filters["company"] = company_filter
        if not cint(include_groups):
            filters["is_group"] = 0

        or_filters: list = []
        if s:
            or_filters = [
                ["account_number", "like", f"%{s}%"],
                ["account_name", "like", f"%{s}%"],
                ["name", "like", f"%{s}%"],
            ]

        return frappe.get_all(
            "Account",
            filters=filters,
            or_filters=or_filters,
            fields=[
                "name", "account_number", "account_name", "root_type",
                "account_type", "is_group", "lft", "rgt", "company",
            ],
            order_by="account_number asc, account_name asc",
            limit_page_length=lim,
        )

    rows = _query(doc.company if doc.company else None)

    # Fallback: if a company is set on the report and the user has a search
    # term but got nothing, retry without the company filter. Often the
    # account exists but on a sibling company, or the report's `company`
    # field is stale. We still annotate which company each row belongs to
    # so the frontend can show it.
    if not rows and s and doc.company:
        rows = _query(None)

    # Look up which accounts are already mapped on this report — but don't
    # filter them out. Earlier behavior was to hide them ("you can't map an
    # already-mapped account again"), which was wrong: the user often wants
    # to *change* the flag, not blindly add a new one. We annotate instead.
    existing_mappings = frappe.get_all(
        "Account Flag Mapping",
        filters={"report": doc.name},
        fields=["name", "account", "flag", "source", "is_group_binding"],
        limit_page_length=0,
    )
    by_account: dict[str, dict] = {m["account"]: m for m in existing_mappings}

    for r in rows:
        m = by_account.get(r["name"])
        if m:
            r["existing_mapping"] = {
                "name": m["name"],
                "flag": m.get("flag") or "",
                "source": m.get("source") or "",
                "is_group_binding": int(m.get("is_group_binding") or 0),
            }
        else:
            r["existing_mapping"] = None

    return rows


@insight_api()
def expand_account_group(account: str) -> list[dict]:
    """Return all non-group descendants of a group account.

    Uses Frappe's nested-set columns (lft/rgt) for a single-query lookup.
    """
    _require_read()
    parent = frappe.db.get_value(
        "Account", account, ["name", "is_group", "lft", "rgt", "company"], as_dict=True
    )
    if not parent:
        frappe.throw(f"Account '{account}' not found.")
    if not parent.is_group:
        return [
            {
                "name": parent.name,
                "account_number": frappe.db.get_value("Account", parent.name, "account_number"),
                "account_name": frappe.db.get_value("Account", parent.name, "account_name"),
            }
        ]
    return frappe.get_all(
        "Account",
        filters={
            "is_group": 0,
            "lft": [">", parent.lft],
            "rgt": ["<", parent.rgt],
            "company": parent.company,
        },
        fields=["name", "account_number", "account_name"],
        order_by="account_number asc",
        limit_page_length=0,
    )


@insight_api(methods=["POST"])
def bulk_set_account_flags(report: str, items: str | list) -> dict:
    """Bulk-create Account Flag Mappings. items = [{account, flag, bind_as_group?}, ...].

    Behavior depends on whether the account is a group and how the caller
    wants groups handled:

      - Leaf account: always create one mapping row.
      - Group account, bind_as_group=1: create ONE row with is_group_binding=1.
        At runtime, the execution engine resolves the group to its leaves
        using the Account tree's lft/rgt — so leaves added later are included
        automatically.
      - Group account, bind_as_group=0 or absent: expand to leaves now (the
        v1.6 behavior). Each leaf gets its own mapping row.

    Existing mappings on the same (report, account) are overwritten.
    """
    _require_write("Insight Report Definition")
    doc = _resolve_report_doc(report)
    parsed = frappe.parse_json(items)
    if not isinstance(parsed, list):
        frappe.throw("items must be a list.")

    created = 0
    skipped = 0
    expanded_total = 0
    group_bindings = 0
    warnings: list[str] = []

    for it in parsed:
        if not isinstance(it, dict):
            continue
        account = (it.get("account") or "").strip()
        flag = (it.get("flag") or "").strip()
        bind_as_group = bool(it.get("bind_as_group"))
        if not account or not flag:
            skipped += 1
            continue

        is_group = frappe.db.get_value("Account", account, "is_group")
        if is_group is None:
            warnings.append(f"Account '{account}' not found.")
            skipped += 1
            continue

        if is_group and bind_as_group:
            # Single mapping row that the engine resolves at runtime. New leaves
            # added under this group later are auto-included.
            _upsert_mapping(doc.name, account, flag, is_group_binding=True)
            created += 1
            group_bindings += 1
            continue

        # Either it's a leaf (treat as one row) or the caller asked us to
        # expand-now. Walk the leaves and upsert each one as a non-group binding.
        leaves = expand_account_group(account) if is_group else [{"name": account}]
        if not leaves:
            warnings.append(f"Group '{account}' has no leaf accounts under it.")
            skipped += 1
            continue
        if is_group:
            expanded_total += len(leaves)

        for leaf in leaves:
            _upsert_mapping(doc.name, leaf["name"], flag, is_group_binding=False)
            created += 1

    _bump_cache_gen(doc.name)
    return {
        "created": created, "skipped": skipped,
        "expanded_total": expanded_total, "group_bindings": group_bindings,
        "warnings": warnings,
    }


def _upsert_mapping(report: str, account: str, flag: str, is_group_binding: bool = False) -> None:
    """Upsert one Account Flag Mapping row.

    Keyed on (report, account, FLAG) — so binding an account to a *different*
    flag creates a NEW row rather than overwriting the existing binding. This
    is what lets one account feed several report rows at once. Re-binding the
    same account to the same flag is idempotent (updates that one row).
    """
    existing = frappe.db.get_value(
        "Account Flag Mapping",
        {"report": report, "account": account, "flag": flag},
        "name",
    )
    if existing:
        d = frappe.get_doc("Account Flag Mapping", existing)
        d.flag = flag
        d.source = "manual"
        d.auto_suggested = 0
        d.is_group_binding = 1 if is_group_binding else 0
        d.save(ignore_permissions=True)
    else:
        d = frappe.new_doc("Account Flag Mapping")
        d.report = report
        d.account = account
        d.flag = flag
        d.source = "manual"
        d.is_group_binding = 1 if is_group_binding else 0
        d.insert(ignore_permissions=True)


@insight_api()
def account_tree(company=None):
    """Return the full chart of accounts for a company as a flat, tree-ordered list.

    Read-only. Used by the General Ledger account picker to render an expandable
    group/parent → child tree and to resolve a group selection to its leaf
    accounts (via the nested-set lft/rgt range). Ordered by name, as ERPNext's
    chart-of-accounts tree lists each level (v3.9.7); lft/rgt still resolve groups."""
    _require_read()
    from .health import _default_company
    company = company or _default_company()
    if not company:
        return []
    return frappe.get_all(
        "Account",
        filters={"company": company, "disabled": 0},
        fields=["name", "account_number", "account_name", "is_group",
                "parent_account", "lft", "rgt", "root_type"],
        order_by="name asc",
        limit_page_length=0,
    )


_COGS_ACCOUNT_TYPES = {"Cost of Goods Sold", "Stock Adjustment"}


@insight_api()
def pl_hierarchy(
    report=None,
    company=None,
    fiscal_year=None,
    month_from=0,
    month_to=11,
    primary_dim="cost_center",
    secondary_dim="",
    period_mode="fiscal_year",
    period_from_date=None,
    period_to_date=None,
    fy_start_month_override=None,
    cost_center=None,
    project=None,
    finance_book=None,
    dimension_filters=None,
):
    """Hierarchical P&L drill-down. Read-only.

    Builds: primary dimension (e.g. Cost Center) → secondary dimension (e.g.
    Intercompany) → P&L section (Revenue / Cost of Sales / Operating Expenses)
    → account, with Gross Profit, Net Profit and margins computed at every node,
    plus grand totals and each primary node's revenue share.

    Dimension fieldnames are validated against the bench's known dimensions
    before entering SQL, so a custom 'Intercompany' Accounting Dimension works
    the same as the native cost_center/project."""
    _require_read()
    from frappe.utils import flt
    from neotec_insight.neotec_insight.utils.fiscal_year import resolve_date_bounds

    from .health import _default_company
    company = company or _default_company()
    if not company:
        frappe.throw("company is required.")

    valid = _all_valid_dimension_fieldnames()
    pfield = (primary_dim or "cost_center").strip()
    sfield = (secondary_dim or "").strip()
    if pfield not in valid:
        frappe.throw(f"Invalid primary dimension '{pfield}'.")
    if sfield and sfield not in valid:
        frappe.throw(f"Invalid secondary dimension '{sfield}'.")
    if sfield and sfield == pfield:
        frappe.throw("Primary and secondary dimensions must differ.")

    start, end = resolve_date_bounds(
        company, cint(fiscal_year) if fiscal_year else None, cint(month_from), cint(month_to),
        fy_start_month_override=cint(fy_start_month_override) if fy_start_month_override else None,
        period_mode=period_mode if period_mode in ("fiscal_year", "date_range") else "fiscal_year",
        period_from_date=period_from_date, period_to_date=period_to_date,
    )

    conds = ["g.company = %(company)s", "g.is_cancelled = 0",
             "g.voucher_type != 'Period Closing Voucher'",
             "g.posting_date BETWEEN %(start)s AND %(end)s",
             "a.root_type IN ('Income', 'Expense')"]
    params = {"company": company, "start": start, "end": end}

    def _in(field, vals, key):
        vals = _normalise_dim_param(vals)
        if not vals:
            return
        ph = ", ".join([f"%({key}{i})s" for i in range(len(vals))])
        conds.append(f"g.`{field}` IN ({ph})")
        for i, v in enumerate(vals):
            params[f"{key}{i}"] = v

    _in("cost_center", cost_center, "cc")
    _in("project", project, "pr")
    if finance_book:
        conds.append("g.finance_book = %(fb)s")
        params["fb"] = finance_book
    for i, (k, v) in enumerate(_parse_dimension_filters(dimension_filters).items()):
        if k in valid:
            _in(k, v, f"df{i}_")

    sel_p = f"g.`{pfield}`"
    sel_s = f"g.`{sfield}`" if sfield else "''"
    rows = frappe.db.sql(
        f"""SELECT g.account AS account, {sel_p} AS p_val, {sel_s} AS s_val,
                   SUM(g.debit) AS debit, SUM(g.credit) AS credit
            FROM `tabGL Entry` g JOIN `tabAccount` a ON a.name = g.account
            WHERE {' AND '.join(conds)}
            GROUP BY g.account, p_val, s_val""",
        params, as_dict=True)

    # Account metadata for classification + display.
    accts = {a for r in rows for a in [r["account"]]}
    ainfo = {}
    if accts:
        for a in frappe.get_all("Account", filters={"name": ["in", list(accts)]},
                                fields=["name", "account_number", "account_name", "root_type", "account_type"],
                                limit_page_length=0):
            ainfo[a["name"]] = a

    # v2.38.0 — ENGINE UNIFICATION. When a report definition is given, the
    # drill's Revenue / Cost of Sales buckets come from THAT definition:
    # the gross-profit formula's operands are expanded to source rows, and
    # their Account Flag Mappings (group bindings expanded to descendants)
    # become the account sets. Result: P&L Drill subtotals and KPIs can never
    # disagree with the Standard layout again. Heuristics remain only as the
    # fallback for unmapped accounts / no report given.
    rev_set, cogs_set = set(), set()
    if report:
        try:
            _doc = _resolve_report_doc(report)
            _defn = json.loads(_doc.definition_json or "{}")
            _rows = _defn.get("rows") or []
            _bykey = {r.get("key"): r for r in _rows if r.get("key")}

            def _expand(token, seen=None):
                seen = seen or set()
                if token in seen:
                    return set()
                seen.add(token)
                r = _bykey.get(token)
                if not r:
                    return set()
                if r.get("kind") == "source":
                    return {token}
                out = set()
                for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", r.get("formula") or ""):
                    out |= _expand(t, seen)
                return out

            gp = next((r for r in _rows if r.get("kind") == "formula" and (
                (r.get("key") or "") == "gross_profit"
                or re.search(r"gross\s*profit|مجمل", r.get("label") or "", re.I))), None)
            rev_keys, cogs_keys = set(), set()
            if gp:
                m = re.match(r"\s*(.+?)\s*-\s*(.+)\s*$", gp.get("formula") or "")
                if m:
                    for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", m.group(1)):
                        rev_keys |= _expand(t)
                    for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", m.group(2)):
                        cogs_keys |= _expand(t)
            flags_rev = {(_bykey[k].get("flag") or _bykey[k].get("label") or "").strip()
                         for k in rev_keys}
            flags_cogs = {(_bykey[k].get("flag") or _bykey[k].get("label") or "").strip()
                          for k in cogs_keys}
            maps = frappe.get_all("Account Flag Mapping", filters={"report": _doc.name},
                                  fields=["account", "flag", "is_group_binding"],
                                  limit_page_length=0)

            def _leafs(acc):
                lr = frappe.db.get_value("Account", acc, ["lft", "rgt"], as_dict=True)
                if not lr:
                    return {acc}
                return set(frappe.get_all("Account",
                                          filters={"lft": [">=", lr.lft], "rgt": ["<=", lr.rgt],
                                                   "is_group": 0},
                                          pluck="name", limit_page_length=0)) or {acc}

            for mp in maps:
                target = _leafs(mp["account"]) if mp.get("is_group_binding") else {mp["account"]}
                if (mp.get("flag") or "").strip() in flags_cogs:
                    cogs_set |= target
                elif (mp.get("flag") or "").strip() in flags_rev:
                    rev_set |= target
        except Exception:
            rev_set, cogs_set = set(), set()
            frappe.log_error(frappe.get_traceback(),
                             "pl_hierarchy: definition buckets failed — heuristic fallback")

    buckets_source = ("definition" if (rev_set or cogs_set) else
                      ("heuristic" if report else "heuristic (no report)"))

    def _section(info):
        name = info.get("name")
        if name in cogs_set:
            return "cogs"
        if name in rev_set:
            return "revenue"
        if info.get("root_type") == "Income":
            return "revenue"
        return "cogs" if info.get("account_type") in _COGS_ACCOUNT_TYPES else "opex"

    def _signed(info, debit, credit):
        # P&L natural amount: revenue is credit-positive, cost is debit-positive.
        return (credit - debit) if info.get("root_type") == "Income" else (debit - credit)

    # nest[p][s][section][account] = amount
    nest: dict = {}
    for r in rows:
        info = ainfo.get(r["account"]) or {}
        if not info:
            continue
        sec = _section(info)
        amt = flt(_signed(info, flt(r["debit"]), flt(r["credit"])))
        p = (r.get("p_val") or "").strip() or "(Unassigned)"
        s = (r.get("s_val") or "").strip() or "(Unassigned)"
        nest.setdefault(p, {}).setdefault(s, {}).setdefault(sec, {}).setdefault(r["account"], 0.0)
        nest[p][s][sec][r["account"]] += amt

    def _acct_label(name):
        info = ainfo.get(name) or {}
        code = info.get("account_number")
        nm = info.get("account_name") or name
        return {"account": name, "code": code or "", "label": (f"{code} · {nm}" if code else nm), "amount": 0.0}

    def _margins(rev, gp, np_):
        return (round(100 * gp / rev, 1) if rev else 0.0, round(100 * np_ / rev, 1) if rev else 0.0)

    SECTION_LABELS = {"revenue": "Revenue", "cogs": "Cost of Sales", "opex": "Operating Expenses"}

    def _build_secondary(secmap):
        rev = sum(secmap.get("revenue", {}).values())
        cogs = sum(secmap.get("cogs", {}).values())
        opex = sum(secmap.get("opex", {}).values())
        gp = rev - cogs
        npf = gp - opex
        gm, nm = _margins(rev, gp, npf)
        sections = []
        for key in ("revenue", "cogs", "opex"):
            accts_map = secmap.get(key, {})
            items = []
            for acc, amt in sorted(accts_map.items(), key=lambda kv: -abs(kv[1])):
                row = _acct_label(acc)
                row["amount"] = round(amt, 2)
                items.append(row)
            sections.append({"section": key, "label": SECTION_LABELS[key],
                             "amount": round(sum(accts_map.values()), 2), "accounts": items})
        return {
            "revenue": round(rev, 2), "cogs": round(cogs, 2), "gross_profit": round(gp, 2),
            "opex": round(opex, 2), "net_profit": round(npf, 2),
            "gross_margin": gm, "net_margin": nm, "sections": sections,
        }

    grand = {"revenue": 0.0, "cogs": 0.0, "opex": 0.0}
    tree = []
    for p, smap in nest.items():
        children = []
        p_rev = p_cogs = p_opex = 0.0
        for s, secmap in smap.items():
            node = _build_secondary(secmap)
            node["key"] = s
            node["label"] = s
            children.append(node)
            p_rev += node["revenue"]; p_cogs += node["cogs"]; p_opex += node["opex"]
        children.sort(key=lambda c: -c["net_profit"])
        p_gp = p_rev - p_cogs
        p_np = p_gp - p_opex
        gm, nm = _margins(p_rev, p_gp, p_np)
        grand["revenue"] += p_rev; grand["cogs"] += p_cogs; grand["opex"] += p_opex
        tree.append({
            "key": p, "label": p,
            "revenue": round(p_rev, 2), "cogs": round(p_cogs, 2), "gross_profit": round(p_gp, 2),
            "opex": round(p_opex, 2), "net_profit": round(p_np, 2),
            "gross_margin": gm, "net_margin": nm, "children": children,
        })
    tree.sort(key=lambda n: -n["net_profit"])

    g_rev = grand["revenue"]; g_gp = g_rev - grand["cogs"]; g_np = g_gp - grand["opex"]
    g_gm, g_nm = _margins(g_rev, g_gp, g_np)
    for n in tree:
        n["rev_share"] = round(100 * n["revenue"] / g_rev, 1) if g_rev else 0.0

    def _dim_label(field):
        if field == "cost_center":
            return "Cost Center"
        if field == "project":
            return "Project"
        try:
            from neotec_insight.neotec_insight.utils.balance_execution import list_accounting_dimensions  # v2.91.0: was a non-existent module
            for d in list_accounting_dimensions():
                if d.get("fieldname") == field:
                    return d.get("label") or field
        except Exception:
            pass
        return field.replace("_", " ").title()

    return {
        "view": "pl_hierarchy",
        "buckets_source": buckets_source,
        "buckets_mapped": {"revenue_accounts": len(rev_set), "cogs_accounts": len(cogs_set)},
        "primary_dim": {"fieldname": pfield, "label": _dim_label(pfield)},
        "secondary_dim": {"fieldname": sfield, "label": _dim_label(sfield)} if sfield else None,
        "period": {"from": str(start), "to": str(end), "fiscal_year": fiscal_year},
        "currency": frappe.get_cached_value("Company", company, "default_currency"),
        "tree": tree,
        "grand": {
            "revenue": round(g_rev, 2), "cogs": round(grand["cogs"], 2), "gross_profit": round(g_gp, 2),
            "opex": round(grand["opex"], 2), "net_profit": round(g_np, 2),
            "gross_margin": g_gm, "net_margin": g_nm,
        },
    }


@insight_api()
def list_accounts_for_flag(report: str, flag: str) -> list[dict]:
    """Return the accounts currently mapped to a specific flag on this report."""
    _require_read()
    doc = _resolve_report_doc(report)
    return frappe.get_all(
        "Account Flag Mapping",
        filters={"report": doc.name, "flag": flag},
        fields=["name", "account", "account_code", "account_name", "source"],
        order_by="account_code asc",
        limit_page_length=0,
    )


@insight_api()
def list_existing_flags(report: str) -> list[str]:
    """Return the set of P&L flags already in use across this report.

    Combines flags declared on source rows in the definition with flags found on
    existing Account Flag Mapping rows. Useful for populating the dropdown when
    a user adds an account manually.
    """
    _require_read()
    doc = _resolve_report_doc(report)
    definition = json.loads(doc.definition_json or "{}")
    flags: set[str] = set()
    for row in definition.get("rows", []):
        if row.get("kind") == "source":
            flag = (row.get("flag") or row.get("label") or "").strip()
            if flag:
                flags.add(flag)
    for m in frappe.get_all(
        "Account Flag Mapping",
        filters={"report": doc.name},
        fields=["flag"],
        limit_page_length=0,
    ):
        flag = (m.get("flag") or "").strip()
        if flag:
            flags.add(flag)
    return sorted(flags)


@insight_api(methods=["POST"])
def set_account_flag(report: str, account: str, flag: str | None) -> dict:
    _require_write("Insight Report Definition")
    doc = _resolve_report_doc(report)
    existing = frappe.db.get_value(
        "Account Flag Mapping",
        {"report": doc.name, "account": account},
        "name",
    )
    if not (flag or "").strip():
        if existing:
            frappe.delete_doc("Account Flag Mapping", existing, ignore_permissions=True)
        _bump_cache_gen(doc.name)
        return {"deleted": True}
    if existing:
        d = frappe.get_doc("Account Flag Mapping", existing)
        d.flag = flag.strip()
        d.source = "manual"
        d.auto_suggested = 0
        d.save(ignore_permissions=True)
    else:
        d = frappe.new_doc("Account Flag Mapping")
        d.report = doc.name
        d.account = account
        d.flag = flag.strip()
        d.source = "manual"
        d.insert(ignore_permissions=True)
    _bump_cache_gen(doc.name)
    return {"saved": True, "account": account, "flag": flag.strip()}


@insight_api(methods=["POST"])
def autosuggest_mappings(report: str) -> dict:
    _require_read()
    doc = _resolve_report_doc(report)
    created = autosuggest_unmapped_for_report(doc.name)
    _bump_cache_gen(doc.name)
    return {"created": created}


@insight_api(methods=["POST"])
def import_map_sheet(
    report: str,
    file_base64: str,
    sheet_name: str = "MAP",
    account_col: int = 2,
    flag_col: int = 3,
    header_rows: int = 4,
    replace: int = 1,
) -> dict:
    """Read a MAP sheet from an uploaded .xlsx, write Account Flag Mappings.

    The file content is sent base64-encoded in the request body so it can be passed
    through the standard Frappe REST envelope without multipart handling.
    """
    _require_read()
    doc = _resolve_report_doc(report)
    try:
        file_bytes = base64.b64decode(file_base64)
    except Exception:
        frappe.throw("file_base64 must be a base64-encoded .xlsx file.")
    parsed = read_map_sheet(
        file_bytes,
        sheet_name=sheet_name,
        account_col=cint(account_col),
        flag_col=cint(flag_col),
        header_rows=cint(header_rows),
    )
    result = apply_map_to_report(
        report=doc.name,
        parsed=parsed,
        replace=bool(cint(replace)),
        company=doc.company,
    )
    _bump_cache_gen(doc.name)
    result["sheet_used"] = parsed.get("sheet_used")
    result["flags_found"] = parsed.get("flags", {})
    return result


@insight_api(methods=["POST"])
def import_report_structure_from_excel(
    file_base64: str,
    sheet_name: str = "P&L",
    label_col: int = 2,
    data_col_start: int = 4,
    use_flags_from_sheet: str = "MAP",
    create_report: int = 0,
    report_name: str | None = None,
    report_slug: str | None = None,
) -> dict:
    """Read a report sheet, infer the row tree, return a preview spec.

    If create_report is truthy, also create an Insight Report Definition.
    """
    _require_write("Insight Report Definition")
    try:
        file_bytes = base64.b64decode(file_base64)
    except Exception:
        frappe.throw("file_base64 must be a base64-encoded .xlsx file.")

    flags_set = set()
    if use_flags_from_sheet:
        try:
            map_parsed = read_map_sheet(file_bytes, sheet_name=use_flags_from_sheet)
            flags_set = set(map_parsed.get("flags", {}).keys())
        except Exception:
            flags_set = set()

    parsed = import_report_structure(
        file_bytes,
        sheet_name=sheet_name,
        label_col=cint(label_col),
        data_col_start=cint(data_col_start),
        flags_in_map_sheet=sorted(flags_set),
    )

    if not cint(create_report):
        return parsed

    if not report_name:
        report_name = "Imported P&L"
    slug = (report_slug or frappe.scrub(report_name)).strip()
    if frappe.db.exists("Insight Report Definition", {"slug": slug}):
        frappe.throw(f"A report with slug '{slug}' already exists.")

    doc = frappe.new_doc("Insight Report Definition")
    doc.report_name = report_name
    doc.slug = slug
    doc.description = f"Imported from {parsed.get('sheet_used')}"
    doc.is_active = 1
    doc.seed_source = "excel-template"
    doc.comparison_mode = "vs_budget"
    doc.prior_years = 1
    definition = {
        "rows": [
            {
                **{k: v for k, v in r.items() if k != "raw_excel_formula" and k != "source_row_idx"},
            }
            for r in parsed["rows"]
        ],
        "comparison": {"mode": "vs_budget", "prior_years": 1},
    }
    doc.definition_json = json.dumps(definition, indent=2, sort_keys=True)
    doc.column_schema_json = json.dumps([], indent=2)
    doc.filter_schema_json = json.dumps([], indent=2)
    doc.insert(ignore_permissions=True)
    parsed["created_report"] = doc.name
    return parsed


@insight_api(methods=["POST"])
def suggest_flag(code: str) -> dict:
    _require_read()
    return {"flag": suggest_flag_for_code(code)}


@insight_api()
def list_mapping_rules() -> list[dict]:
    _require_read()
    return frappe.get_all(
        "Insight Mapping Rule",
        fields=["name", "prefix", "flag", "priority", "is_active"],
        order_by="priority asc, prefix desc",
        limit_page_length=0,
    )


@insight_api(methods=["POST"])
def save_mapping_rule(name: str | None, prefix: str, flag: str, priority: int = 100, is_active: int = 1) -> dict:
    _check_edit_permission()
    if name:
        doc = frappe.get_doc("Insight Mapping Rule", name)
    else:
        doc = frappe.new_doc("Insight Mapping Rule")
    doc.prefix = prefix
    doc.flag = flag
    doc.priority = cint(priority)
    doc.is_active = cint(is_active)
    if doc.is_new():
        doc.insert()
    else:
        doc.save()
    return {"name": doc.name}


@insight_api(methods=["POST"])
def delete_mapping_rule(name: str) -> dict:
    _require_read()
    frappe.delete_doc("Insight Mapping Rule", name)
    return {"deleted": True}




def _serialize_report(doc) -> dict:
    return {
        "name": doc.name,
        "report_name": doc.report_name,
        "slug": doc.slug,
        "description": doc.description,
        "is_active": doc.is_active,
        "is_default": getattr(doc, "is_default", 0),
        # v1.9.48 — exposed so the frontend knows whether to render
        # T-account or vertical. Defaults to vertical for backward compat.
        "presentation_format": getattr(doc, "presentation_format", "vertical") or "vertical",
        "print_letter_head": getattr(doc, "print_letter_head", "") or "",
        "version": doc.version,
        "company": doc.company,
        "report_type": getattr(doc, "report_type", "pnl") or "pnl",
        "comparison_mode": doc.comparison_mode,
        "prior_years": doc.prior_years,
        # v1.9.92 — display defaults (drill-down behaviour + initial expand).
        "default_expand": (getattr(doc, "default_expand", "Collapsed") or "Collapsed"),
        "hide_zero_accounts": cint(getattr(doc, "hide_zero_accounts", 0)),
        "hide_group_accounts": cint(getattr(doc, "hide_group_accounts", 0)),
        "definition": json.loads(doc.definition_json or "{}"),
        "columns": json.loads(doc.column_schema_json or "[]"),
        "filters": json.loads(doc.filter_schema_json or "[]"),
    }


def _execution_cache_key(**parts) -> str:
    gen = _get_cache_gen(parts["report_name"])
    # v2.38.5 — the app version salts every key: deploying a new build
    # invalidates all cached payloads. A stale pre-fix payload survived four
    # deploys in Redis and replayed the quarter-frame bug — never again.
    from neotec_insight import __version__ as _appv
    parts["_appv"] = _appv
    payload = json.dumps(parts, sort_keys=True, separators=(",", ":"))
    sig = hashlib.sha1(payload.encode("utf-8")).hexdigest()
    return f"neotec_insight:exec:{parts['report_name']}:g{gen}:{sig}"


@insight_api()
def list_budget_books(report: str, fiscal_year: int | None = None) -> list[dict]:
    """List all budget books for a report (optionally one fiscal year)."""
    _require_read()
    doc = _resolve_report_doc(report)
    filters: dict = {"report": doc.name}
    if fiscal_year is not None and str(fiscal_year).strip():
        filters["fiscal_year"] = cint(fiscal_year)
    rows = frappe.get_all(
        "Insight Budget Book",
        filters=filters,
        fields=[
            "name", "slug", "label", "fiscal_year", "dimension_type", "dimension_value",
            "owner_user", "status", "is_primary_axis_book", "label_is_custom",
        ],
        order_by="fiscal_year desc, dimension_type asc, dimension_value asc, label asc",
        limit_page_length=0,
    )
    # Mark whether the current user can edit each book.
    me = frappe.session.user
    is_finance = bool(set(frappe.get_roles(me)) & {"System Manager", "Accounts Manager"})
    for r in rows:
        r["can_edit"] = (
            r["status"] not in {"approved", "locked"} and (r["owner_user"] == me or is_finance)
        ) or (is_finance and r["status"] in {"approved", "locked"})
    return rows


@insight_api()
def get_budget_book(book: str) -> dict:
    """Return book metadata + every cell on it grouped by (row_key, month)."""
    _require_read()
    book_doc = _resolve_book_doc(book)
    cells = frappe.get_all(
        "Insight Budget Cell",
        filters={"book": book_doc.name},
        fields=["row_key", "month", "amount"],
        limit_page_length=0,
    )
    grid: dict[str, dict[int, float]] = {}
    for c in cells:
        grid.setdefault(c["row_key"], {})[int(c["month"])] = float(c["amount"] or 0.0)
    return {
        "book": _book_summary(book_doc),
        "cells": grid,
    }


@insight_api(methods=["POST"])
def create_budget_book(payload: str | dict) -> dict:
    """Create a new Budget Book. payload = {report, fiscal_year, dimension_type, dimension_value, label?, label_is_custom?, owner_user?, description?}."""
    _require_write("Insight Budget Book")
    data = frappe.parse_json(payload) if isinstance(payload, str) else (payload or {})
    if not isinstance(data, dict):
        frappe.throw("payload must be an object.")
    doc = _resolve_report_doc(data.get("report"))

    from neotec_insight.neotec_insight.doctype.insight_budget_book.insight_budget_book import (
        auto_label as _auto_label,
        auto_slug as _auto_slug,
    )

    fy = cint(data.get("fiscal_year"))
    dim_type = (data.get("dimension_type") or "total").strip()
    dim_value = (data.get("dimension_value") or "").strip() or None
    # v2.35.0 — books on ANY Accounting Dimension (Branch, Business Division…)
    cd_field = (data.get("custom_dimension_fieldname") or "").strip() or None
    if dim_type == "custom":
        if not cd_field:
            frappe.throw("Pick the accounting dimension for a custom-dimension book.")
        valid = {d["fieldname"] for d in list_accounting_dimensions()}
        if cd_field not in valid:
            frappe.throw(f"Unknown accounting dimension: {cd_field}")
    label_custom = bool(data.get("label_is_custom"))
    label = (data.get("label") or "").strip()
    if not label_custom or not label:
        label = _auto_label(fy, dim_type, dim_value, cd_field if dim_type == "custom" else None)

    book = frappe.new_doc("Insight Budget Book")
    book.report = doc.name
    book.fiscal_year = fy
    book.dimension_type = dim_type
    book.dimension_value = dim_value
    if dim_type == "custom":
        book.custom_dimension_fieldname = cd_field
    book.label = label
    book.slug = _auto_slug(doc.name, fy, dim_type, dim_value, cd_field if dim_type == "custom" else None)
    book.label_is_custom = 1 if label_custom else 0
    book.owner_user = (data.get("owner_user") or "").strip() or None
    book.description = (data.get("description") or "").strip() or None
    book.status = "draft"
    book.insert(ignore_permissions=True)
    frappe.db.commit()
    return _book_summary(book)


@insight_api(methods=["POST"])
def update_budget_book(book: str, payload: str | dict) -> dict:
    """Update a book's label, owner, description, or status.

    Status transitions follow draft → submitted → approved (or back to draft).
    Locked books can only be unlocked by System Manager.
    """
    _require_write("Insight Budget Book")
    data = frappe.parse_json(payload) if isinstance(payload, str) else (payload or {})
    if not isinstance(data, dict):
        frappe.throw("payload must be an object.")
    book_doc = _resolve_book_doc(book)

    me = frappe.session.user
    is_finance = bool(set(frappe.get_roles(me)) & {"System Manager", "Accounts Manager"})

    if "status" in data:
        new_status = (data["status"] or "").strip()
        valid = {"draft", "submitted", "approved", "locked"}
        if new_status not in valid:
            frappe.throw(f"Invalid status '{new_status}'.")
        # Owners can submit their own draft; only finance can approve/lock/unlock.
        if new_status in {"approved", "locked"} and not is_finance:
            frappe.throw("Only Accounts Managers can approve or lock a book.")
        if book_doc.status == "locked" and not is_finance:
            frappe.throw("Locked books can only be changed by Accounts Managers.")
        book_doc.status = new_status

    if "label" in data:
        new_label = (data["label"] or "").strip()
        if new_label:
            book_doc.label = new_label
            book_doc.label_is_custom = 1
    if data.get("revert_label_to_auto"):
        book_doc.label_is_custom = 0  # before_validate will regenerate

    if "owner_user" in data:
        book_doc.owner_user = (data["owner_user"] or "").strip() or None
    if "description" in data:
        book_doc.description = (data["description"] or "").strip() or None

    book_doc.save(ignore_permissions=True)
    _bump_cache_gen(book_doc.report)
    return _book_summary(book_doc)


@insight_api(methods=["POST"])
def delete_budget_book(book: str) -> dict:
    """Delete a book and its cells. Locked or approved books need finance role."""
    _require_write("Insight Budget Book")
    book_doc = _resolve_book_doc(book)
    me = frappe.session.user
    is_finance = bool(set(frappe.get_roles(me)) & {"System Manager", "Accounts Manager"})
    if book_doc.status in {"approved", "locked"} and not is_finance:
        frappe.throw(f"Book '{book_doc.label}' is {book_doc.status}; only Accounts Managers can delete it.")
    report = book_doc.report
    # Cells delete via cascading: do it explicitly so the link survives integrity checks.
    frappe.db.sql(
        "DELETE FROM `tabInsight Budget Cell` WHERE book = %s", (book_doc.name,)
    )
    frappe.delete_doc("Insight Budget Book", book_doc.name, ignore_permissions=True, force=True)
    _bump_cache_gen(report)
    return {"deleted": book_doc.name}


@insight_api(methods=["POST"])
def rollup_to_total(report: str, fiscal_year: int) -> dict:
    """Sum all primary-axis books for (report, fiscal_year) into the Total book.

    Idempotent: clears the Total book's existing cells first, then writes the
    sum. The Total book is created if it doesn't exist.
    """
    _require_write("Insight Budget Book")
    doc = _resolve_report_doc(report)
    fy = cint(fiscal_year)
    primary_axis = (getattr(doc, "primary_budget_axis", None) or "none").strip()
    if primary_axis == "none":
        frappe.throw(
            "This report has no primary budget axis. Set one in the report definition "
            "(e.g. 'cost_center') before rolling up."
        )

    contributing = frappe.get_all(
        "Insight Budget Book",
        filters={"report": doc.name, "fiscal_year": fy, "dimension_type": primary_axis},
        pluck="name",
        limit_page_length=0,
    )
    if not contributing:
        frappe.throw(
            f"No {primary_axis} books exist for {doc.report_name} FY{fy}. "
            f"Create at least one before rolling up."
        )

    # Sum per (row_key, month).
    sums: dict[tuple, float] = {}
    cells = frappe.get_all(
        "Insight Budget Cell",
        filters={"book": ["in", contributing]},
        fields=["row_key", "month", "amount"],
        limit_page_length=0,
    )
    for c in cells:
        key = (c["row_key"], int(c["month"]))
        sums[key] = sums.get(key, 0.0) + float(c["amount"] or 0.0)

    # Find or create the Total book.
    total_name = frappe.db.get_value(
        "Insight Budget Book",
        {"report": doc.name, "fiscal_year": fy, "dimension_type": "total"},
        "name",
    )
    if total_name:
        total = frappe.get_doc("Insight Budget Book", total_name)
    else:
        from neotec_insight.neotec_insight.doctype.insight_budget_book.insight_budget_book import (
            auto_label as _auto_label,
            auto_slug as _auto_slug,
        )
        total = frappe.new_doc("Insight Budget Book")
        total.report = doc.name
        total.fiscal_year = fy
        total.dimension_type = "total"
        total.dimension_value = None
        total.label = _auto_label(fy, "total", None)
        total.slug = _auto_slug(doc.name, fy, "total", None)
        total.status = "approved"
        total.is_primary_axis_book = 1
        total.insert(ignore_permissions=True)

    # Reset and rewrite.
    frappe.db.sql(
        "DELETE FROM `tabInsight Budget Cell` WHERE book = %s", (total.name,)
    )
    inserted = 0
    for (row_key, month), amount in sums.items():
        if amount == 0.0:
            continue
        d = frappe.new_doc("Insight Budget Cell")
        d.book = total.name
        d.report = doc.name
        d.fiscal_year = fy
        d.month = month
        d.row_key = row_key
        d.segment = "total"
        d.amount = amount
        d.insert(ignore_permissions=True)
        inserted += 1

    total.is_primary_axis_book = 1
    if total.status not in {"approved", "locked"}:
        total.status = "approved"
    total.save(ignore_permissions=True)
    _bump_cache_gen(doc.name)
    return {
        "book": _book_summary(total),
        "contributing_books": len(contributing),
        "cells_written": inserted,
        "primary_axis": primary_axis,
    }












def _cache_gen_key(name: str) -> str:
    return f"neotec_insight:gen:{name}"


def _get_cache_gen(name: str) -> int:
    return cint(frappe.cache().get_value(_cache_gen_key(name)) or 1) or 1


def _bump_cache_gen(name: str) -> int:
    nxt = _get_cache_gen(name) + 1
    frappe.cache().set_value(_cache_gen_key(name), nxt)
    return nxt













_INSIGHT_VIEW_FULL_ROLES = {"System Manager", "Accounts Manager", "Insight CFO", "Insight CEO"}








def _desk_prefix() -> str:
    from neotec_insight.neotec_insight.utils.compat import desk_prefix
    return desk_prefix()


@insight_api()
def insight_get_access_profile() -> dict:
    """Return the current user's access profile.

    Frontend reads this once on load to know which tabs and affordances
    to render. Does not throw — returns a profile even for anonymous users.

    Returns:
      role_tier:    'admin' | 'cfo' | 'ceo' | 'group_viewer' | 'hr' | 'basic'
      can_edit:     bool — can save/edit report definitions
      can_see_group: bool — Group tab visibility
    """
    if frappe.session.user == "Administrator":
        return {
            "role_tier": "admin",
            "can_edit": True,
            "can_see_group": True,
            "user": "Administrator",
            # v2.93.0 — "/app" on Frappe v15, "/desk" on v16.
            "desk_prefix": _desk_prefix(),
        }
    roles = _user_roles()
    # Determine the tier — most-privileged wins.
    if roles & {"System Manager", "Accounts Manager"}:
        tier = "admin"
    elif "Insight CFO" in roles:
        tier = "cfo"
    elif "Insight CEO" in roles:
        tier = "ceo"
    elif "Insight Group Viewer" in roles:
        tier = "group_viewer"
    elif roles & _HR_ROLES:
        # v2.84.0 — an HR user sees People and nothing else. Placed LAST among
        # the named tiers on purpose: it is the most restrictive, so anyone who
        # also holds a finance role keeps that wider access rather than being
        # narrowed to People by holding both.
        tier = "hr"
    else:
        tier = "basic"
    return {
        "role_tier": tier,
        "can_edit": bool(roles & _INSIGHT_EDIT_ROLES),
        "can_see_group": bool(roles & _GROUP_VIEW_ROLES),
        # True only for a user whose ONLY Insight access is People. The UI hides
        # every other workspace for these users; `_check_hr_only` enforces the
        # same restriction server-side, because hiding a tab does not stop
        # anyone calling the endpoint behind it.
        "hr_only": tier == "hr",
        "user": frappe.session.user,
        "desk_prefix": _desk_prefix(),
    }


_HR_ROLES = {"Insight HR", "HR Manager", "HR User"}


def _check_hr_only(*, allow: bool) -> None:
    """Refuse a non-People request from a People-only user.

    An HR user is given Insight to read headcount, payroll accruals and
    end-of-service — not the P&L those figures roll into. Hiding the other tabs
    in the UI is presentation; this is the part that actually holds, since a
    hidden tab's endpoint is still one HTTP call away.
    """
    if allow or frappe.session.user == "Administrator":
        return
    roles = _user_roles()
    if roles & (_INSIGHT_EDIT_ROLES | _GROUP_VIEW_ROLES | {"Insight CFO", "Insight CEO"}):
        return
    if roles & _HR_ROLES:
        frappe.throw(
            _("Your access is limited to the People workspace."),
            frappe.PermissionError,
        )




@insight_api()
def insight_has_group_access() -> dict:
    """Lightweight check for the frontend so it knows whether to show the Group tab.

    Returns {has_access: bool} — never throws. The Group tab in the UI
    queries this once on load and only renders itself when true.
    """
    if frappe.session.user == "Administrator":
        return {"has_access": True}
    user_roles = set(frappe.get_roles(frappe.session.user) or [])
    return {"has_access": bool(user_roles & _GROUP_VIEW_ROLES)}
























# ───────────────────────────────────────────────────────────────────────────
# Statement of Shareholder's Equity (v1.9.49)
# ───────────────────────────────────────────────────────────────────────────
# Rolls Insight Equity Movement entries into a Beginning + Movements = Ending
# table per component. No automatic GL derivation — entries are explicit.
# This is the right design for equity movements because categorising a
# posting as 'transfer to statutory reserve' versus 'capital increase' is
# a judgement that ERPNext can't make from chart-of-accounts naming alone.















# ───────────────────────────────────────────────────────────────────────────
# Accounting Dimensions integration (v1.9.52)
# ───────────────────────────────────────────────────────────────────────────
# ERPNext supports user-defined GL dimensions via the 'Accounting Dimension'
# DocType. The admin declares any DocType (Vehicle, Region, Salesperson, etc.)
# as a GL dimension; ERPNext adds a column to GL Entry on save.
#
# These helpers expose those dimensions in Insight:
#   1. Discovery — list the active accounting dimensions, deduplicating
#      against the four we already plumb natively.
#   2. Validation — every fieldname that flows into a SQL query is verified
#      against the discovered set first. NEVER trust caller-supplied keys.
#   3. Value lookup — a generic lister that reads the underlying DocType
#      defensively (we don't know its label column in advance).









def _normalise_dim_param(val) -> list[str] | None:
    """Normalise a dimension filter parameter to a list of strings (or None).

    Accepted inputs and their meanings:
      None         → no filter on this dimension
      ""           → no filter (empty single-select)
      "CC-001"     → single-value filter (backward compat)
      ["CC-A","CC-B"] → multi-value filter (v1.9.58)
      '["CC-A","CC-B"]' → JSON-encoded list (multi-value, transport)
      "CC-A,CC-B"  → comma-separated string (multi-value, transport)

    Returns None when the caller meant "no filter" (empty/None/empty list).
    Returns a list of one or more non-empty strings otherwise.

    Defensive: any unparseable input is treated as "no filter" — we'd
    rather under-filter than throw, since this runs on every report load
    and a transient bad value shouldn't break the page.

    Why accept all these shapes: the multi-select UI sends arrays, prior
    code paths send scalar strings, internal call sites that forward
    filters (priors loop, group dashboard, multi-year trend) might pass
    whatever they received. Normalising at the boundary means every
    consumer below sees the same shape.
    """
    if val is None:
        return None
    # JSON-encoded list (common when the frontend's framework serialises args).
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return None
        if s.startswith("[") and s.endswith("]"):
            try:
                parsed = json.loads(s)
                if isinstance(parsed, list):
                    val = parsed
                else:
                    val = [s]  # bizarre case — JSON parsed but not a list
            except Exception:
                val = [s]
        elif "," in s:
            # Comma-separated form — split and trim.
            val = [t.strip() for t in s.split(",")]
        else:
            val = [s]
    if not isinstance(val, list):
        # Anything weird (int, dict) — fail soft as "no filter."
        return None
    out = [str(v).strip() for v in val if v is not None and str(v).strip()]
    return out if out else None


def _dim_sql_clause(column: str, values: list[str] | None) -> tuple[str, list]:
    """Build a parameterised SQL fragment for an IN clause.

    Returns (sql_fragment, params). When values is None or empty, returns
    ("", []) — caller should append nothing.

    Column name is interpolated directly via backticks. Caller MUST have
    validated `column` against the dimension whitelist; otherwise this is
    a SQL injection vector. We trust the caller because in practice this
    is only called with hardcoded native column names or values from
    _sanitise_dimension_filters which already validates.
    """
    if not values:
        return ("", [])
    placeholders = ", ".join(["%s"] * len(values))
    return (f" AND `{column}` IN ({placeholders})", list(values))


@insight_api()
def list_accounting_dimensions() -> list[dict]:
    """Public endpoint — returns the active custom accounting dimensions
    available on this bench, EXCLUDING the four natively-supported ones
    (cost_center, project, department, branch).

    Each row: {fieldname, label, document_type}.
    Frontend uses fieldname as the filter key and document_type as the
    DocType to read values from.
    """
    _require_read()
    rows = _discover_accounting_dimensions_raw()
    out: list[dict] = []
    for r in rows:
        fn = (r.get("fieldname") or "").strip()
        dt = (r.get("document_type") or "").strip()
        if not fn or not dt:
            continue
        if fn in _NATIVE_DIMENSION_FIELDS:
            continue
        if dt in _NATIVE_DIMENSION_DOCTYPES:
            continue
        out.append({
            "fieldname": fn,
            "label": (r.get("label") or dt or fn).strip(),
            "document_type": dt,
        })
    return out


@insight_api()
def list_dimension_values(fieldname: str, search: str = "", limit: int = 100) -> list[dict]:
    """Lazily fetch values for a custom accounting dimension.

    Security: the fieldname must match an active discovered dimension. We
    never reflect the caller's fieldname into SQL — we use it to look up
    the dimension's target DocType, then query that DocType through
    Frappe's ORM (which sanitises everything).

    Returns: list of {name, label}. Falls back to {name, name} if no
    obvious label column exists.
    """
    _require_read()
    fieldname = (fieldname or "").strip()
    if not fieldname:
        return []

    # Look up the dimension by fieldname — this is the security check.
    dims = _discover_accounting_dimensions_raw()
    target_doctype = None
    for d in dims:
        if (d.get("fieldname") or "").strip() == fieldname:
            target_doctype = (d.get("document_type") or "").strip()
            break
    if not target_doctype:
        return []  # Caller asked for a dimension that isn't configured. Quietly empty.

    if not frappe.db.exists("DocType", target_doctype):
        return []
    try:
        # Probe columns to find a sensible label field. Try common patterns.
        table = f"tab{target_doctype}"
        cols = _safe_columns(table)
        if not cols:
            return []

        # Candidate label columns, in priority order.
        label_field = None
        candidates = [
            target_doctype.lower().replace(" ", "_") + "_name",  # vehicle_name
            target_doctype.lower().replace(" ", "_"),            # vehicle
            "title", "label", "description", "full_name",
        ]
        for c in candidates:
            if c in cols and c != "name":  # don't pick 'name' as alt; we always include it
                label_field = c
                break

        or_filters: list = []
        if search and search.strip():
            s = search.strip()
            if label_field:
                or_filters.append([label_field, "like", f"%{s}%"])
            or_filters.append(["name", "like", f"%{s}%"])

        fields = ["name"]
        if label_field:
            fields.append(label_field)

        rows = frappe.get_all(
            target_doctype,
            or_filters=or_filters,
            fields=fields,
            order_by=(f"{label_field} asc" if label_field else "name asc"),
            limit_page_length=cint(limit) or 100,
        )
        return [
            {
                "name": r["name"],
                "label": (r.get(label_field) if label_field else None) or r["name"],
            }
            for r in rows
        ]
    except Exception as e:
        frappe.log_error(
            f"list_dimension_values({fieldname} → {target_doctype}) failed: {e}",
            "Neotec Insight: dimensions",
        )
        return []




# ───────────────────────────────────────────────────────────────────────────
# Letter Head integration for print/export (v1.9.53)
# ───────────────────────────────────────────────────────────────────────────
# Goal: every print/export carries the company's corporate identity. We read
# from ERPNext's built-in Letter Head DocType — single source of truth, same
# letterhead the admin uses for invoices. We deliberately do NOT build our
# own letterhead editor; the Frappe desk's existing one is better and
# already in the admin's workflow.
#
# Selection at the moment of export: the user clicks Print / Export → a
# small picker opens with the default pre-selected → they confirm or change.
# Selection precedence for the DEFAULT:
#   1. report.print_letter_head (if/when an admin pre-configures it later)
#   2. company.default_letter_head
#   3. The system-default Letter Head (is_default = 1)
#   4. None — exports proceed without letterhead.


@insight_api()
def list_letter_heads() -> list[dict]:
    """List all enabled Letter Heads on this bench.

    Returns minimal metadata only; the full payload (HTML + structured
    fields) comes from get_letterhead() on demand to avoid bloating the
    list response. Defensive: if Letter Head doctype is missing on a very
    old bench, returns an empty list.
    """
    if not frappe.db.exists("DocType", "Letter Head"):
        return []
    try:
        rows = frappe.get_all(
            "Letter Head",
            filters={"disabled": 0},
            fields=["name", "letter_head_name", "is_default"],
            order_by="is_default desc, letter_head_name asc",
        )
    except Exception as e:
        frappe.log_error(f"list_letter_heads failed: {e}", "Neotec Insight: letterhead")
        return []
    return [
        {
            "name": r["name"],
            "label": r.get("letter_head_name") or r["name"],
            "is_default": cint(r.get("is_default") or 0),
        }
        for r in rows
    ]


@insight_api()
def resolve_letterhead(report: str | None = None, company: str | None = None) -> dict:
    """Run the default-precedence chain and return the suggested Letter Head
    name. The caller (frontend) uses this to pre-select the dropdown when
    the export picker opens.

    Returns: {name, source} where source explains which step in the chain
    won — useful for the UI to label "Default for this company" etc.
    """
    if not frappe.db.exists("DocType", "Letter Head"):
        return {"name": "", "source": "none"}

    # 1. Per-report override.
    if report:
        try:
            doc = _resolve_report_doc(report)
            pl = getattr(doc, "print_letter_head", None)
            if pl and frappe.db.exists("Letter Head", pl):
                return {"name": pl, "source": "report"}
        except Exception:
            pass  # Report didn't resolve — fall through to next step.

    # 2. Company default.
    if company:
        try:
            cdl = frappe.db.get_value("Company", company, "default_letter_head")
            if cdl and frappe.db.exists("Letter Head", cdl):
                return {"name": cdl, "source": "company"}
        except Exception:
            pass

    # 3. System default.
    try:
        sd = frappe.db.get_value("Letter Head", {"is_default": 1, "disabled": 0}, "name")
        if sd:
            return {"name": sd, "source": "system"}
    except Exception:
        pass

    return {"name": "", "source": "none"}


def _extract_logo_from_html(html: str) -> str | None:
    """Best-effort extract the first <img src="..."> from Letter Head HTML.

    Returns the absolute URL (or path) if found, else None. Deliberately
    naive — Letter Head HTML is admin-controlled but unstructured; we don't
    try to parse arbitrary HTML, just pick the first image. If the admin's
    Letter Head doesn't have an <img> at all (text-only letterheads), we
    return None and the Excel export falls back to text-only.
    """
    if not html:
        return None
    import re
    m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', html, re.IGNORECASE)
    if not m:
        return None
    src = m.group(1).strip()
    if not src:
        return None
    # If it's a relative path, prefix with the site URL so external clients
    # can resolve it. Frappe stores logos under /files/... typically.
    if src.startswith("/"):
        try:
            base = frappe.utils.get_url()
            return base.rstrip("/") + src
        except Exception:
            return src
    return src


def _company_contact_fields(company: str | None) -> dict:
    """Pull the company's contact details from ERPNext's Company doc.

    These feed the Excel/CSV exports where rendering arbitrary letterhead
    HTML doesn't work. We return what's reliably available; missing fields
    are returned as empty strings, never None, so the consumer doesn't
    have to null-check.
    """
    out = {
        "company_name": "",
        "address_lines": [],
        "phone": "",
        "email": "",
        "website": "",
        "tax_id": "",
        "company_logo": "",
    }
    if not company:
        return out
    try:
        c = frappe.db.get_value(
            "Company",
            company,
            ["company_name", "phone_no", "email", "website", "tax_id", "company_logo"],
            as_dict=True,
        )
    except Exception:
        c = None
    if c:
        out["company_name"] = c.get("company_name") or company
        out["phone"] = c.get("phone_no") or ""
        out["email"] = c.get("email") or ""
        out["website"] = c.get("website") or ""
        out["tax_id"] = c.get("tax_id") or ""
        logo = c.get("company_logo") or ""
        if logo and logo.startswith("/"):
            try:
                out["company_logo"] = frappe.utils.get_url().rstrip("/") + logo
            except Exception:
                out["company_logo"] = logo
        else:
            out["company_logo"] = logo
    # Address — pull the company's primary address if present. Defensive
    # because Address doctype might not have a row linked.
    try:
        addr_links = frappe.get_all(
            "Dynamic Link",
            filters={"link_doctype": "Company", "link_name": company, "parenttype": "Address"},
            fields=["parent"],
            limit_page_length=1,
            order_by="modified desc",
        )
        if addr_links:
            addr = frappe.db.get_value(
                "Address",
                addr_links[0]["parent"],
                ["address_line1", "address_line2", "city", "state", "pincode", "country"],
                as_dict=True,
            )
            if addr:
                lines = []
                if addr.get("address_line1"): lines.append(addr["address_line1"])
                if addr.get("address_line2"): lines.append(addr["address_line2"])
                csp = ", ".join(filter(None, [addr.get("city"), addr.get("state"), addr.get("pincode")]))
                if csp: lines.append(csp)
                if addr.get("country"): lines.append(addr["country"])
                out["address_lines"] = lines
    except Exception:
        pass  # Address is optional; an empty list is fine.
    return out


@insight_api()
def get_letterhead(name: str = "", company: str | None = None) -> dict:
    """Return the full Letter Head payload for embedding in exports.

    Two formats served from one call:
      - HTML (header_html, footer_html) for PDF and Print — used as-is by
        embedding into the export's page template.
      - Structured fields (company_name, address_lines, logo_url, contact
        info) for Excel and CSV — where HTML can't render.

    `name` is the Letter Head document name. If empty, returns the
    structured company info with no HTML (the Excel/CSV path still works;
    the PDF path renders without letterhead, which is the honest default
    when the admin chose "Without letterhead").
    """
    _require_read()
    company_fields = _company_contact_fields(company)

    out = {
        "name": "",
        "label": "",
        "header_html": "",
        "footer_html": "",
        "logo_url": company_fields["company_logo"],
        **company_fields,
    }

    if not name or not frappe.db.exists("Letter Head", name):
        return out

    try:
        lh = frappe.db.get_value(
            "Letter Head",
            name,
            ["letter_head_name", "content", "footer", "image"],
            as_dict=True,
        )
    except Exception:
        return out
    if not lh:
        return out

    out["name"] = name
    out["label"] = lh.get("letter_head_name") or name
    out["header_html"] = lh.get("content") or ""
    out["footer_html"] = lh.get("footer") or ""
    # v3.4.6 — image-based Letter Heads (Source = Image): build the header and
    # footer from their images when the HTML is empty, so the footer prints too.
    try:
        extra = frappe.db.get_value("Letter Head", lh.get("name") or name,
                                    ["image", "footer_image", "align", "footer_align"], as_dict=True) or {}
    except Exception:
        extra = {}

    def _img_block(url, align):
        if not url:
            return ""
        a = (align or "Center").lower()
        a = a if a in ("left", "center", "right") else "center"
        return (f'<div style="text-align:{a}"><img src="{frappe.utils.escape_html(url)}" '
                f'style="width:100%;height:auto"></div>')
    if not out["header_html"].strip():
        out["header_html"] = _img_block(extra.get("image"), extra.get("align"))
    if not out["footer_html"].strip():
        out["footer_html"] = _img_block(extra.get("footer_image"), extra.get("footer_align"))

    # Letter Head's own image takes precedence over the Company's logo for
    # the Excel/CSV path — the admin chose this specific letterhead, so
    # its image is what they want.
    lh_image = lh.get("image") or ""
    if lh_image:
        if lh_image.startswith("/"):
            try:
                out["logo_url"] = frappe.utils.get_url().rstrip("/") + lh_image
            except Exception:
                out["logo_url"] = lh_image
        else:
            out["logo_url"] = lh_image
    else:
        # No explicit image field — try to extract from header HTML.
        extracted = _extract_logo_from_html(out["header_html"])
        if extracted:
            out["logo_url"] = extracted

    return out


# ───────────────────────────────────────────────────────────────────────────
# Budget derivation + copy (v1.9.56)
# ───────────────────────────────────────────────────────────────────────────
# Every budget number visible in Insight comes from a real Insight Budget
# Cell document — no more in-memory FY-1 × 1.10 silent computation. These
# endpoints let admins generate / duplicate cells in bulk.


def _derive_basis_year_monthly(
    *,
    report: str,
    basis_year: int,
    rows: list[dict],
    company: str | None,
    cost_center: str | None = None,
    project: str | None = None,
    department: str | None = None,
    branch: str | None = None,
    custom_dimension_fieldname: str | None = None,
    custom_dimension_value: str | None = None,
) -> dict[str, dict[int, float]]:
    """Fetch actual GL monthly amounts for the basis year, with the same
    dimension scope the book carries. Returns {row_key: {month: amount}}.

    Uses execute_report against the basis year. Cells are derived from the
    actuals — not from a prior budget — so the derivation honestly
    reflects what happened in that year.
    """
    doc = _resolve_report_doc(report)
    definition = json.loads(doc.definition_json or "{}")
    flag_to_accounts = load_flag_to_accounts(doc.name)
    dim_filters_safe: dict = {}
    if custom_dimension_fieldname and custom_dimension_value:
        dim_filters_safe = _sanitise_dimension_filters({custom_dimension_fieldname: custom_dimension_value})

    try:
        res = execute_report(
            report_def=definition,
            fiscal_year=basis_year,
            month_from=0,
            month_to=11,
            segment="total",
            cost_center=cost_center,
            project=project,
            department=department,
            branch=branch,
            company=company,
            flag_to_accounts=flag_to_accounts,
            dimension_filters=dim_filters_safe or None,
        )
    except Exception as e:
        frappe.log_error(f"derive_basis_year failed: {e}", "Neotec Insight: budget")
        return {}

    out: dict[str, dict[int, float]] = {}
    for r in (res.get("rows") or []):
        k = r.get("key")
        if not k:
            continue
        # Only source rows have meaningful basis values. Formula rows are
        # computed; deriving them from actuals would double-count if we
        # also derive their inputs. The formula will re-compute at run time.
        if r.get("kind") != "source":
            continue
        out[k] = r.get("monthly") or {}
    return out


def _parse_growth_overrides(raw: str | dict | None) -> dict[str, float]:
    """Parse per-row growth overrides. Accepts a dict or a JSON string.
    Returns {row_key: growth_pct}. Invalid entries silently dropped.
    """
    if not raw:
        return {}
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return {}
    if not isinstance(raw, dict):
        return {}
    out: dict[str, float] = {}
    for k, v in raw.items():
        if not isinstance(k, str):
            continue
        try:
            out[k] = float(v)
        except (TypeError, ValueError):
            continue
    return out


def _resolve_row_growth_pct(
    row: dict,
    rows: list[dict],
    overrides: dict[str, float],
    default_growth_pct: float,
) -> float:
    """Resolve the growth % for a source row. Precedence:
       1. Source row's own override (most specific).
       2. The growth % of the most recent section ABOVE this row, if set.
       3. The book's default growth %.

    The cascade is implemented by walking `rows` from the source row backward
    to find the nearest section header. This means section overrides apply
    to every source row beneath them — until the next section, or until a
    source-row override wins.
    """
    key = row.get("key")
    if key in overrides:
        return overrides[key]
    # Walk back to find the most recent section above this row.
    try:
        idx = next(i for i, r in enumerate(rows) if r.get("key") == key)
    except StopIteration:
        return default_growth_pct
    for r in rows[idx - 1::-1]:
        if r.get("kind") == "section":
            sec_key = r.get("key")
            if sec_key and sec_key in overrides:
                return overrides[sec_key]
            break
    return default_growth_pct


@insight_api(methods=["POST"])
def derive_budget_cells(
    book: str,
    basis_offset: int | str = 1,
    default_growth_pct: float | str = 10.0,
    row_overrides: str | dict | None = None,
    preview: int = 0,
) -> dict:
    """Generate Insight Budget Cell documents for a book by applying a
    growth % to the basis year's actuals.

    Args:
      book: Insight Budget Book name.
      basis_offset: how many years back to read actuals from (1=FY-1, max 5).
      default_growth_pct: base growth (e.g. 10 means × 1.10). Negative OK.
      row_overrides: optional dict {row_key: growth_pct} for per-row /
                     per-section overrides. Section keys cascade to their
                     source rows unless the source row has its own override.
      preview: when 1, returns the proposed cells WITHOUT creating them.
               Lets the UI show a confirmation table before commit.

    Returns:
      {
        "preview": <bool>,
        "cells_created": <int>,
        "cells_replaced": <int>,    # existing cells overwritten
        "basis_year": <int>,
        "growth_summary": [{row_key, label, growth_pct, source}, ...],
        "preview_cells": [{row_key, month, amount}, ...] (only when preview=1)
      }
    """
    _require_write("Insight Budget Book")
    _check_edit_permission()
    book_doc = frappe.get_doc("Insight Budget Book", book)
    report_name = book_doc.report
    report_doc = _resolve_report_doc(report_name)
    fy = cint(book_doc.fiscal_year)

    basis_offset_i = max(1, min(5, cint(basis_offset)))
    basis_year = fy - basis_offset_i
    growth_default = float(default_growth_pct or 0)
    overrides = _parse_growth_overrides(row_overrides)

    definition = json.loads(report_doc.definition_json or "{}")
    rows = definition.get("rows", []) or []

    # Read basis-year actuals with the book's dimension scope honoured.
    cc = book_doc.dimension_value if book_doc.dimension_type == "cost_center" else None
    pj = book_doc.dimension_value if book_doc.dimension_type == "project" else None
    dp = book_doc.dimension_value if book_doc.dimension_type == "department" else None
    br = book_doc.dimension_value if book_doc.dimension_type == "branch" else None
    cd_field = book_doc.custom_dimension_fieldname if book_doc.dimension_type == "custom" else None
    cd_value = book_doc.dimension_value if book_doc.dimension_type == "custom" else None

    basis_by_row = _derive_basis_year_monthly(
        report=report_name,
        basis_year=basis_year,
        rows=rows,
        company=report_doc.company,
        cost_center=cc,
        project=pj,
        department=dp,
        branch=br,
        custom_dimension_fieldname=cd_field,
        custom_dimension_value=cd_value,
    )

    growth_summary: list[dict] = []
    preview_cells: list[dict] = []
    cells_to_write: list[tuple[str, int, float]] = []  # (row_key, month, amount)

    for row in rows:
        if row.get("kind") != "source":
            continue
        rk = row.get("key")
        if not rk:
            continue
        # Determine which growth % applies.
        g_pct = _resolve_row_growth_pct(row, rows, overrides, growth_default)
        # Provenance: source = "row_override" | "section_override" | "default"
        if rk in overrides:
            src = "row_override"
        else:
            src = "default"
            try:
                idx = next(i for i, r in enumerate(rows) if r.get("key") == rk)
                for r in rows[idx - 1::-1]:
                    if r.get("kind") == "section":
                        if r.get("key") in overrides:
                            src = "section_override"
                        break
            except StopIteration:
                pass
        growth_summary.append({
            "row_key": rk,
            "label": row.get("label", rk),
            "growth_pct": g_pct,
            "source": src,
        })
        basis_monthly = basis_by_row.get(rk, {})
        multiplier = 1.0 + (g_pct / 100.0)
        for m in range(12):
            # basis_monthly keys may be ints or stringified ints depending
            # on serialisation; check both. We round to the nearest integer
            # — same precision the legacy fallback used — so derived
            # numbers don't look spuriously precise.
            v = basis_monthly.get(m, basis_monthly.get(str(m), 0.0))
            try:
                derived = round(float(v) * multiplier)
            except (TypeError, ValueError):
                derived = 0
            if derived == 0 and float(v or 0) == 0:
                continue  # don't write cells for zero basis × any growth = 0
            cells_to_write.append((rk, m, float(derived)))
            preview_cells.append({"row_key": rk, "month": m, "amount": float(derived)})

    if cint(preview):
        return {
            "preview": True,
            "cells_created": 0,
            "cells_replaced": 0,
            "basis_year": basis_year,
            "growth_summary": growth_summary,
            "preview_cells": preview_cells,
        }

    # Actual write — replace existing cells on this book for the affected
    # (row, month) tuples. Pre-existing manual entries on rows/months not in
    # the derivation are preserved (e.g. if a row has zero basis, we skip
    # it; if the admin had manually entered something for it, that stays).
    affected_pairs = [(rk, m) for (rk, m, _) in cells_to_write]
    replaced = 0
    if affected_pairs:
        existing = frappe.get_all(
            "Insight Budget Cell",
            filters={"book": book_doc.name},
            fields=["name", "row_key", "month"],
            limit_page_length=0,
        )
        idx = {(e["row_key"], int(e["month"])): e["name"] for e in existing}
        for (rk, m, amt) in cells_to_write:
            existing_name = idx.get((rk, m))
            if existing_name:
                frappe.db.set_value("Insight Budget Cell", existing_name, "amount", amt, update_modified=False)
                replaced += 1
            else:
                cell = frappe.new_doc("Insight Budget Cell")
                cell.book = book_doc.name
                cell.report = report_name
                cell.fiscal_year = fy
                cell.row_key = rk
                cell.month = m
                cell.amount = amt
                # The legacy schema has segment for backward compat.
                cell.segment = "total"
                cell.insert(ignore_permissions=False)
    created = len(cells_to_write) - replaced

    # Persist the derivation config + audit fields on the book so the user
    # can re-derive later with the same settings.
    book_doc.derive_basis_offset = basis_offset_i
    book_doc.derive_default_growth_pct = growth_default
    book_doc.derive_overrides_json = json.dumps(overrides) if overrides else ""
    book_doc.derive_last_run_at = frappe.utils.now()
    book_doc.derive_last_run_count = len(cells_to_write)
    book_doc.save(ignore_permissions=False)
    frappe.db.commit()

    return {
        "preview": False,
        "cells_created": created,
        "cells_replaced": replaced,
        "basis_year": basis_year,
        "growth_summary": growth_summary,
    }


@insight_api(methods=["POST"])
def copy_budget_book(source_book: str, target_fiscal_year: int | str, target_label: str | None = None) -> dict:
    """Duplicate a budget book to a different fiscal year, copying all cells.

    Same report, same dimension scope, new fiscal year. If a book already
    exists for (report, target_fy, dimension), the copy is refused — the
    admin should derive into the existing book or pick a different target.

    Returns: {name: <new_book_name>, cells_copied: <int>}
    """
    _check_edit_permission()
    src = frappe.get_doc("Insight Budget Book", source_book)
    target_fy = cint(target_fiscal_year)
    if not target_fy:
        frappe.throw("target_fiscal_year is required.")
    if target_fy == cint(src.fiscal_year):
        frappe.throw("Target fiscal year must differ from the source book's year.")

    # Check for an existing book on the same (report, target_fy, dimension).
    conflict_filters = {
        "report": src.report,
        "fiscal_year": target_fy,
        "dimension_type": src.dimension_type,
        "dimension_value": src.dimension_value or "",
    }
    if src.dimension_type == "custom":
        conflict_filters["custom_dimension_fieldname"] = src.custom_dimension_fieldname or ""
    conflict = frappe.db.exists("Insight Budget Book", conflict_filters)
    if conflict:
        frappe.throw(
            f"A book already exists for FY{target_fy} on this scope ({conflict}). "
            "Edit or derive into that book instead, or delete it first."
        )

    # Build the new book.
    new = frappe.new_doc("Insight Budget Book")
    new.report = src.report
    new.fiscal_year = target_fy
    new.dimension_type = src.dimension_type
    new.dimension_value = src.dimension_value
    new.custom_dimension_fieldname = src.custom_dimension_fieldname
    new.label = target_label or f"{src.label} — FY{target_fy}"
    new.label_is_custom = 1
    new.status = "draft"
    new.is_primary_axis_book = src.is_primary_axis_book
    new.derive_basis_offset = src.derive_basis_offset
    new.derive_default_growth_pct = src.derive_default_growth_pct
    new.derive_overrides_json = src.derive_overrides_json
    new.insert(ignore_permissions=False)

    # Copy cells.
    cells = frappe.get_all(
        "Insight Budget Cell",
        filters={"book": src.name},
        fields=["row_key", "month", "amount", "segment"],
        limit_page_length=0,
    )
    for c in cells:
        cc = frappe.new_doc("Insight Budget Cell")
        cc.book = new.name
        cc.report = src.report
        cc.fiscal_year = target_fy
        cc.row_key = c["row_key"]
        cc.month = c["month"]
        cc.amount = c["amount"]
        cc.segment = c.get("segment") or "total"
        cc.insert(ignore_permissions=False)
    frappe.db.commit()

    return {"name": new.name, "cells_copied": len(cells)}


# ─── Combo view dispatcher (v1.9.63) ─────────────────────────────────────


@insight_api()
def run_combo_report(
    report: str,
    dim1: str,
    dim2: str,
    fiscal_year: int | None = None,
    month_from: int = 0,
    month_to: int = 11,
    company: str | None = None,
    as_of_date: str | None = None,
    from_date: str | None = None,
    cost_center: str | list | None = None,
    project: str | list | None = None,
    department: str | list | None = None,
    branch: str | list | None = None,
    finance_book: str | None = None,
    dimension_filters: str | dict | None = None,
    fy_start_month_override: int | None = None,
    period_mode: str = "fiscal_year",
    period_from_date: str | None = None,
    period_to_date: str | None = None,
    use_cache: int = 1,
) -> dict:
    """v1.9.63 — combo view dispatcher.

    Takes a report name + two dimensions, detects the report type, and
    dispatches to the appropriate engine path. P&L reports use the
    flow-based combo (sum of activity over date range). TB and BS use
    the balance-based combo (closing balance as of date).

    Frontend doesn't need to know which engine ran — same response shape
    in all cases. The two dimensions are validated against the
    discovered dimension whitelist before any SQL runs.

    Returns:
        {
            "report": {name, report_name, slug},
            "view": "combo",
            "dimensions_picked": [dim1, dim2],
            "rows": [{row_key, row_label, tuple, value}, ...],
            "filters": {...},  # echoed so frontend can render header
            "performance": {execution_ms, cache_hit}
        }
    """
    _require_read()
    doc = _resolve_report_doc(report)
    report_type = (getattr(doc, "report_type", "pnl") or "pnl").lower()

    # Validate both dimensions against the configured set. Reject anything
    # not on the whitelist before any SQL gets built — this is the
    # injection-safety boundary.
    valid_dims = _all_valid_dimension_fieldnames()
    for d in (dim1, dim2):
        if not d or d not in valid_dims:
            frappe.throw(f"Invalid dimension '{d}' for combo view.")
    if dim1 == dim2:
        frappe.throw("Combo view requires two different dimensions.")

    # Sanitise native and custom dim filters at the boundary.
    cc = _normalise_dim_param(cost_center)
    pj = _normalise_dim_param(project)
    dp = _normalise_dim_param(department)
    br = _normalise_dim_param(branch)
    dim_filters_safe = _sanitise_dimension_filters(dimension_filters)
    # Resolve fy_start override (1-12, else None).
    fy_override = None
    if fy_start_month_override is not None:
        try:
            _m = int(fy_start_month_override)
            if 1 <= _m <= 12:
                fy_override = _m
        except (TypeError, ValueError):
            pass

    # v1.9.65 — period mode for combo too. Date-range combo means
    # "sum activity in this date range, grouped by (dim1, dim2)" — no FY
    # involved. Only applies to P&L combo path; balance combo uses
    # as_of_date which is already date-driven.
    pm = period_mode if period_mode in ("fiscal_year", "date_range") else "fiscal_year"
    pfd = period_from_date if pm == "date_range" else None
    ptd = period_to_date if pm == "date_range" else None

    cache_key = _execution_cache_key(
        report_name=doc.name, user=frappe.session.user,
        kind="combo", report_type=report_type,
        dim1=dim1, dim2=dim2,
        fiscal_year=fiscal_year, month_from=month_from, month_to=month_to,
        company=company or doc.company or "",
        as_of_date=as_of_date or "", from_date=from_date or "",
        cost_center=sorted(cc) if cc else cc,
        project=sorted(pj) if pj else pj,
        department=sorted(dp) if dp else dp,
        branch=sorted(br) if br else br,
        finance_book=finance_book or "",
        dim_filters=json.dumps(dim_filters_safe, sort_keys=True, default=str),
        fy_override=fy_override,
        period_mode=pm,
        period_from_date=pfd,
        period_to_date=ptd,
    )
    if cint(use_cache):
        cached = frappe.cache().get_value(cache_key)
        if isinstance(cached, dict):
            cached["cache_hit"] = True
            return cached

    started = time.perf_counter()

    if report_type in ("trial_balance", "balance_sheet", "pnl_statement"):
        from neotec_insight.neotec_insight.utils.balance_execution import (
            run_balance_combo_engine, _load_chart_of_accounts,
        )
        eff_company = company or doc.company
        if not eff_company:
            frappe.throw("company is required for balance-based combo.")
        coa = _load_chart_of_accounts(eff_company)
        root_types = None
        combo_from = from_date
        combo_asof = as_of_date
        if report_type == "balance_sheet":
            root_types = ["Asset", "Liability", "Equity"]
        elif report_type == "pnl_statement":
            # The dedicated P&L statement has no flag-based row tree, so it
            # uses the account-based engine like TB/BS — but as *period flow*
            # over the chosen date range (Income/Expense only).
            root_types = ["Income", "Expense"]
            combo_from = pfd or from_date
            combo_asof = ptd or as_of_date
        if not combo_asof:
            frappe.throw("as_of_date (or period_to_date) is required for combo.")
        # Dept/Branch fold into dimension_filters for balance engine —
        # matches how run_trial_balance / run_balance_sheet construct it.
        dim_filters_eff = dict(dim_filters_safe)
        if dp:
            dim_filters_eff["department"] = dp
        if br:
            dim_filters_eff["branch"] = br
        result = run_balance_combo_engine(
            company=eff_company,
            as_of_date=combo_asof,
            from_date=combo_from,
            dim1=dim1, dim2=dim2,
            coa=coa,
            root_types=root_types,
            cost_center=cc,
            project=pj,
            finance_book=finance_book,
            dimension_filters=dim_filters_eff,
        )
    else:
        # P&L family — pnl, pnl_statement, or anything else.
        from neotec_insight.neotec_insight.utils.execution import execute_combo_report
        fy = cint(fiscal_year)
        # v1.9.65 — in date_range mode FY is irrelevant. In fiscal_year
        # mode it's required.
        if pm == "fiscal_year" and not fy:
            frappe.throw("fiscal_year is required for P&L combo in fiscal_year mode.")
        if pm == "date_range" and not (pfd and ptd):
            frappe.throw("period_from_date and period_to_date are required in date_range mode.")
        mf = max(0, min(cint(month_from), 11))
        mt = max(mf, min(cint(month_to), 11))
        flag_to_accounts = load_flag_to_accounts(doc.name)
        definition = json.loads(doc.definition_json or "{}")
        result = execute_combo_report(
            report_def=definition,
            fiscal_year=fy,
            month_from=mf, month_to=mt,
            dim1=dim1, dim2=dim2,
            cost_center=cc, project=pj,
            department=dp, branch=br,
            company=company or doc.company,
            flag_to_accounts=flag_to_accounts,
            dimension_filters=dim_filters_safe,
            fy_start_month_override=fy_override,
            period_mode=pm,
            period_from_date=pfd,
            period_to_date=ptd,
        )

    elapsed_ms = int((time.perf_counter() - started) * 1000)

    payload = {
        "report": {
            "name": doc.name,
            "report_name": doc.report_name,
            "slug": doc.slug,
            "report_type": report_type,
        },
        "view": result["view"],
        "dimensions_picked": result["dimensions_picked"],
        "rows": result["rows"],
        "filters": {
            "dim1": dim1, "dim2": dim2,
            "fiscal_year": fiscal_year,
            "month_from": month_from, "month_to": month_to,
            "company": company or doc.company,
            "as_of_date": as_of_date,
            "from_date": from_date,
            "cost_center": cc, "project": pj,
            "department": dp, "branch": br,
            "finance_book": finance_book,
            "dimension_filters": dim_filters_safe,
            "fy_start_month_override": fy_override,
            "period_mode": pm,
            "period_from_date": pfd,
            "period_to_date": ptd,
        },
        "performance": {
            "execution_ms": elapsed_ms,
            "cache_hit": False,
        },
    }

    if cint(use_cache):
        frappe.cache().set_value(cache_key, payload, expires_in_sec=900)
    return payload


# ─── Multi-period TB/BS (v1.9.63) ────────────────────────────────────────


@insight_api()
def run_trial_balance_multi_period(
    report: str,
    company: str,
    fiscal_year: str | int,
    granularity: str = "quarter",
    cost_center: str | list | None = None,
    project: str | list | None = None,
    department: str | list | None = None,
    branch: str | list | None = None,
    root_types: str | list[str] | None = None,
    finance_book: str | None = None,
    dimension_filters: str | dict | None = None,
    show_group_accounts: int = 1,
    show_zero_values: int = 0,
    presentation_currency: str | None = None,
    fy_start_month_override: int | None = None,
    use_cache: int = 1,
) -> dict:
    """Trial Balance with multiple period columns instead of one as-of date.

    v1.9.63 — for evolution-over-time views. `granularity` controls the
    column structure:
      - 'month'   → 12 columns, one closing balance per month-end
      - 'quarter' → 4 columns (Q1/Q2/Q3/Q4 closing)
      - 'half'    → 2 columns (H1/H2 closing)
      - 'year'    → 1 column (year-end closing)

    All closing balances are cumulative from time zero to the period
    boundary — they reflect the account's position AT that moment in time,
    not the period's activity. For period-activity views, use the
    standard run_trial_balance endpoint.

    The response shape:
        {
            "report": {...},
            "filters": {...},
            "periods": [
                {"key": "m1", "label": "Jan", "end_date": "2025-01-31"},
                ...
            ],
            "accounts": [
                {
                    "name": "1100 - Cash",
                    "account_name": "Cash",
                    "root_type": "Asset",
                    "balances": {"m1": 12000.0, "m2": 15300.0, ...}
                },
                ...
            ],
            "performance": {...}
        }
    """
    _require_read()
    from neotec_insight.neotec_insight.utils.balance_execution import (
        run_multi_period_balance, _load_chart_of_accounts,
    )
    from neotec_insight.neotec_insight.utils.fiscal_year import (
        fy_month_range_to_date_range,
        format_fy_label, get_company_fy_start_month,
    )

    doc = _resolve_report_doc(report)
    if not company:
        frappe.throw("company is required.")

    granularity = (granularity or "quarter").strip().lower()
    if granularity not in ("month", "quarter", "half", "year"):
        frappe.throw(f"Invalid granularity '{granularity}'. Use month/quarter/half/year.")

    fy = cint(fiscal_year)

    # Normalise dim filters.
    cc = _normalise_dim_param(cost_center)
    pj = _normalise_dim_param(project)
    dp = _normalise_dim_param(department)
    br = _normalise_dim_param(branch)
    dim_filters_safe = _sanitise_dimension_filters(dimension_filters)
    rt_list = _parse_root_types(root_types)
    # Fold dept/branch into the dim_filters payload — consistent with
    # the single-period TB endpoint.
    if dp:
        dim_filters_safe = {**dim_filters_safe, "department": dp}
    if br:
        dim_filters_safe = {**dim_filters_safe, "branch": br}

    fy_override = None
    if fy_start_month_override is not None:
        try:
            _m = int(fy_start_month_override)
            if 1 <= _m <= 12:
                fy_override = _m
        except (TypeError, ValueError):
            pass

    cache_key = _execution_cache_key(
        report_name=doc.name, user=frappe.session.user,
        kind="tb_multi_period", company=company, fy=fy,
        granularity=granularity,
        cost_center=sorted(cc) if cc else cc,
        project=sorted(pj) if pj else pj,
        root_types=",".join(rt_list) if rt_list else "",
        finance_book=finance_book or "",
        dim_filters=json.dumps(dim_filters_safe, sort_keys=True, default=str),
        sga=cint(show_group_accounts), szv=cint(show_zero_values),
        pc=presentation_currency or "",
        fy_override=fy_override,
    )
    if cint(use_cache):
        cached = frappe.cache().get_value(cache_key)
        if isinstance(cached, dict):
            cached["cache_hit"] = True
            return cached

    started = time.perf_counter()

    # Build the period boundary list. Each period is (key, end_date_iso).
    # End dates are computed via fy_month_range_to_date_range which honours
    # company FY orientation and any override.
    periods: list[dict] = []
    if granularity == "month":
        # 12 month-end boundaries.
        for m in range(12):
            _, end_d = fy_month_range_to_date_range(
                company, fy, 0, m, fy_start_month_override=fy_override
            )
            # Label — use the company-aware month abbreviation.
            from neotec_insight.neotec_insight.utils.periods import _month_label_for_fy_index
            label = _month_label_for_fy_index(company, m, fy_start_month_override=fy_override)
            periods.append({"key": f"m{m}", "label": label, "end_date": end_d.isoformat()})
    elif granularity == "quarter":
        for q in range(4):
            last_month = (q + 1) * 3 - 1  # 2, 5, 8, 11
            _, end_d = fy_month_range_to_date_range(
                company, fy, 0, last_month, fy_start_month_override=fy_override
            )
            periods.append({"key": f"q{q + 1}", "label": f"Q{q + 1}", "end_date": end_d.isoformat()})
    elif granularity == "half":
        for h in range(2):
            last_month = (h + 1) * 6 - 1  # 5, 11
            _, end_d = fy_month_range_to_date_range(
                company, fy, 0, last_month, fy_start_month_override=fy_override
            )
            periods.append({"key": f"h{h + 1}", "label": f"H{h + 1}", "end_date": end_d.isoformat()})
    else:  # year
        _, end_d = fy_month_range_to_date_range(
            company, fy, 0, 11, fy_start_month_override=fy_override
        )
        periods.append({"key": "y", "label": "Year-End", "end_date": end_d.isoformat()})

    # Load chart of accounts; constrain by root_types if BS or specified.
    coa = _load_chart_of_accounts(company)
    if rt_list:
        coa = [a for a in coa if (a.get("root_type") or "") in set(rt_list)]
    leaf_accounts = [a for a in coa if not a.get("is_group")]
    leaf_names = [a["name"] for a in leaf_accounts]

    # One query, all period boundaries — the SUM(CASE WHEN...) trick.
    boundaries = [(p["key"], p["end_date"]) for p in periods]
    raw = run_multi_period_balance(
        company=company,
        period_boundaries=boundaries,
        accounts=leaf_names,
        cost_center=cc, project=pj,
        finance_book=finance_book,
        dimension_filters=dim_filters_safe,
    )

    # Sign-correct per root_type — Asset/Expense debit-positive (raw),
    # Liability/Equity/Income credit-positive (flip).
    accounts_out: list[dict] = []
    for a in leaf_accounts:
        acc_name = a["name"]
        rt = a.get("root_type") or ""
        bal = raw.get(acc_name, {})
        # Skip all-zero accounts when show_zero_values is off.
        if not show_zero_values and not any(v for v in bal.values()):
            continue
        flip = -1 if rt in ("Liability", "Equity", "Income") else 1
        signed = {pk: flip * flt(v) for pk, v in bal.items()}
        accounts_out.append({
            "name": acc_name,
            "account_name": a.get("account_name") or acc_name,
            "root_type": rt,
            "account_currency": a.get("account_currency"),
            "balances": signed,
        })

    # Group totals — optional, computed by aggregating leaf children.
    if cint(show_group_accounts):
        group_accounts = [a for a in coa if a.get("is_group")]
        # Naive aggregation: any account whose `parent_account` is the
        # group sums into it. For deeper hierarchies the frontend
        # computes group rollups; we just emit group rows so they're
        # available. The leaves we computed above are the source.
        leaf_by_parent: dict[str, list[str]] = {}
        for a in leaf_accounts:
            p = a.get("parent_account") or ""
            leaf_by_parent.setdefault(p, []).append(a["name"])
        # Build a recursive descendant set per group.
        def descendants_of(name: str) -> list[str]:
            out: list[str] = list(leaf_by_parent.get(name, []))
            for g in group_accounts:
                if g.get("parent_account") == name:
                    out.extend(descendants_of(g["name"]))
            return out
        for g in group_accounts:
            kids = descendants_of(g["name"])
            if not kids:
                continue
            agg: dict[str, float] = {}
            for pk in (p["key"] for p in periods):
                agg[pk] = sum(raw.get(k, {}).get(pk, 0.0) for k in kids)
            if not show_zero_values and not any(agg.values()):
                continue
            rt = g.get("root_type") or ""
            flip = -1 if rt in ("Liability", "Equity", "Income") else 1
            signed = {pk: flip * v for pk, v in agg.items()}
            accounts_out.append({
                "name": g["name"],
                "account_name": g.get("account_name") or g["name"],
                "root_type": rt,
                "account_currency": g.get("account_currency"),
                "is_group": 1,
                "balances": signed,
            })

    payload = {
        "report": {
            "name": doc.name,
            "report_name": doc.report_name,
            "slug": doc.slug,
            "report_type": getattr(doc, "report_type", "trial_balance"),
        },
        "filters": {
            "company": company,
            "fiscal_year": fy,
            "granularity": granularity,
            "cost_center": cc, "project": pj,
            "department": dp, "branch": br,
            "root_types": rt_list,
            "finance_book": finance_book,
            "dimension_filters": dim_filters_safe,
            "show_group_accounts": cint(show_group_accounts),
            "show_zero_values": cint(show_zero_values),
            "presentation_currency": presentation_currency,
            "fy_start_month_override": fy_override,
            "fy_label": format_fy_label(company, fy, fy_start_month_override=fy_override),
            "fy_start_month": get_company_fy_start_month(company, override=fy_override),
        },
        "periods": periods,
        "accounts": accounts_out,
        "performance": {
            "execution_ms": int((time.perf_counter() - started) * 1000),
            "cache_hit": False,
        },
    }

    if cint(use_cache):
        frappe.cache().set_value(cache_key, payload, expires_in_sec=900)
    return payload


@insight_api()
def run_balance_sheet_multi_period(
    report: str,
    company: str,
    fiscal_year: str | int,
    granularity: str = "quarter",
    cost_center: str | list | None = None,
    project: str | list | None = None,
    department: str | list | None = None,
    branch: str | list | None = None,
    finance_book: str | None = None,
    dimension_filters: str | dict | None = None,
    show_group_accounts: int = 1,
    show_zero_values: int = 0,
    presentation_currency: str | None = None,
    fy_start_month_override: int | None = None,
    use_cache: int = 1,
) -> dict:
    """Balance Sheet with multiple period columns.

    v1.9.63 — same engine as run_trial_balance_multi_period but root_types
    constrained to Asset / Liability / Equity. Delegated so callers can
    use the more semantic endpoint name and we have one place to extend
    if BS-specific behaviour diverges later (e.g. unclosed-P&L roll-in).
    """
    _require_read()
    return run_trial_balance_multi_period(
        report=report,
        company=company,
        fiscal_year=fiscal_year,
        granularity=granularity,
        cost_center=cost_center, project=project,
        department=department, branch=branch,
        root_types=["Asset", "Liability", "Equity"],
        finance_book=finance_book,
        dimension_filters=dimension_filters,
        show_group_accounts=show_group_accounts,
        show_zero_values=show_zero_values,
        presentation_currency=presentation_currency,
        fy_start_month_override=fy_start_month_override,
        use_cache=use_cache,
    )


@insight_api(methods=["POST"])
def create_taccount_variant(report: str | None = None):
    """v2.36.1 — one-click T-format copy of an existing vertical P&L.

    Clones the report definition, sets presentation_format='t_account' and
    auto-classifies every row's t_side from the vertical structure:
    revenue sections → Trading credit ("Other …" income → P&L credit),
    cost-of-sales sections → Trading debit, remaining expense sections →
    P&L debit, the gross-profit formula → GP balancer, the net-profit/income
    formula → NP balancer, other total formulas excluded (the T view computes
    its own side totals). The copy is fully editable afterwards — the
    heuristics are a starting point, not a cage."""
    import json as _json
    import re as _re

    if not report or not frappe.db.exists("Insight Report Definition", report):
        frappe.throw(_("Report not found."))
    if not frappe.has_permission("Insight Report Definition", "create"):
        frappe.throw(_("Not permitted."))
    src = frappe.get_doc("Insight Report Definition", report)
    definition = _json.loads(src.definition_json or "{}")
    rows = definition.get("rows") or []

    REV = _re.compile(r"revenue|sales|income|turnover|إيراد", _re.I)
    DIRECT = _re.compile(r"cost of|cogs|direct|purchase|consum|تكلفة", _re.I)
    OTHER = _re.compile(r"other|misc|أخرى", _re.I)
    GP = _re.compile(r"gross\s*profit|مجمل", _re.I)
    NP = _re.compile(r"net\s*(profit|income|loss)|صافي", _re.I)

    section_mode = None  # 'trading_cr' | 'trading_dr' | 'pl_dr'
    for row in rows:
        kind = row.get("kind")
        label = row.get("label") or ""
        if kind == "section":
            if DIRECT.search(label):
                section_mode = "trading_dr"
            elif REV.search(label):
                section_mode = "trading_cr"
            else:
                section_mode = "pl_dr"
            row["t_side"] = ""
        elif kind == "source":
            if section_mode == "trading_cr":
                row["t_side"] = "credit_pl" if OTHER.search(label) else "credit_trading"
            elif section_mode == "trading_dr":
                row["t_side"] = "debit_trading"
            else:
                row["t_side"] = "credit_pl" if REV.search(label) and OTHER.search(label) else "debit_pl"
        elif kind == "formula":
            key = row.get("key") or ""
            if GP.search(label) or key == "gross_profit":
                row["t_side"] = "gp_balancer"
            elif NP.search(label) or key in ("net_profit", "net_income"):
                row["t_side"] = "np_balancer"
            else:
                row["t_side"] = ""

    new = frappe.copy_doc(src)
    new.report_name = f"{src.report_name} (T-Format)"
    base_slug = f"{src.slug or frappe.scrub(src.report_name)}-t"
    slug = base_slug
    i = 2
    while frappe.db.exists("Insight Report Definition", {"slug": slug}):
        slug = f"{base_slug}{i}"
        i += 1
    new.slug = slug
    new.presentation_format = "t_account"
    new.definition_json = _json.dumps(definition)
    new.insert(ignore_permissions=True)
    frappe.db.commit()
    mapped = sum(1 for r in rows if r.get("t_side"))
    return {"name": new.name, "report_name": new.report_name, "slug": new.slug,
            "rows_classified": mapped, "rows_total": len(rows)}


@insight_api()
def coverage_check(report: str, company: str | None = None, fiscal_year: int | None = None):
    """v2.44.0 — Noor's checkup: every Income/Expense leaf in the chart vs the
    accounts actually mapped into this report's rows. Unmapped accounts are
    exactly the mismatch between the native P&L and the Insight report —
    returned with their type and FY value so they can be assigned to a row."""
    doc = _resolve_report_doc(report)
    company = company or doc.company
    fy = cint(fiscal_year) if fiscal_year else None
    if not frappe.has_permission("GL Entry", "read"):
        frappe.throw(_("Not permitted."))

    coa = frappe.get_all("Account",
                         filters={"company": company, "is_group": 0,
                                  "root_type": ["in", ["Income", "Expense"]]},
                         fields=["name", "account_name", "account_number", "root_type"],
                         limit_page_length=0)

    # accounts mapped into ANY row of this report (group bindings expanded)
    mapped: set[str] = set()
    lr = {a["name"]: a for a in frappe.get_all("Account",
                                               filters={"company": company},
                                               fields=["name", "lft", "rgt", "is_group"],
                                               limit_page_length=0)}
    for m in frappe.get_all("Account Flag Mapping", filters={"report": doc.name},
                            fields=["account", "is_group_binding"], limit_page_length=0):
        acc = m["account"]
        if m.get("is_group_binding") and acc in lr:
            l, r = lr[acc]["lft"], lr[acc]["rgt"]
            for n, info in lr.items():
                if not info["is_group"] and info["lft"] > l and info["rgt"] < r:
                    mapped.add(n)
        else:
            mapped.add(acc)

    missing = [a for a in coa if a["name"] not in mapped]
    values: dict[str, float] = {}
    if missing and fy:
        try:
            from neotec_insight.neotec_insight.utils.fiscal_year import fy_month_range_to_date_range
            ds, de = fy_month_range_to_date_range(company, fy, 0, 11)
            rows = frappe.db.sql(
                """SELECT account, SUM(credit - debit) AS amt
                   FROM `tabGL Entry`
                   WHERE company=%(c)s AND is_cancelled=0
                     AND voucher_type != 'Period Closing Voucher'
                     AND account IN %(a)s
                     AND posting_date BETWEEN %(f)s AND %(t)s
                   GROUP BY account""",
                {"c": company, "a": tuple(x["name"] for x in missing), "f": ds, "t": de},
                as_dict=True)
            values = {r["account"]: flt(r["amt"], 2) for r in rows}
        except Exception:
            frappe.log_error(frappe.get_traceback(), "coverage_check value pass failed")

    out = []
    for a in missing:
        v = values.get(a["name"], 0.0)
        out.append({"account": a["name"], "account_name": a["account_name"],
                    "account_number": a.get("account_number") or "",
                    "root_type": a["root_type"],
                    "amount": v if a["root_type"] == "Income" else flt(-v, 2)})
    out.sort(key=lambda x: (x["root_type"], -abs(x["amount"])))
    rows_opts = [{"key": r.get("key"), "label": r.get("label"), "flag": r.get("flag")}
                 for r in json.loads(doc.definition_json or "{}").get("rows", [])
                 if r.get("kind") == "source"]
    return {"company": company, "total_pl_accounts": len(coa), "mapped": len(coa) - len(missing),
            "missing": out, "missing_value_income": flt(sum(x["amount"] for x in out if x["root_type"] == "Income"), 2),
            "missing_value_expense": flt(sum(x["amount"] for x in out if x["root_type"] == "Expense"), 2),
            "rows": rows_opts}



# The shell header shows the company the operator is actually reporting on —
# its name and its logo — so a printed pack and the screen it came from can be
# matched at a glance. ERPNext's Company master carries `company_logo`, but a
# freshly-provisioned site usually has none; `set_company_logo` is the
# provision for that, writing an uploaded file back to the master so every
# report picks it up without per-machine configuration.


# ── v2.91.0: areas moved to their own modules, re-exported here so every
# endpoint keeps its `neotec_insight.neotec_insight.api.report.<name>` address
# (the screen, desk scripts and saved links all use it).
from neotec_insight.neotec_insight.api.brand import (  # noqa: E402,F401
    _abs_file_url, company_brand, set_company_logo,
)
from neotec_insight.neotec_insight.api.config_backup import (  # noqa: E402,F401
    _app_version, check_config_backup_coverage, config_areas, config_section_counts,
    export_configuration, import_configuration,
)


# ── v2.92.0: areas moved to their own modules (re-exported for the same addresses).
from neotec_insight.neotec_insight.api.saved_dashboards import (  # noqa: E402,F401
    list_dashboards,
    get_dashboard,
    save_dashboard,
    delete_dashboard,
    _resolve_dashboard_doc,
)
from neotec_insight.neotec_insight.api.liquidity import (  # noqa: E402,F401
    get_liquidity,
    _apply_stress_to_projection,
    get_sensitivity_scenario,
    get_sensitivity_tornado,
)
from neotec_insight.neotec_insight.api.analytics import (  # noqa: E402,F401
    get_financial_ratios,
    get_rolling_12,
    get_fragility_radar,
    _hhi,
    _concentration_block,
    get_multi_year_trend,
    _build_trend_synthesis,
)
from neotec_insight.neotec_insight.api.variance_notes import (  # noqa: E402,F401
    list_variance_notes,
    save_variance_note,
)
from neotec_insight.neotec_insight.api.group_view import (  # noqa: E402,F401
    list_group_companies,
    _avg_rate_for_month,
    get_group_dashboard,
)
from neotec_insight.neotec_insight.api.equity import (  # noqa: E402,F401
    _list_equity_components_ordered,
    _opening_movement_type_names,
    list_equity_components,
    list_equity_movement_types,
    get_equity_movement,
    save_equity_movement,
    delete_equity_movement,
)
