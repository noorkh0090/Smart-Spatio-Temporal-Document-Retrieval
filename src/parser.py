"""Read Reuters-21578 without modifying the source files."""

import itertools
import logging
import re
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup, Tag

logger = logging.getLogger(__name__)
MONTHS = [
    "JAN",
    "FEB",
    "MAR",
    "APR",
    "MAY",
    "JUN",
    "JUL",
    "AUG",
    "SEP",
    "OCT",
    "NOV",
    "DEC",
]
CONTROLS = re.compile(r"[\x00-\x1f\x7f-\x9f]")
START = re.compile(r"<REUTERS\b", re.IGNORECASE)


def _clean(tag: Tag | None) -> str:
    if tag is None:
        return ""
    # html.parser already decoded entities, including escaped stock symbols.
    return " ".join(CONTROLS.sub(" ", tag.get_text()).split())


def _publication_date(tag: Tag | None, article_id: str) -> str | None:
    # Some DATE elements end with wire codes after three ENQ characters.
    raw = tag.get_text().partition("\x05\x05\x05")[0].strip() if tag else ""
    match = re.fullmatch(
        r"(\d{1,2})-([A-Za-z]{3})-(\d{4})\s+(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?",
        raw,
    )
    if match:
        day, month, year, hour, minute, second = match.groups()
        try:
            return datetime(
                int(year),
                MONTHS.index(month.upper()) + 1,
                int(day),
                int(hour),
                int(minute),
                int(second),
            ).isoformat()
        except ValueError:
            pass
    logger.warning("NEWID=%s missing or invalid DATE %r", article_id, raw)
    return None


def _labels(group: Tag | None) -> list[str]:
    if group is None:
        return []
    return [label for item in group.find_all("d") if (label := _clean(item))]


def _authors(text: Tag) -> list[dict[str, str | None]]:
    authors = []
    for tag in text.find_all("author"):
        names = re.sub(r"^by\s+", "", _clean(tag).split(",")[0], flags=re.IGNORECASE)
        names = re.sub(r"\s+reuters?$", "", names, flags=re.IGNORECASE)
        for name in re.split(r"\s+and\s+", names, flags=re.IGNORECASE):
            if re.search(
                r"\b(reuters?|associated press|press association|afp|ap|upi|news|agency|staff)\b",
                name,
                re.IGNORECASE,
            ):
                continue
            parts = name.split(maxsplit=1)
            if len(parts) == 2:
                authors.append(
                    {"first_name": parts[0], "last_name": parts[1], "email": None}
                )
    return authors


def _parse(block: str) -> dict:
    root = BeautifulSoup(block, "html.parser").find("reuters")
    article_id = str(root.get("newid") or "").strip()
    if not article_id:
        logger.warning("Missing NEWID in %r", block[:120])
    text = root.find("text") or root
    title = text.find("title")
    dateline = text.find("dateline")
    body = text.find("body")
    content = _clean(body)
    authors = _authors(text)
    fields = {
        "id": article_id,
        "title": _clean(title),
        "content": content,
        "date": _publication_date(root.find("date"), article_id),
        "dateline": re.sub(r"\s+-$", "", _clean(dateline)),
        "places": _labels(root.find("places")),
        "topics": _labels(root.find("topics")),
        "authors": authors,
    }
    if not content and text.get("type", "").upper() == "UNPROC":
        for metadata in text.find_all(
            ["title", "author", "dateline", "date", "places", "topics", "unknown"]
        ):
            metadata.decompose()
        fields["content"] = _clean(text)
    logger.debug(
        "NEWID=%s TITLE=%s BODY=%s DATELINE=%s recovered=%s",
        article_id,
        title is not None,
        body is not None,
        dateline is not None,
        bool(fields["content"] and not content),
    )
    return fields


def iter_articles(data_dir: str | Path) -> Iterator[dict]:
    """Yield eight-field articles in filename and source order from a .sgm directory.

    Missing text and lists are empty. Missing or invalid dates are None.
    Read one file at a time and isolate articles before parsing malformed markup.
    """
    paths = sorted(Path(data_dir).glob("*.sgm"))
    if not paths:
        raise FileNotFoundError(f"No .sgm files in {data_dir}")
    for path in paths:
        source = path.read_text(encoding="latin-1")
        starts = [m.start() for m in START.finditer(source)]
        if not starts:
            raise ValueError(f"No REUTERS blocks in {path}")
        starts.append(len(source))
        for start, end in itertools.pairwise(starts):
            block = source[start:end]
            if not re.search(r"</REUTERS\s*>", block, re.IGNORECASE):
                logger.warning(
                    "Unclosed REUTERS in %s at %d: %r", path, start, block[:120]
                )
            try:
                article = _parse(block)
            except Exception as exc:
                raise ValueError(
                    f"Cannot parse {path} at {start}: {block[:120]!r}"
                ) from exc
            yield article
