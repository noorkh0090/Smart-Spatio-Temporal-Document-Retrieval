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
                assert isinstance(r["excerpt"], str) and len(r["excerpt"]) <= 200
                assert "content" not in r
                assert "content_vector" not in r and "embedding" not in r
                assert r["scores"] and 0 <= r["score"] <= 1
            if first == "1":
                assert rows[0]["excerpt"].startswith(
                    "Showers continued throughout the week"
                )
        assert client.get("/api/search").json() == []
        for route in ["/api/search", "/api/analytics/timeline"]:
            for field in ["time", "place"]:
                response = client.get(route, params={field: "zzzzqqxx"})
                assert response.status_code == 422 and response.json()["detail"]
        geo = client.get("/api/analytics/geo").json()
        assert len(geo["places"]) == 10 and geo["labels"]["usa"] == 12541
        response = client.get("/api/analytics/locations")
        assert response.status_code == 200
        rows = response.json()
        locations = {r["name"]: r for r in rows}
        assert len(locations) == len(rows) == 4298
        assert sum(r["mentions"] for r in rows) == 47556
        assert locations["Tokyo"] == {
            "name": "Tokyo",
            "mentions": 576,
            "articles": 384,
            "average": 1.5,
        }
        assert locations["TOKYO"]["mentions"] == 71
        for row in rows:
            assert 0 < row["articles"] <= row["mentions"]
            assert row["average"] == row["mentions"] / row["articles"]
        for place in geo["places"]:
            row = locations[place["name"]]
            assert row["articles"] == place["articles"]
            assert row["mentions"] == place["mentions"]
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
            if not params:
                assert sum(d["count"] == 0 for d in days) == 179
            assert days[0]["date"] == "1987-02-26" and days[-1]["date"] == "1987-10-20"
