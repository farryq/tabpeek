"""tabpeek — Peek inside any CSV, Parquet, SQLite, or JSONL file in 1 second."""

from .check import QualityReport, evaluate_quality
from .diff import TableDiff, diff_tables, render_diff_markdown
from .engine import ColumnProfile, TableProfile, detect_format, profile_table, run_sql_query
from .report import render_profile_html, render_schema_json, render_schema_sql

__all__ = [
    "ColumnProfile",
    "QualityReport",
    "TableDiff",
    "TableProfile",
    "detect_format",
    "diff_tables",
    "evaluate_quality",
    "profile_table",
    "render_diff_markdown",
    "render_profile_html",
    "render_schema_json",
    "render_schema_sql",
    "run_sql_query",
]
__version__ = "0.4.0"
