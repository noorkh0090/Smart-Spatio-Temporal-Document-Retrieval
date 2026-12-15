from collections import Counter
from unittest.mock import Mock

import pytest

from src.geographic_evaluation import country_sets, evaluate, sample_articles, scores


def test_country_normalization_and_exclusions():
    ref = {"source": "title", "resolved": True, "country": " us "}
    article = {
        "places": ["usa", "USA", "uk", "west-germany", "ussr", ""],
        "georeferences": [
            ref,
            dict(ref, source="content", country="USA"),
            dict(ref, country="ZZ"),
            dict(ref, country=None),
            dict(ref, resolved=False, country="DE"),
            dict(ref, source="country_centroid", country="GB"),
        ],
    }
    excluded = Counter()
    assert country_sets(article, excluded) == ({"US", "GB", "DE"}, {"US"})
    assert excluded == {
        "Unmapped PLACES: ussr": 1,
        "Unmapped PLACES: (blank)": 1,
        "Unmapped prediction: ZZ": 1,
        "Resolved without country": 1,
        "Unresolved mention": 1,
        "Other source": 1,
    }


def test_empty_and_centroid_only():
    assert country_sets({}, Counter()) == (set(), set())
    article = {
        "places": ["brazil"],
        "geopoint_source": "country_centroid",
        "geopoint": {"lat": -10, "lon": -52},
        "georeferences": [],
    }
    assert country_sets(article, Counter()) == ({"BR"}, set())
    assert scores(0, 0, 0) == (0, 0, 0)


def test_micro_and_article_macro():
    result = evaluate(
        [
            ({"US", "CA"}, {"US", "GB", "FR"}),
            ({"US"}, {"US"}),
            (set(), {"FR"}),
            ({"JP"}, set()),
            (set(), set()),
        ]
    )
    assert result["counts"] == (2, 3, 2)
    assert result["micro"] == pytest.approx((2 / 5, 2 / 4, 4 / 9))
    assert result["macro"] == pytest.approx(((1 / 3 + 1) / 5, 1.5 / 5, 1.4 / 5))
    assert result["extra"] == {"GB": 1, "FR": 2}
    assert result["missed"] == {"CA": 1, "JP": 1}


def test_sample_reproducible_and_missing_id_fails():
    es = Mock()
    es.count.return_value = {"count": 21578}
    es.mget.side_effect = lambda ids, **kw: {
        "docs": [{"_source": {"id": i}} for i in ids]
    }
    sample = sample_articles(es)
    assert len(sample) == len({a["id"] for a in sample}) == 500
    assert sample_articles(es) == sample
    es.mget.side_effect = None
    es.mget.return_value = {"docs": [{"found": False}]}
    with pytest.raises(ValueError, match="NEWID"):
        sample_articles(es)
