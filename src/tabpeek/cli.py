from __future__ import annotations

import json
import tempfile
from dataclasses import asdict
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from . import __version__
from .check import evaluate_quality
from .diff import diff_tables, render_diff_markdown
from .engine import TableProfile, profile_table, run_sql_query
from .report import render_profile_html, render_schema_json, render_schema_sql

app = typer.Typer(
    name="tabpeek",
    help="Peek inside any CSV, Parquet, SQLite, or JSONL file in your terminal in 1 second.",
    add_completion=False,
)
console = Console()


def _format_size(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / (1024 * 1024):.1f} MB"


def _render_profile(prof: TableProfile, *, show_rows: int = 5) -> None:
    subtitle = f" ({prof.table_name})" if prof.table_name else ""
    console.print(
        Panel(
            f"[bold]{prof.path}[/bold]{subtitle}  ·  "
            f"[cyan]{prof.fmt.upper()}[/cyan]  ·  "
            f"[bold]{prof.row_count:,}[/bold] rows × [bold]{prof.col_count}[/bold] cols  ·  "
            f"{_format_size(prof.size_bytes)}",
            title="tabpeek",
            border_style="cyan",
        )
    )

    schema_table = Table(title="Schema & Distribution Profile", show_header=True)
    schema_table.add_column("Column", style="bold")
    schema_table.add_column("Type", style="cyan")
    schema_table.add_column("Null %", justify="right")
    schema_table.add_column("Unique", justify="right")
    schema_table.add_column("Min / Max")
    schema_table.add_column("Mean / Top Values")
    schema_table.add_column("Distribution", style="green")

    for col in prof.columns:
        null_str = f"[red]{col.null_pct}%[/red]" if col.null_pct >= 10 else f"{col.null_pct}%"
        minmax = f"{col.min_val or '-'} .. {col.max_val or '-'}"
        if len(minmax) > 28:
            minmax = minmax[:25] + "..."
        if col.is_numeric:
            detail = f"mean={col.mean_val}" if col.mean_val is not None else "-"
            dist = col.sparkline or "-"
        else:
            detail = ", ".join(f"{v} ({c})" for v, c in col.top_values[:2]) or "-"
            dist = "-"
        schema_table.add_row(
            col.name,
            col.dtype,
            null_str,
            f"{col.unique_count:,}",
            minmax,
            detail,
            dist,
        )
    console.print(schema_table)

    if prof.sample_rows and show_rows > 0:
        preview = Table(title=f"Sample Rows (top {min(show_rows, len(prof.sample_rows))})", show_header=True)
        for col in prof.columns:
            preview.add_column(col.name, overflow="fold")
        for row in prof.sample_rows[:show_rows]:
            preview.add_row(*[str(row.get(c.name, "")) for c in prof.columns])
        console.print(preview)


@app.command()
def peek(
    file: Path = typer.Argument(..., help="Path to CSV, TSV, Parquet, SQLite, or JSONL file"),
    table: str | None = typer.Option(None, "--table", "-t", help="SQLite table name (defaults to first table)"),
    rows: int = typer.Option(5, "--rows", "-n", help="Number of sample rows to display"),
    as_json: bool = typer.Option(False, "--json", help="Output profile as JSON for scripts & AI agents"),
    html_out: Path | None = typer.Option(None, "--html", help="Export standalone dark-mode HTML profile report"),
) -> None:
    """Instant schema, null-rate, sparkline distribution, and sample preview."""
    prof = profile_table(file, table=table, sample_limit=max(1, rows))
    if html_out:
        html_out.parent.mkdir(parents=True, exist_ok=True)
        html_out.write_text(render_profile_html(prof), encoding="utf-8")
        console.print(f"[green]✓[/green] HTML profile report written to [bold]{html_out}[/bold]")
        return
    if as_json:
        typer.echo(json.dumps(asdict(prof), indent=2, default=str))
        return
    _render_profile(prof, show_rows=rows)


@app.command()
def schema(
    file: Path = typer.Argument(..., help="Path to CSV, TSV, Parquet, SQLite, or JSONL file"),
    fmt: str = typer.Option("sql", "--format", "-f", help="Schema output format: sql | json"),
    table: str | None = typer.Option(None, "--table", "-t", help="SQLite or SQL output table name"),
    out: Path | None = typer.Option(None, "--out", "-o", help="Write schema to file"),
) -> None:
    """Infer and export SQL CREATE TABLE DDL or JSON Schema from any tabular file."""
    prof = profile_table(file, table=table, sample_limit=1)
    fmt_low = fmt.strip().lower()
    if fmt_low == "json":
        text = json.dumps(render_schema_json(prof), indent=2) + "\n"
    elif fmt_low == "sql":
        text = render_schema_sql(prof, table_name=table or file.stem)
    else:
        console.print(f"[red]Unsupported schema format:[/red] {fmt} (use sql or json)")
        raise typer.Exit(code=1)

    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        console.print(f"[green]✓[/green] Schema written to [bold]{out}[/bold]")
    else:
        typer.echo(text, nl=False)


@app.command()
def sql(
    file: Path = typer.Argument(..., help="Data file (exposed in DuckDB as table `data`)"),
    query: str = typer.Argument(..., help="DuckDB SQL query, e.g. \"SELECT * FROM data LIMIT 10\""),
    table: str | None = typer.Option(None, "--table", "-t", help="SQLite table name"),
    out: Path | None = typer.Option(None, "--out", "-o", help="Export query results to .csv, .parquet, or .json"),
) -> None:
    """Run an instant DuckDB SQL query against any file (table name: `data`)."""
    cols, result_rows = run_sql_query(file, query, table=table, out_path=out)
    t = Table(title="Query Result", show_header=True)
    for c in cols:
        t.add_column(c)
    for r in result_rows[:50]:
        t.add_row(*[str(v) for v in r])
    console.print(t)
    if len(result_rows) > 50:
        console.print(f"[dim]Showing 50 of {len(result_rows):,} rows.[/dim]")
    if out:
        console.print(f"[green]✓[/green] Exported to [bold]{out}[/bold]")


@app.command()
def diff(
    old_file: Path = typer.Argument(..., help="Baseline data file"),
    new_file: Path = typer.Argument(..., help="Updated data file"),
    table: str | None = typer.Option(None, "--table", "-t", help="SQLite table name"),
    md: bool = typer.Option(False, "--md", help="Output Markdown summary ready to paste into a PR"),
    as_json: bool = typer.Option(False, "--json", help="Output diff as JSON"),
) -> None:
    """Compare two data files for schema changes, row deltas, and distribution drift."""
    d = diff_tables(old_file, new_file, table=table)
    if as_json:
        typer.echo(json.dumps(asdict(d), indent=2, default=str))
        return
    if md:
        console.print(render_diff_markdown(d))
        return

    sign = "+" if d.row_delta > 0 else ""
    console.print(
        Panel(
            f"[bold]Old:[/bold] {d.old_path} ({d.old_rows:,} rows)\n"
            f"[bold]New:[/bold] {d.new_path} ({d.new_rows:,} rows, [cyan]{sign}{d.row_delta:,}[/cyan])\n"
            f"[bold]Schema:[/bold] +{len(d.added_columns)} added · -{len(d.removed_columns)} removed · {len(d.type_changes)} type-changed",
            title="tabpeek diff",
            border_style="yellow" if (d.added_columns or d.removed_columns or d.type_changes) else "green",
        )
    )
    t = Table(show_header=True)
    t.add_column("Column", style="bold")
    t.add_column("Status")
    t.add_column("Type (Old → New)")
    t.add_column("Null % (Old → New)", justify="right")
    t.add_column("Mean (Old → New)", justify="right")
    for item in d.column_drifts:
        color = "red" if item.status in {"removed", "type-changed"} else "yellow" if item.status in {"added", "drift"} else "green"
        t.add_row(
            item.name,
            f"[{color}]{item.status}[/{color}]",
            f"{item.old_type or '-'} → {item.new_type or '-'}",
            f"{item.old_null_pct if item.old_null_pct is not None else '-'}% → {item.new_null_pct if item.new_null_pct is not None else '-'}%",
            f"{item.old_mean if item.old_mean is not None else '-'} → {item.new_mean if item.new_mean is not None else '-'}",
        )
    console.print(t)


@app.command()
def demo() -> None:
    """Run an instant peek + diff demo on generated sample data."""
    with tempfile.TemporaryDirectory(prefix="tabpeek-demo-") as tmp:
        tmp_dir = Path(tmp)
        old_csv = tmp_dir / "events_v1.csv"
        new_csv = tmp_dir / "events_v2.csv"
        old_csv.write_text(
            "user_id,plan,latency_ms,revenue_usd\n"
            "1,free,42,0.0\n2,pro,18,29.0\n3,pro,21,29.0\n4,free,55,0.0\n5,team,15,99.0\n"
            "6,pro,24,29.0\n7,free,48,0.0\n8,team,17,99.0\n",
            encoding="utf-8",
        )
        new_csv.write_text(
            "user_id,plan,latency_ms,revenue_usd,region\n"
            "1,free,39,0.0,us\n2,pro,16,29.0,eu\n3,pro,19,29.0,us\n4,free,,0.0,apac\n5,team,14,129.0,us\n"
            "6,pro,22,29.0,eu\n7,free,45,0.0,us\n8,team,15,129.0,apac\n9,team,13,129.0,us\n",
            encoding="utf-8",
        )
        _render_profile(profile_table(new_csv), show_rows=4)
        console.print(render_diff_markdown(diff_tables(old_csv, new_csv)))


@app.command()
def check(
    file: Path = typer.Argument(..., help="Data file to validate against CI quality rules"),
    table: str | None = typer.Option(None, "--table", "-t", help="SQLite table name"),
    max_null_pct: float | None = typer.Option(None, "--max-null-pct", help="Fail if any column exceeds this null %"),
    min_rows: int | None = typer.Option(None, "--min-rows", help="Fail if row count is below this threshold"),
    require_col: str | None = typer.Option(None, "--require-col", help="Comma-separated required column names"),
    as_json: bool = typer.Option(False, "--json", help="Output quality gate result as JSON"),
) -> None:
    """Run a 1-second data-quality CI gate (null rates, min rows, required columns)."""
    prof = profile_table(file, table=table, sample_limit=1)
    req_cols = [c.strip() for c in require_col.split(",") if c.strip()] if require_col else None
    rep = evaluate_quality(
        prof,
        max_null_pct=max_null_pct,
        min_rows=min_rows,
        required_columns=req_cols,
    )
    if as_json:
        typer.echo(json.dumps(asdict(rep), indent=2))
    elif rep.passed:
        console.print(f"[green]✓ PASS[/green] {rep.path} ({rep.row_count:,} rows × {rep.col_count} cols)")
    else:
        console.print(f"[red]✗ FAIL[/red] {rep.path} ({len(rep.failures)} violation(s))")
        for msg in rep.failures:
            console.print(f"  - {msg}")
    if not rep.passed:
        raise typer.Exit(code=1)


@app.command()
def version() -> None:
    """Print tabpeek version."""
    console.print(f"tabpeek {__version__}")


if __name__ == "__main__":
    app()
