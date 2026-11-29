from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .engine import ColumnProfile, TableProfile, profile_table


@dataclass
class ColumnDrift:
    name: str
    status: str  # added | removed | type-changed | drift | unchanged
    old_type: str | None
    new_type: str | None
    old_null_pct: float | None
    new_null_pct: float | None
    old_mean: float | None
    new_mean: float | None


@dataclass
class TableDiff:
    old_path: str
    new_path: str
    old_rows: int
    new_rows: int
    row_delta: int
    added_columns: list[str]
    removed_columns: list[str]
    type_changes: list[tuple[str, str, str]]
    column_drifts: list[ColumnDrift]


def diff_tables(
    old_path: str | Path,
    new_path: str | Path,
    *,
    table: str | None = None,
) -> TableDiff:
    old_prof: TableProfile = profile_table(old_path, table=table, sample_limit=1)
    new_prof: TableProfile = profile_table(new_path, table=table, sample_limit=1)

    old_map: dict[str, ColumnProfile] = {c.name: c for c in old_prof.columns}
    new_map: dict[str, ColumnProfile] = {c.name: c for c in new_prof.columns}

    all_cols = list(dict.fromkeys([c.name for c in old_prof.columns] + [c.name for c in new_prof.columns]))
    added: list[str] = []
    removed: list[str] = []
    type_changes: list[tuple[str, str, str]] = []
    drifts: list[ColumnDrift] = []

    for col in all_cols:
        oc = old_map.get(col)
        nc = new_map.get(col)
        if oc is None and nc is not None:
            added.append(col)
            drifts.append(
                ColumnDrift(col, "added", None, nc.dtype, None, nc.null_pct, None, nc.mean_val)
            )
        elif nc is None and oc is not None:
            removed.append(col)
            drifts.append(
                ColumnDrift(col, "removed", oc.dtype, None, oc.null_pct, None, oc.mean_val, None)
            )
        elif oc is not None and nc is not None:
            if oc.dtype != nc.dtype:
                type_changes.append((col, oc.dtype, nc.dtype))
                status = "type-changed"
            elif abs(oc.null_pct - nc.null_pct) >= 1.0 or (
                oc.mean_val is not None
                and nc.mean_val is not None
                and oc.mean_val != 0
                and abs(nc.mean_val - oc.mean_val) / abs(oc.mean_val) >= 0.05
            ):
                status = "drift"
            else:
                status = "unchanged"
            drifts.append(
                ColumnDrift(
                    col,
                    status,
                    oc.dtype,
                    nc.dtype,
                    oc.null_pct,
                    nc.null_pct,
                    oc.mean_val,
                    nc.mean_val,
                )
            )

    return TableDiff(
        old_path=str(old_path),
        new_path=str(new_path),
        old_rows=old_prof.row_count,
        new_rows=new_prof.row_count,
        row_delta=new_prof.row_count - old_prof.row_count,
        added_columns=added,
        removed_columns=removed,
        type_changes=type_changes,
        column_drifts=drifts,
    )


def render_diff_markdown(diff: TableDiff) -> str:
    sign = "+" if diff.row_delta > 0 else ""
    lines = [
        "### `tabpeek` Data Diff Summary",
        "",
        f"- **Old**: `{diff.old_path}` ({diff.old_rows:,} rows)",
        f"- **New**: `{diff.new_path}` ({diff.new_rows:,} rows, **{sign}{diff.row_delta:,}**)",
        f"- **Schema Changes**: +{len(diff.added_columns)} added, -{len(diff.removed_columns)} removed, {len(diff.type_changes)} type-changed",
        "",
        "| Column | Status | Type (Old → New) | Null % (Old → New) | Mean (Old → New) |",
        "| :--- | :---: | :--- | ---: | ---: |",
    ]

    for d in diff.column_drifts:
        type_str = f"{d.old_type or '-'} → {d.new_type or '-'}"
        null_str = f"{d.old_null_pct if d.old_null_pct is not None else '-'}% → {d.new_null_pct if d.new_null_pct is not None else '-'}%"
        mean_str = f"{d.old_mean if d.old_mean is not None else '-'} → {d.new_mean if d.new_mean is not None else '-'}"
        lines.append(f"| `{d.name}` | `{d.status}` | `{type_str}` | {null_str} | {mean_str} |")

    lines.append("")
    return "\n".join(lines)
