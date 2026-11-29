# tabpeek v0.1.0 Launch Kit

## 1. Hacker News (Show HN)
**Title**: `Show HN: tabpeek – Peek inside CSV, Parquet, SQLite, and JSONL in 1 second`
**Body**:
```text
Hi HN,

I got tired of launching Python/Pandas just to answer basic questions about a local data file ("how many rows?", "any nulls?", "what changed between v1.parquet and v2.parquet?").

So I built `tabpeek` (MIT, Python 3.11+, powered by embedded DuckDB + Rich):

- `tabpeek peek data.parquet` — instant schema, null %, unique counts, terminal sparkline distributions, and sample rows across CSV, TSV, Parquet, SQLite, and JSONL.
- `tabpeek sql data.jsonl "SELECT ..." --out out.parquet` — zero-boilerplate DuckDB SQL and format conversion.
- `tabpeek diff old.csv new.csv --md` — catches dropped columns, type changes, null spikes, and mean drift, formatted as Markdown ready to paste into a PR.

Repo: https://github.com/farryq/tabpeek
```

## 2. Reddit (`r/Python` / `r/dataengineering`)
**Title**: `I was tired of writing pandas just to look at a file, so I built tabpeek — 1-second terminal profiler, DuckDB SQL, and PR data diff for CSV/Parquet/SQLite/JSONL`
**Body**:
```markdown
Built a tiny local-first CLI called **tabpeek** (MIT, Python + embedded DuckDB):

- `tabpeek peek data.parquet` -> schema, null %, unique counts, terminal sparklines
- `tabpeek sql data.jsonl "SELECT ..." --out out.csv` -> instant DuckDB SQL
- `tabpeek diff v1.parquet v2.parquet --md` -> PR-ready Markdown diff catching dropped columns, null spikes, and mean drift

Repo: https://github.com/farryq/tabpeek
```
