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
    required_columns: list[str] | None = None,
) -> QualityReport:
    failures: list[str] = []
    if min_rows is not None and prof.row_count < min_rows:
        failures.append(f"Row count {prof.row_count} is below minimum {min_rows}.")

    existing_cols = {c.name for c in prof.columns}
    for req in required_columns or []:
        if req not in existing_cols:
            failures.append(f"Required column '{req}' is missing.")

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
