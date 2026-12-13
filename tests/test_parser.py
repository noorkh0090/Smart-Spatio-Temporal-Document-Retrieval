import logging

import pytest

from src.parser import iter_articles


def record(text="", date="26-FEB-1987 15:01:01.79", key="007", labels=""):
    return (
        f'<REUTERS OLDID="55" NEWID="{key}"><DATE>{date}</DATE>{labels}{text}</REUTERS>'
    )


def parse(tmp_path, *args, **kwargs):
    (tmp_path / "sample.sgm").write_text(record(*args, **kwargs), encoding="latin-1")
    (article,) = iter_articles(tmp_path)
    return article


def test_article(tmp_path):
    article = parse(
        tmp_path,
        "<TEXT><TITLE>Oil &amp; Gas &lt;ABC></TITLE>"
        "<AUTHOR>By Cal Mankowski, Reuters</AUTHOR>"
        "<DATELINE> SALVADOR, Feb 26 - </DATELINE>"
        "<BODY>Café: <b>UP</b> 3.5%!\n&#3;\x01 &amp;lt;</BODY></TEXT>",
        labels="<PLACES><D>usa</D><D>uk</D></PLACES>"
        "<TOPICS><D>crude</D><D>gas</D></TOPICS>",
    )
    assert article == {
        "id": "007",
        "date": "1987-02-26T15:01:01",
        "title": "Oil & Gas <ABC>",
        "content": "Café: UP 3.5%! &lt;",
        "dateline": "SALVADOR, Feb 26",
        "places": ["usa", "uk"],
        "topics": ["crude", "gas"],
        "authors": [{"first_name": "Cal", "last_name": "Mankowski", "email": None}],
    }


@pytest.mark.parametrize(
    "date",
    [
        "",
        "31-MAR-1987 605:12:19.12",
        "9-APR-1987 00:00:00.00 # date added as guesswork",
    ],
)
def test_missing_fields(tmp_path, date, caplog):
    assert parse(tmp_path, "<TEXT><BODY> </BODY></TEXT>", date) == {
        "id": "007",
        "date": None,
        "title": "",
        "content": "",
        "dateline": "",
        "places": [],
        "topics": [],
        "authors": [],
    }
    assert "NEWID=007" in caplog.text


def test_wire_codes(tmp_path):
    article = parse(tmp_path, date=" 3-MAR-1987  09:15:05.4&#5;&#5;&#5;RM")
    assert article["date"] == "1987-03-03T09:15:05"


def test_brief(tmp_path):
    a = parse(
        tmp_path, '<TEXT TYPE="BRIEF">******<TITLE>Alert!</TITLE>Blah blah blah.</TEXT>'
    )
    assert (a["title"], a["content"]) == ("Alert!", "")


def test_unproc(tmp_path, caplog):
    caplog.set_level(logging.DEBUG, logger="src.parser")
    a = parse(
        tmp_path,
        '<TEXT TYPE="UNPROC">&#2;<TITLE>Note</TITLE>'
        "<AUTHOR>Reuters</AUTHOR><DATELINE>Paris</DATELINE>"
        "Rate <b>5%</b>.&#3;</TEXT>",
    )
    assert a["content"] == "Rate 5%."
    assert a["authors"] == []
    assert "BODY=False" in caplog.text and "recovered=True" in caplog.text


def test_multiple_authors(tmp_path):
    a = parse(
        tmp_path,
        "<TEXT><AUTHOR>BY Ted D'Afflisio AND Jane Doe, Reuters</AUTHOR>"
        "<AUTHOR>Associated Press</AUTHOR></TEXT>",
    )
    assert [author["last_name"] for author in a["authors"]] == ["D'Afflisio", "Doe"]


def test_file_order_and_unclosed_record(tmp_path, caplog):
    (tmp_path / "b.sgm").write_text(record(key="3"))
    (tmp_path / "a.sgm").write_text(
        record(key="1").replace("</REUTERS>", "") + record(key="2")
    )
    assert [a["id"] for a in iter_articles(str(tmp_path))] == ["1", "2", "3"]
    assert "Unclosed REUTERS" in caplog.text


def test_no_data(tmp_path):
    with pytest.raises(FileNotFoundError):
        list(iter_articles(tmp_path))
    (tmp_path / "empty.sgm").touch()
    with pytest.raises(ValueError, match="No REUTERS"):
        list(iter_articles(tmp_path))
