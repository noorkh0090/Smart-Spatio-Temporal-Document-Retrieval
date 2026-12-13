import json

import pytest

from scripts.parse_dataset import main, valid_article
from src.parser import ParseStats, iter_articles


def block(key="1", date="9-APR-1987 00:00:00.00", text="<TEXT/>"):
    return f'<REUTERS NEWID="{key}"><DATE>{date}</DATE>{text}</REUTERS>'


def test_source_dates(tmp_path, caplog):
    raw = block(
        "15370", "9-APR-1987 00:00:00.00    # date added by S Finch as guesswork "
    )
    raw += block("17192", "31-MAR-1987 605:12:19.12") + block("3", "")
    (tmp_path / "dates.sgm").write_text(raw)
    stats = ParseStats()
    rows = list(iter_articles(tmp_path, stats=stats))
    assert [a["date"] for a in rows] == ["1987-04-09T00:00:00", None, None]
    for key in (
        "Missing dates",
        "Invalid dates",
        "Uncertain dates",
        "Known invalid dates",
    ):
        assert stats.counts[key] == 1
    assert "15370" in caplog.text and "17192" in caplog.text
    assert not valid_article(dict(rows[0], date="1987-04-09"))
    assert not valid_article(dict(rows[0], places="usa"))


def test_diagnostics(tmp_path):
    raw = block(text='<TEXT TYPE="UNPROC"><TITLE> </TITLE>Report</TEXT>')
    raw += block(text='<TEXT TYPE="BRIEF"><TITLE>A</TITLE><BODY> </BODY></TEXT>')
    raw += block("").replace("</REUTERS>", "")
    (tmp_path / "sample.sgm").write_text(raw)
    stats = ParseStats()
    assert len(list(iter_articles(tmp_path, stats=stats))) == 3
    c = stats.counts
    assert c["Raw blocks"] == c["Articles"] == c["Missing DATELINE"] == 3
    assert c["Missing BODY"] == c["Empty final content"] == 2
    assert c["Empty TITLE"] == c["Missing TITLE"] == c["Empty BODY"] == 1
    assert c["Recovered UNPROC"] == c["UNPROC"] == c["BRIEF"] == 1
    assert c["Duplicate IDs"] == c["Missing IDs"] == c["Unique IDs"] == 1
    assert c["Malformed records"] == 1
    assert main(["--data-dir", str(tmp_path), "--limit", "3"]) == 1


def test_cli(tmp_path, capsys):
    (tmp_path / "test.sgm").write_text(
        block(text="<BODY>Café</BODY>") + block("2"), encoding="latin-1"
    )
    output = tmp_path / "out.jsonl"
    args = ["--data-dir", str(tmp_path)]
    assert main([*args, "--limit", "1", "--sample", "1", "--output", str(output)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert "Limited run" in lines[1]
    assert "Café" in output.read_text("utf-8")
    assert json.loads(output.read_text("utf-8")) == json.loads(lines[0])
    assert main(args) == 1
    assert "MISMATCH" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main([*args, "--limit", "0"])


def test_corrupt_input(tmp_path):
    (tmp_path / "bad.sgm").write_text("broken")
    assert main(["--data-dir", str(tmp_path), "--limit", "1"]) == 1
