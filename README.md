<div align="center">

# 👀 tabpeek

**Peek inside any CSV, Parquet, SQLite, or JSONL file in your terminal in 1 second — no imports, no notebooks, no SQL boilerplate.**

[![CI](https://github.com/farryq/tabpeek/actions/workflows/ci.yml/badge.svg)](https://github.com/farryq/tabpeek/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python >= 3.11](https://img.shields.io/badge/Python-%3E%3D3.11-3776AB?logo=python&logoColor=white)](https://python.org)
[![Powered by DuckDB](https://img.shields.io/badge/Engine-Embedded%20DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org)
[![100% Local](https://img.shields.io/badge/Privacy-100%25%20Local%20%C2%B7%20Zero%20Cloud-16a34a)](#why-tabpeek)

[English](README.md) · [简体中文](README_CN.md) · [Quick Start](#quick-start-30-seconds) · [PR Data Diff](#pr-data-diff-tabpeek-diff) · [Instant SQL](#instant-sql--export)

<br/>

<img src="assets/demo-peek-diff.svg" alt="tabpeek peek and diff terminal demo" width="840"/>

</div>

---

## Why `tabpeek`?

Every time you receive a new `.parquet`, `.sqlite`, `.jsonl`, or `.csv` file, you just want to know: *How many rows? What are the columns? Any nulls? What does the distribution look like? What changed between `v1` and `v2`?*

| Capability | `tabpeek` | Pandas / Jupyter | VisiData | `csvlens` / `jq` / `sqlite3` |
| :--- | :---: | :---: | :---: | :---: |
| Unified CSV, TSV, Parquet, SQLite & JSONL | ✅ | Manual imports | Partial | ❌ (separate tools) |
| Instant schema + null % + terminal sparkline histograms | ✅ | Boilerplate | ❌ | ❌ |
| Zero-boilerplate DuckDB SQL (`tabpeek sql`) + export | ✅ | Manual | ❌ | SQLite only |
| PR-ready Markdown data diff (`tabpeek diff --md`) | ✅ | Manual | ❌ | ❌ |
| 100% local, zero backend, single CLI | ✅ | Heavy | ✅ | ✅ |

---

## Quick Start (30 Seconds)

```bash
pip install git+https://github.com/farryq/tabpeek.git

# 1. Preview immediately with built-in sample data (no file needed)
tabpeek demo

# 2. Peek inside any CSV, Parquet, JSONL, or SQLite file
tabpeek peek events.parquet
tabpeek peek app.sqlite --table users

# 3. Run instant DuckDB SQL (file is exposed as table `data`) & export
tabpeek sql events.jsonl "SELECT region, COUNT(*) AS n FROM data GROUP BY 1" --out summary.parquet

# 4. Diff two datasets and output a PR-ready Markdown summary
tabpeek diff v1.parquet v2.parquet --md
```

---

## PR Data Diff (`tabpeek diff`)

Catch silent pipeline regressions (dropped columns, sudden null spikes, mean shifts) in 1 second:

```markdown
### `tabpeek` Data Diff Summary

- **Old**: `events_v1.csv` (8 rows)
- **New**: `events_v2.csv` (9 rows, **+1**)
- **Schema Changes**: +1 added, -1 removed, 0 type-changed

| Column | Status | Type (Old → New) | Null % (Old → New) | Mean (Old → New) |
| :--- | :---: | :--- | ---: | ---: |
| `latency_ms` | `drift` | `BIGINT → BIGINT` | 0.0% → 11.1% | 30.0 → 26.625 |
| `region` | `added` | `- → VARCHAR` | -% → 0.0% | - → - |
```

---

## Instant SQL & Export

Use `tabpeek sql <file> "<SQL>" --out <path>` to query any supported format via embedded DuckDB and export directly to `.csv`, `.parquet`, or `.json`.

---

## Sponsors & Consulting

- ⭐ **Star this repo** if `tabpeek` saved you from opening a Jupyter notebook just to check a file.
- 💖 **GitHub Sponsors** — Vote on next format integrations (Excel, Avro, Feather, Postgres read-only).
- 🏢 **Data Quality CLI Consulting** — Open a [GitHub Discussion](https://github.com/farryq/tabpeek/discussions) for custom internal data-audit & CI diff pipelines.

## License

[MIT](LICENSE) © 2026 tabpeek contributors
