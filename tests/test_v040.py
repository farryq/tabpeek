from pathlib import Path

from tabpeek import __version__, evaluate_quality, profile_table


def test_v040_max_rows_and_unique_columns(tmp_path: Path) -> None:
    assert __version__ == "0.4.0"
    csv_path = tmp_path / "events.csv"
    csv_path.write_text("id,user\n1,a\n1,b\n2,c\n", encoding="utf-8")
    prof = profile_table(csv_path)

    rep = evaluate_quality(prof, max_rows=2, unique_columns=["id"])
    assert not rep.passed
    assert any("exceeds maximum 2" in f for f in rep.failures)
    assert any("duplicate values" in f for f in rep.failures)

    ok_rep = evaluate_quality(prof, max_rows=10, unique_columns=["user"])
    assert ok_rep.passed
