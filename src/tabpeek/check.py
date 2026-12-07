from __future__ import annotations

from dataclasses import dataclass, field

from .engine import TableProfile


@dataclass
class QualityReport:
    path: str
    row_count: int
    col_count: int
    passed: bool
    failures: list[str] = field(default_factory=list)


def evaluate_quality(
    prof: TableProfile,
    *,
    max_null_pct: float | None = None,
    min_rows: int | None = None,
    max_rows: int | None = None,
    required_columns: list[str] | None = None,
    unique_columns: list[str] | None = None,
) -> QualityReport:
    failures: list[str] = []
    if min_rows is not None and prof.row_count < min_rows:
        failures.append(f"Row count {prof.row_count} is below minimum {min_rows}.")
    if max_rows is not None and prof.row_count > max_rows:
        failures.append(f"Row count {prof.row_count} exceeds maximum {max_rows}.")

    col_map = {c.name: c for c in prof.columns}
    for req in required_columns or []:
        if req not in col_map:
            failures.append(f"Required column '{req}' is missing.")

    for uniq in unique_columns or []:
        col = col_map.get(uniq)
        if col is None:
            failures.append(f"Unique-check column '{uniq}' is missing.")
        else:
            non_null = prof.row_count - col.null_count
            if col.unique_count < non_null:
                failures.append(
                    f"Column '{uniq}' has duplicate values ({col.unique_count} distinct / {non_null} non-null)."
                )

    if max_null_pct is not None:
        for col in prof.columns:
            if col.null_pct > max_null_pct:
                failures.append(
                    f"Column '{col.name}' null rate {col.null_pct}% exceeds max {max_null_pct}%."
                )

    return QualityReport(
        path=prof.path,
        row_count=prof.row_count,
        col_count=prof.col_count,
        passed=len(failures) == 0,
        failures=failures,
    )
