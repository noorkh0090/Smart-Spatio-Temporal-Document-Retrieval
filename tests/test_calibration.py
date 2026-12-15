import pytest

from src.calibration import BASE, PROFILES, TRAINING, read_review


def test_training_scope_and_profiles():
    assert list(TRAINING.values()) == [
        ("coffee production", "March 1987", "Colombia"),
        ("car exports", "April 1987", "Japan"),
        ("gold mining", "June 1987", "South Africa"),
        ("bank profits", "March 1987", "New York"),
    ]
    assert set(PROFILES) == {"bonus", "text", "wide"}
    assert BASE == {
        "lexical": 0.35,
        "semantic": 0.35,
        "temporal": 0.15,
        "spatial": 0.15,
    }
    assert PROFILES["bonus"] == {"weights": BASE, "sigma_days": 7, "sigma_km": 500}
    assert PROFILES["wide"] == {"weights": BASE, "sigma_days": 14, "sigma_km": 1000}
    assert PROFILES["text"] == {
        **PROFILES["bonus"],
        "weights": {
            "lexical": 0.4,
            "semantic": 0.4,
            "temporal": 0.1,
            "spatial": 0.1,
        },
    }


def test_blind_review_preserves_partial_grades_and_zero(tmp_path):
    path = tmp_path / "review.csv"
    pairs = {("T1", "10"), ("T1", "2"), ("T2", "2")}
    assert read_review(path, pairs) == {}
    header, *rows = path.read_text().splitlines()
    assert header == "query_id,article_id,text,time,location,notes"
    assert rows == ["T1,2,,,,", "T1,10,,,,", "T2,2,,,,"]
    data = header + "\nT1,2,2,0,1,example\nT1,10,1,,0,\nT2,2,,,,\n"
    path.write_text(data)
    assert read_review(path, pairs) == {("T1", "2"): (2, 0, 1)}
    assert path.read_text() == data


@pytest.mark.parametrize(
    "rows", ["", "T1,2,,,,\nT1,2,,,,", "T9,2,,,,", "T1,2,3,,,", "T1,2,0,1,2"]
)
def test_reject_incomplete_stale_or_invalid_review(tmp_path, rows):
    path = tmp_path / "review.csv"
    path.write_text("query_id,article_id,text,time,location,notes\n" + rows)
    with pytest.raises(ValueError):
        read_review(path, {("T1", "2")})
