from pathlib import Path

from tabpeek import evaluate_quality, profile_table


def test_quality_gate_pass_and_fail(tmp_path: Path) -> None:
    csv_path = tmp_path / "metrics.csv"
    csv_path.write_text(
        "id,score,note\n1,0.9,ok\n2,,ok\n3,0.8,\n",
        encoding="utf-8",
    )
    prof = profile_table(csv_path)

    ok_rep = evaluate_quality(prof, max_null_pct=40.0, min_rows=3, required_columns=["id", "score"])
    assert ok_rep.passed is True
    assert ok_rep.failures == []

    fail_rep = evaluate_quality(
        prof, max_null_pct=10.0, min_rows=5, required_columns=["id", "missing_col"]
    )
    assert fail_rep.passed is False
    assert len(fail_rep.failures) >= 3
