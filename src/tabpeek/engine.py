from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb

SPARK_CHARS = "▁▂▃▄▅▆▇█"
NUMERIC_TYPE_TOKENS = ("INT", "FLOAT", "DOUBLE", "DECIMAL", "BIGINT", "SMALLINT", "TINYINT", "REAL", "NUMERIC", "HUGEINT")


@dataclass
class ColumnProfile:
    name: str
    dtype: str
    is_numeric: bool
    null_count: int
    null_pct: float
    unique_count: int
    min_val: str | None
    max_val: str | None
    mean_val: float | None
    sparkline: str
    top_values: list[tuple[str, int]]


@dataclass
class TableProfile:
    path: str
    fmt: str
    table_name: str | None
    size_bytes: int
    row_count: int
    col_count: int
    columns: list[ColumnProfile]
    sample_rows: list[dict[str, Any]]


def detect_format(file_path: str | Path) -> str:
    suffix = Path(file_path).suffix.lower()
    mapping = {
        ".csv": "csv",
        ".tsv": "tsv",
        ".parquet": "parquet",
        ".pq": "parquet",
        ".jsonl": "jsonl",
        ".ndjson": "jsonl",
        ".json": "json",
        ".sqlite": "sqlite",
        ".sqlite3": "sqlite",
        ".db": "sqlite",
    }
    if suffix not in mapping:
        raise ValueError(f"Unsupported file format '{suffix}' for {file_path}")
    return mapping[suffix]


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _quote_sql_str(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _is_numeric_dtype(dtype: str) -> bool:
    upper = dtype.upper()
    return any(tok in upper for tok in NUMERIC_TYPE_TOKENS)


def _open_relation_con(
    file_path: Path,
    *,
    table: str | None = None,
) -> tuple[duckdb.DuckDBPyConnection, str, str, str | None]:
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    fmt = detect_format(file_path)
    con = duckdb.connect(database=":memory:")
    resolved = str(file_path.resolve())

    if fmt == "csv":
        con.execute(f"CREATE VIEW data AS SELECT * FROM read_csv_auto({_quote_sql_str(resolved)})")
    elif fmt == "tsv":
        con.execute(
            f"CREATE VIEW data AS SELECT * FROM read_csv_auto({_quote_sql_str(resolved)}, delim='\\t')"
        )
    elif fmt == "parquet":
        con.execute(f"CREATE VIEW data AS SELECT * FROM read_parquet({_quote_sql_str(resolved)})")
    elif fmt in {"jsonl", "json"}:
        con.execute(f"CREATE VIEW data AS SELECT * FROM read_json_auto({_quote_sql_str(resolved)})")
    elif fmt == "sqlite":
        sq = sqlite3.connect(resolved)
        try:
            tables = [
                r[0]
                for r in sq.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
                ).fetchall()
            ]
            if not tables:
                raise ValueError(f"No user tables found in SQLite database: {file_path}")
            chosen = table or tables[0]
            if chosen not in tables:
                raise ValueError(f"Table '{chosen}' not found in {file_path}. Available: {tables}")
            cur = sq.execute(f"SELECT * FROM {_quote_ident(chosen)}")
            col_names = [desc[0] for desc in cur.description]
            rows = cur.fetchall()
        finally:
            sq.close()

        cols_sql = ", ".join(f"{_quote_ident(c)} VARCHAR" for c in col_names)
        # Infer types cleanly by inserting or creating table with detected Python types
        col_defs = []
        for idx, c in enumerate(col_names):
            sample_vals = [r[idx] for r in rows[:200] if r[idx] is not None]
            if sample_vals and all(isinstance(v, bool) for v in sample_vals):
                sql_type = "BOOLEAN"
            elif sample_vals and all(isinstance(v, int) and not isinstance(v, bool) for v in sample_vals):
                sql_type = "BIGINT"
            elif sample_vals and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in sample_vals):
                sql_type = "DOUBLE"
            else:
                sql_type = "VARCHAR"
            col_defs.append(f"{_quote_ident(c)} {sql_type}")
        _ = cols_sql
        con.execute(f"CREATE TABLE data ({', '.join(col_defs)})")
        if rows:
            placeholders = ", ".join(["?"] * len(col_names))
            con.executemany(f"INSERT INTO data VALUES ({placeholders})", rows)
        return con, fmt, "data", chosen

    return con, fmt, "data", table


def _make_sparkline(counts: list[int]) -> str:
    if not counts or max(counts) == 0:
        return ""
    peak = max(counts)
    out = []
    for c in counts:
        if c == 0:
            out.append(" ")
        else:
            idx = min(len(SPARK_CHARS) - 1, int((c / peak) * (len(SPARK_CHARS) - 1)))
            out.append(SPARK_CHARS[idx])
    return "".join(out)


def profile_table(
    file_path: str | Path,
    *,
    table: str | None = None,
    sample_limit: int = 10,
) -> TableProfile:
    fp = Path(file_path)
    con, fmt, view_name, resolved_table = _open_relation_con(fp, table=table)
    try:
        desc_rows = con.execute(f"DESCRIBE {view_name}").fetchall()
        row_count = int(con.execute(f"SELECT COUNT(*) FROM {view_name}").fetchone()[0])

        columns: list[ColumnProfile] = []
        for col_name, dtype, *_ in desc_rows:
            qcol = _quote_ident(col_name)
            is_num = _is_numeric_dtype(dtype)

            stats = con.execute(
                f"SELECT COUNT(*) - COUNT({qcol}), COUNT(DISTINCT {qcol}), "
                f"MIN({qcol}), MAX({qcol}) FROM {view_name}"
            ).fetchone()
            null_count = int(stats[0])
            unique_count = int(stats[1])
            min_val = str(stats[2]) if stats[2] is not None else None
            max_val = str(stats[3]) if stats[3] is not None else None
            null_pct = round((null_count / row_count) * 100, 1) if row_count > 0 else 0.0

            mean_val: float | None = None
            sparkline = ""
            top_values: list[tuple[str, int]] = []

            if is_num and row_count > null_count:
                mean_raw = con.execute(
                    f"SELECT AVG(CAST({qcol} AS DOUBLE)) FROM {view_name}"
                ).fetchone()[0]
                mean_val = round(float(mean_raw), 4) if mean_raw is not None else None

                # Compute 8-bin histogram for terminal sparkline
                lo = con.execute(f"SELECT MIN(CAST({qcol} AS DOUBLE)) FROM {view_name}").fetchone()[0]
                hi = con.execute(f"SELECT MAX(CAST({qcol} AS DOUBLE)) FROM {view_name}").fetchone()[0]
                if lo is not None and hi is not None and hi > lo:
                    bins = 8
                    step = (float(hi) - float(lo)) / bins
                    bin_rows = con.execute(
                        f"SELECT LEAST({bins - 1}, GREATEST(0, CAST(FLOOR((CAST({qcol} AS DOUBLE) - {float(lo)}) / {step}) AS INTEGER))) AS b, "
                        f"COUNT(*) FROM {view_name} WHERE {qcol} IS NOT NULL GROUP BY 1"
                    ).fetchall()
                    counts = [0] * bins
                    for b_idx, cnt in bin_rows:
                        counts[int(b_idx)] = int(cnt)
                    sparkline = _make_sparkline(counts)
            elif not is_num and row_count > null_count:
                top_rows = con.execute(
                    f"SELECT CAST({qcol} AS VARCHAR), COUNT(*) AS c FROM {view_name} "
                    f"WHERE {qcol} IS NOT NULL GROUP BY 1 ORDER BY c DESC LIMIT 3"
                ).fetchall()
                top_values = [(str(v), int(c)) for v, c in top_rows]

            columns.append(
                ColumnProfile(
                    name=col_name,
                    dtype=dtype,
                    is_numeric=is_num,
                    null_count=null_count,
                    null_pct=null_pct,
                    unique_count=unique_count,
                    min_val=min_val,
                    max_val=max_val,
                    mean_val=mean_val,
                    sparkline=sparkline,
                    top_values=top_values,
                )
            )

        sample_cur = con.execute(f"SELECT * FROM {view_name} LIMIT {int(sample_limit)}")
        sample_cols = [d[0] for d in sample_cur.description]
        sample_rows = [dict(zip(sample_cols, r, strict=True)) for r in sample_cur.fetchall()]

        return TableProfile(
            path=str(fp),
            fmt=fmt,
            table_name=resolved_table,
            size_bytes=fp.stat().st_size,
            row_count=row_count,
            col_count=len(columns),
            columns=columns,
            sample_rows=sample_rows,
        )
    finally:
        con.close()


def run_sql_query(
    file_path: str | Path,
    query: str,
    *,
    table: str | None = None,
    out_path: str | Path | None = None,
) -> tuple[list[str], list[tuple[Any, ...]]]:
    """Execute a DuckDB SQL query against the file (exposed as table `data`)."""
    con, _, _, _ = _open_relation_con(Path(file_path), table=table)
    try:
        cur = con.execute(query)
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchall() if cur.description else []

        if out_path:
            dest = Path(out_path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            ext = dest.suffix.lower()
            q_dest = _quote_sql_str(str(dest.resolve()))
            if ext == ".csv":
                con.execute(f"COPY ({query}) TO {q_dest} (HEADER, DELIMITER ',')")
            elif ext == ".parquet":
                con.execute(f"COPY ({query}) TO {q_dest} (FORMAT PARQUET)")
            elif ext in {".json", ".jsonl"}:
                con.execute(f"COPY ({query}) TO {q_dest} (FORMAT JSON)")
            else:
                raise ValueError(f"Unsupported export format '{ext}'. Use .csv, .parquet, or .json.")

        return cols, rows
    finally:
        con.close()
