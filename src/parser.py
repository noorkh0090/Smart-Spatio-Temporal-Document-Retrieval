"""Read Reuters-21578 without modifying the source files."""

import itertools
import logging
import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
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


@dataclass
class ParseStats:
    """Optional per-run diagnostics, kept outside the article schema."""

    counts: Counter[str] = field(default_factory=Counter)
    ids: set[str] = field(default_factory=set)

    def source(self, name: str, tag: Tag | None) -> None:
        if tag is None:
            self.counts[f"Missing {name}"] += 1
        else:
            self.counts[name] += 1
            if not _clean(tag):
                self.counts[f"Empty {name}"] += 1

    def parsed(self, article: dict) -> None:
        self.counts["Articles"] += 1
        key = article["id"]
        if not key:
            self.counts["Missing IDs"] += 1
        elif key in self.ids:
            self.counts["Duplicate IDs"] += 1
            logger.warning("Duplicate NEWID=%s", key)
        else:
            self.ids.add(key)
        self.counts["Unique IDs"] = len(self.ids)
        self.counts["Parsed authors"] += bool(article["authors"])
        self.counts["Empty final content"] += not article["content"]
        for name in ("places", "topics"):
            self.counts[name.upper()] += bool(article[name])


def _clean(tag: Tag | None) -> str:
    if tag is None:
        return ""
    # html.parser already decoded entities, including escaped stock symbols.
    return " ".join(CONTROLS.sub(" ", tag.get_text()).split())


def _publication_date(
    tag: Tag | None, article_id: str, stats: ParseStats | None
) -> str | None:
    # Some DATE elements end with wire codes after three ENQ characters.
    raw = tag.get_text().partition("\x05\x05\x05")[0].strip() if tag else ""
    note = "# date added by S Finch as guesswork"
    if raw.endswith(note):
        logger.warning("NEWID=%s uncertain source DATE %r", article_id, raw)
        if stats:
            stats.counts["Uncertain dates"] += 1
        raw = raw.removesuffix(note).strip()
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
    issue = "Invalid dates" if raw else "Missing dates"
    if stats:
        stats.counts[issue] += 1
        if (article_id, raw) == ("17192", "31-MAR-1987 605:12:19.12"):
            stats.counts["Known invalid dates"] += 1
    logger.warning("NEWID=%s %s %r", article_id, issue, raw)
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


def _parse(block: str, stats: ParseStats | None) -> dict:
    root = BeautifulSoup(block, "html.parser").find("reuters")
    article_id = str(root.get("newid") or "").strip()
    if not article_id:
        logger.warning("Missing NEWID in %r", block[:120])
    text = root.find("text") or root
    title = text.find("title")
    dateline = text.find("dateline")
    body = text.find("body")
    kind = text.get("type", "").upper()
    if stats:
        for name, tag in (
            ("TITLE", title),
            ("BODY", body),
            ("DATELINE", dateline),
            ("AUTHOR", text.find("author")),
        ):
            stats.source(name, tag)
        if kind in {"BRIEF", "UNPROC"}:
            stats.counts[kind] += 1
    content = _clean(body)
    authors = _authors(text)
    fields = {
        "id": article_id,
        "title": _clean(title),
        "content": content,
        "date": _publication_date(root.find("date"), article_id, stats),
        "dateline": re.sub(r"\s+-$", "", _clean(dateline)),
        "places": _labels(root.find("places")),
        "topics": _labels(root.find("topics")),
        "authors": authors,
    }
    if not content and kind == "UNPROC":
        for metadata in text.find_all(
            ["title", "author", "dateline", "date", "places", "topics", "unknown"]
        ):
            metadata.decompose()
        fields["content"] = _clean(text)
        if stats and fields["content"]:
            stats.counts["Recovered UNPROC"] += 1
    logger.debug(
        "NEWID=%s TITLE=%s BODY=%s DATELINE=%s recovered=%s",
        article_id,
        title is not None,
        body is not None,
        dateline is not None,
        bool(fields["content"] and not content),
    )
    return fields


def iter_articles(
    data_dir: str | Path, *, stats: ParseStats | None = None
) -> Iterator[dict]:
    """Yield eight-field articles in filename and source order from a .sgm directory.

    Missing text and lists are empty. Missing or invalid dates are None.
    Read one file at a time and isolate articles before parsing malformed markup.
    """
    paths = sorted(Path(data_dir).glob("*.sgm"))
    if not paths:
        raise FileNotFoundError(f"No .sgm files in {data_dir}")
    for path in paths:
        source = path.read_text(encoding="latin-1")
        if stats:
            stats.counts["Files"] += 1
        starts = [m.start() for m in START.finditer(source)]
        if not starts:
            if stats:
                stats.counts["Parsing errors"] += 1
            raise ValueError(f"No REUTERS blocks in {path}")
        starts.append(len(source))
        for start, end in itertools.pairwise(starts):
            block = source[start:end]
            if stats:
                stats.counts["Raw blocks"] += 1
            if len(re.findall(r"</REUTERS\s*>", block, re.IGNORECASE)) != 1:
                if stats:
                    stats.counts["Malformed records"] += 1
                logger.warning(
                    "Unclosed REUTERS in %s at %d: %r", path, start, block[:120]
                )
            try:
                article = _parse(block, stats)
            except Exception as exc:
                if stats:
                    stats.counts["Parsing errors"] += 1
                raise ValueError(
                    f"Cannot parse {path} at {start}: {block[:120]!r}"
                ) from exc
            if stats:
                stats.parsed(article)
            yield article
