import json
import sqlite3
from pathlib import Path

import duckdb
from typer.testing import CliRunner

from tabpeek.cli import app
from tabpeek.diff import diff_tables, render_diff_markdown
from tabpeek.engine import profile_table, run_sql_query

runner = CliRunner()


def test_profile_csv_jsonl_parquet_and_sqlite(tmp_path: Path):
    # 1. CSV
    csv_p = tmp_path / "metrics.csv"
    csv_p.write_text("id,group,score\n1,a,10.0\n2,a,20.0\n3,b,\n4,b,40.0\n", encoding="utf-8")
    p_csv = profile_table(csv_p)
    assert p_csv.row_count == 4
    assert p_csv.col_count == 3
    score_col = next(c for c in p_csv.columns if c.name == "score")
    assert score_col.null_count == 1
    assert score_col.null_pct == 25.0
    assert score_col.sparkline != ""

    # 2. JSONL
    jsonl_p = tmp_path / "events.jsonl"
    jsonl_p.write_text(
        "\n".join(json.dumps({"ts": i, "ok": i % 2 == 0}) for i in range(1, 6)) + "\n",
        encoding="utf-8",
    )
    p_jsonl = profile_table(jsonl_p)
    assert p_jsonl.fmt == "jsonl"
    assert p_jsonl.row_count == 5

    # 3. Parquet via DuckDB
    pq_p = tmp_path / "events.parquet"
    con = duckdb.connect(":memory:")
    con.execute(f"COPY (SELECT * FROM read_csv_auto('{csv_p}')) TO '{pq_p}' (FORMAT PARQUET)")
    con.close()
    p_pq = profile_table(pq_p)
    assert p_pq.fmt == "parquet"
    assert p_pq.row_count == 4

    # 4. SQLite
    db_p = tmp_path / "app.sqlite"
    sq = sqlite3.connect(db_p)
    sq.execute("CREATE TABLE users (id INTEGER, plan TEXT, spend REAL)")
    sq.executemany(
        "INSERT INTO users VALUES (?, ?, ?)",
        [(1, "free", 0.0), (2, "pro", 29.0), (3, "pro", 29.0)],
    )
    sq.commit()
    sq.close()
    p_sq = profile_table(db_p, table="users")
    assert p_sq.fmt == "sqlite"
    assert p_sq.row_count == 3


def test_sql_query_and_export(tmp_path: Path):
    csv_p = tmp_path / "orders.csv"
    csv_p.write_text("region,amount\nus,10\nus,20\neu,30\n", encoding="utf-8")
    out_pq = tmp_path / "agg.parquet"

    cols, rows = run_sql_query(
        csv_p,
        "SELECT region, SUM(amount) AS total FROM data GROUP BY region ORDER BY total DESC",
        out_path=out_pq,
    )
    assert cols == ["region", "total"]
    assert rows[0][0] == "eu" or rows[0][1] == 30
    assert out_pq.exists() and out_pq.stat().st_size > 0


def test_diff_tables_and_markdown_output(tmp_path: Path):
    old_csv = tmp_path / "old.csv"
    new_csv = tmp_path / "new.csv"
    old_csv.write_text("id,latency,legacy_col\n1,10,a\n2,20,b\n", encoding="utf-8")
    new_csv.write_text("id,latency,region\n1,50,us\n2,,eu\n3,60,us\n", encoding="utf-8")

    d = diff_tables(old_csv, new_csv)
    assert d.row_delta == 1
    assert d.added_columns == ["region"]
    assert d.removed_columns == ["legacy_col"]

    md = render_diff_markdown(d)
    assert "`tabpeek` Data Diff Summary" in md
    assert "`region`" in md
    assert "`legacy_col`" in md


def test_cli_peek_sql_diff_and_demo(tmp_path: Path):
    csv_p = tmp_path / "sample.csv"
    csv_p.write_text("a,b\n1,x\n2,y\n", encoding="utf-8")

    r_peek = runner.invoke(app, ["peek", str(csv_p)])
    assert r_peek.exit_code == 0
    assert "Schema & Distribution Profile" in r_peek.stdout

    r_sql = runner.invoke(app, ["sql", str(csv_p), "SELECT COUNT(*) AS n FROM data"])
    assert r_sql.exit_code == 0
    assert "2" in r_sql.stdout

    r_demo = runner.invoke(app, ["demo"])
    assert r_demo.exit_code == 0
    assert "Data Diff Summary" in r_demo.stdout

    r_json = runner.invoke(app, ["peek", str(csv_p), "--json"])
    assert r_json.exit_code == 0
    parsed = json.loads(r_json.stdout)
    assert parsed["row_count"] == 2
    assert parsed["col_count"] == 2

    html_out = tmp_path / "profile.html"
    r_html = runner.invoke(app, ["peek", str(csv_p), "--html", str(html_out)])
    assert r_html.exit_code == 0
    assert html_out.exists()
    assert "tabpeek Data Profile" in html_out.read_text(encoding="utf-8")

    r_sql_schema = runner.invoke(app, ["schema", str(csv_p), "--format", "sql"])
    assert r_sql_schema.exit_code == 0
    assert "CREATE TABLE IF NOT EXISTS sample" in r_sql_schema.stdout

    r_json_schema = runner.invoke(app, ["schema", str(csv_p), "--format", "json"])
    assert r_json_schema.exit_code == 0
    jschema = json.loads(r_json_schema.stdout)
    assert jschema["type"] == "object"
    assert "a" in jschema["properties"] and "b" in jschema["properties"]
