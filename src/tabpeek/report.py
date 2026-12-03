"""Standalone dark-mode HTML profile report & SQL/JSON Schema exporters for tabpeek."""
from __future__ import annotations

import html
from typing import Any

from .engine import TableProfile


def _duck_to_json_type(dtype: str) -> str:
    up = dtype.upper()
    if any(k in up for k in ("INT", "BIGINT", "SMALLINT", "TINYINT", "HUGEINT")):
        return "integer"
    if any(k in up for k in ("DOUBLE", "FLOAT", "DECIMAL", "REAL", "NUMERIC")):
        return "number"
    if "BOOL" in up:
        return "boolean"
    return "string"


def render_schema_sql(prof: TableProfile, *, table_name: str = "data") -> str:
    """Emit a portable CREATE TABLE IF NOT EXISTS DDL statement inferred from the profile."""
    safe_table = "".join(ch if (ch.isalnum() or ch == "_") else "_" for ch in table_name) or "data"
    col_defs: list[str] = []
    for col in prof.columns:
        safe_col = col.name.replace('"', '""')
        not_null = " NOT NULL" if col.null_count == 0 and prof.row_count > 0 else ""
        col_defs.append(f'  "{safe_col}" {col.dtype}{not_null}')
    body = ",\n".join(col_defs)
    return f"CREATE TABLE IF NOT EXISTS {safe_table} (\n{body}\n);\n"


def render_schema_json(prof: TableProfile) -> dict[str, Any]:
    """Emit a JSON Schema (Draft 2020-12) inferred from the dataset profile."""
    props: dict[str, Any] = {}
    required: list[str] = []
    for col in prof.columns:
        jtype = _duck_to_json_type(col.dtype)
        if col.null_count > 0:
            props[col.name] = {"type": [jtype, "null"]}
        else:
            props[col.name] = {"type": jtype}
            if prof.row_count > 0:
                required.append(col.name)
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": prof.table_name or prof.path,
        "type": "object",
        "properties": props,
        "required": required,
        "additionalProperties": False,
    }


def render_profile_html(prof: TableProfile) -> str:
    """Render a zero-dependency standalone dark-mode HTML data profile report."""
    esc = html.escape
    col_rows: list[str] = []
    for col in prof.columns:
        null_cls = "warn" if col.null_pct >= 10 else "ok"
        minmax = f"{col.min_val or '-'} .. {col.max_val or '-'}"
        detail = (
            f"mean={col.mean_val}"
            if col.is_numeric and col.mean_val is not None
            else ", ".join(f"{v} ({c})" for v, c in col.top_values[:2]) or "-"
        )
        dist = col.sparkline if col.is_numeric and col.sparkline else "-"
        col_rows.append(
            f"<tr><td><strong>{esc(col.name)}</strong></td>"
            f"<td><code>{esc(col.dtype)}</code></td>"
            f"<td class='{null_cls}'>{col.null_pct}%</td>"
            f"<td>{col.unique_count:,}</td>"
            f"<td>{esc(minmax)}</td>"
            f"<td>{esc(detail)}</td>"
            f"<td class='spark'>{esc(dist)}</td></tr>"
        )

    sample_head = "".join(f"<th>{esc(c.name)}</th>" for c in prof.columns)
    sample_body_rows: list[str] = []
    for row in prof.sample_rows[:10]:
        cells = "".join(f"<td>{esc(str(row.get(c.name, '')))}</td>" for c in prof.columns)
        sample_body_rows.append(f"<tr>{cells}</tr>")

    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>tabpeek — {esc(prof.path)}</title>"
        "<style>"
        "body{background:#0b1020;color:#e5e7eb;font-family:system-ui,-apple-system,sans-serif;max-width:1080px;margin:2rem auto;padding:0 1.2rem}"
        "h1{color:#38bdf8;margin-bottom:.25rem} .meta{color:#9ca3af;margin-bottom:1.5rem}"
        "table{width:100%;border-collapse:collapse;margin:1rem 0 2rem;font-size:.92rem}"
        "th,td{border-bottom:1px solid #1f2937;padding:.55rem .6rem;text-align:left}"
        "th{color:#7dd3fc;background:#111827} .warn{color:#f87171;font-weight:600} .ok{color:#34d399}"
        ".spark{font-family:ui-monospace,monospace;color:#4ade80;letter-spacing:1px}"
        "</style></head><body>"
        f"<h1>tabpeek Data Profile</h1>"
        f"<div class='meta'><strong>{esc(prof.path)}</strong> &middot; {esc(prof.fmt.upper())} &middot; "
        f"{prof.row_count:,} rows &times; {prof.col_count} cols &middot; {prof.size_bytes:,} B</div>"
        "<h2>Schema &amp; Distribution</h2>"
        "<table><thead><tr><th>Column</th><th>Type</th><th>Null %</th><th>Unique</th><th>Min / Max</th><th>Mean / Top</th><th>Distribution</th></tr></thead>"
        f"<tbody>{''.join(col_rows)}</tbody></table>"
        "<h2>Sample Rows</h2>"
        f"<table><thead><tr>{sample_head}</tr></thead><tbody>{''.join(sample_body_rows)}</tbody></table>"
        "</body></html>\n"
    )
