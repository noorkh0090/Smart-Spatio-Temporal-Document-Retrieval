"""Full Reuters corpus regression test. Run separately from fixture tests."""

from pathlib import Path

from scripts.parse_dataset import report, valid_article
from src.parser import ParseStats, iter_articles


def test_corpus():
    stats = ParseStats()
    data = Path(__file__).resolve().parents[2] / "data-project-IR"
    samples = {}
    for article in iter_articles(data, stats=stats):
        assert valid_article(article), article["id"]
        if article["id"] in {"1", "30", "99", "12793", "15370", "17192"}:
            samples[article["id"]] = article
    assert report(stats, limited=False)
    assert stats.ids == {str(i) for i in range(1, 21579)}
    assert samples["1"]["title"] == "BAHIA COCOA REVIEW"
    assert samples["30"]["content"] == ""
    assert samples["99"]["content"].startswith("FEDERAL RESERVE")
    assert samples["12793"]["content"] == ""
    assert samples["15370"]["date"] == "1987-04-09T00:00:00"
    assert samples["17192"]["date"] is None
    assert stats.counts["Recovered UNPROC"] == 736
    assert stats.counts["Empty final content"] == 1799
    assert stats.counts["Parsed authors"] == 875
