"""tabpeek — Peek inside any CSV, Parquet, SQLite, or JSONL file in 1 second."""

from .diff import TableDiff, diff_tables, render_diff_markdown
from .engine import ColumnProfile, TableProfile, detect_format, profile_table, run_sql_query

__all__ = [
    "ColumnProfile",
    "TableDiff",
    "TableProfile",
    "detect_format",
    "diff_tables",
    "profile_table",
    "render_diff_markdown",
    "run_sql_query",
]
__version__ = "0.1.0"
