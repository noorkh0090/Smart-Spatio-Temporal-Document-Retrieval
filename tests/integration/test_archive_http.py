from fastapi.testclient import TestClient

from src.api import app


def test_archive_http():
    with TestClient(app) as client:
        assert "Reuters Archive" in client.get("/").text
        assert client.get("/docs").status_code == 200
        for q, count in [
            ("co", 0),
            ("coc", 10),
            ("cocao", 10),
            ("opec", 10),
            ("opec oil", 9),
        ]:
            suggestions = client.get("/api/autocomplete", params={"q": q}).json()
            assert len(suggestions) == count
            if q.startswith("coc"):
                assert suggestions[0]["title"] == "BAHIA COCOA REVIEW"

        queries = [
            ("cocoa harvest", "February 1987", "Brazil", "1"),
            ("oil prices OPEC", "last week of March 1987", "Persian Gulf", "8610"),
            ("interest rates", "", "Tokyo", "322"),
            ("grain exports", "April 1987", "", "14716"),
            ("", "15 June 1987", "London", "18395"),
            ("oil", "", "", None),
            ("", "March 1987", "", None),
            ("", "", "London", None),
        ]
        for text, time, place, first in queries:
            response = client.get(
                "/api/search", params={"text": text, "time": time, "place": place}
            )
            assert response.status_code == 200
            rows = response.json()
            assert len(rows) == 10
            if first:
                assert rows[0]["id"] == first
            for r in rows:
                assert "content_vector" not in r and "embedding" not in r
                assert r["scores"] and 0 <= r["score"] <= 1
        assert client.get("/api/search").json() == []
        for route in ["/api/search", "/api/analytics/timeline"]:
            for field in ["time", "place"]:
                response = client.get(route, params={field: "zzzzqqxx"})
                assert response.status_code == 422 and response.json()["detail"]
        geo = client.get("/api/analytics/geo").json()
        assert len(geo["places"]) == 10 and geo["labels"]["usa"] == 12541
        assert all(
            -90 <= r["location"]["lat"] <= 90 and -180 <= r["location"]["lon"] <= 180
            for r in geo["places"]
        )
        assert client.get("/api/outlines").json()
        for params, total in [
            ({}, 21577),
            ({"text": "crude oil", "place": "Persian Gulf"}, 38),
        ]:
            days = client.get("/api/analytics/timeline", params=params).json()
            assert len(days) == 237 and sum(d["count"] for d in days) == total
            assert days[0]["date"] == "1987-02-26" and days[-1]["date"] == "1987-10-20"
