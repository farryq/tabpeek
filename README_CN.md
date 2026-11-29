<div align="center">

# 👀 tabpeek

**1 秒在终端里看透任意 CSV / Parquet / SQLite / JSONL 文件 —— 不写 Pandas、不开 Notebook、不写样板代码。**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python >= 3.11](https://img.shields.io/badge/Python-%3E%3D3.11-3776AB?logo=python&logoColor=white)](https://python.org)

[English](README.md) · [简体中文](README_CN.md) · [30 秒上手](#30-秒极速上手) · [PR 数据 Diff](#pr-数据-diff)

</div>

---

## 核心特性

1. **统一多格式**：支持 CSV / TSV / Parquet / SQLite / JSONL / NDJSON，纯本地嵌入式 DuckDB 驱动，无需起数据库服务。
2. **一屏数据画像 (`tabpeek peek`)**：瞬间输出行列数、文件大小、列类型、空值率（Null %）、Unique 数、数值列终端 Sparkline 直方图与文本列 Top 值。
3. **即时 SQL 与格式转换 (`tabpeek sql`)**：直接对文件跑 DuckDB SQL（表名固定为 `data`），并支持 `--out` 一键导出 `.csv` / `.parquet` / `.json`。
4. **PR 级数据 Diff (`tabpeek diff --md`)**：对比新旧两个文件，自动检出新增/删除列、类型变更、行数变化与空值/均值漂移，直接输出可贴进 PR 的 Markdown 摘要。

---

## 30 秒极速上手

```bash
pip install git+https://github.com/farryq/tabpeek.git

# 1. 无需数据文件，立即体验 peek + diff 演示
tabpeek demo

# 2. 1 秒查看任意 CSV / Parquet / JSONL / SQLite
tabpeek peek events.parquet
tabpeek peek app.sqlite --table users

# 3. 即时 SQL 查询并导出 Parquet
tabpeek sql events.jsonl "SELECT region, COUNT(*) AS n FROM data GROUP BY 1" --out out.parquet

# 4. 对比两版数据并输出 PR Markdown 摘要
tabpeek diff old.csv new.csv --md
```

---

## 开源协议

[MIT](LICENSE) © 2026 tabpeek contributors
