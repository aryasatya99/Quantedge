"""
Integration Tests: News Router

Menguji endpoint HTTP end-to-end lewat FastAPI TestClient, dengan
dependency use case di-override memakai FakeNewsRepository in-memory --
TANPA memerlukan Redis/provider eksternal sungguhan.
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.get_news import GetNewsUseCase
from app.domain.entities.news_article import NewsArticle
from app.main import app
from app.presentation.dependencies.news_dependencies import get_news_use_case
from tests.fakes.fake_news_repository import FakeNewsRepository

TODAY = datetime.now(timezone.utc).date()


@pytest.fixture
def repository() -> FakeNewsRepository:
    return FakeNewsRepository()


@pytest.fixture
def client(repository):
    app.dependency_overrides[get_news_use_case] = lambda: GetNewsUseCase(repository)

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def _make_article(
    id: str = "art-1",
    headline: str = "Fed Signals Rate Cut",
    category: str = "Central Banks",
    source: str = "Reuters",
    symbols: list[str] | None = None,
    hours_ago: int = 1,
) -> NewsArticle:
    return NewsArticle(
        id=id,
        headline=headline,
        summary="A summary of the article.",
        source=source,
        published_at=datetime.now(timezone.utc) - timedelta(hours=hours_ago),
        category=category,
        symbols=symbols or [],
        image_url=None,
        article_url="https://example.com/article",
    )


class TestNewsSuccessfulFetch:
    def test_returns_200_with_articles(self, client, repository):
        repository.add_article(_make_article())

        response = client.get("/api/v1/news")

        assert response.status_code == 200
        body = response.json()
        assert len(body["articles"]) == 1
        assert body["articles"][0]["id"] == "art-1"

    def test_response_serialization_matches_schema(self, client, repository):
        repository.add_article(_make_article())

        response = client.get("/api/v1/news")

        body = response.json()
        assert set(body.keys()) == {"articles", "page", "page_size", "total", "total_pages"}
        article = body["articles"][0]
        assert set(article.keys()) == {
            "id", "headline", "summary", "source", "published_at",
            "category", "symbols", "image_url", "article_url",
        }

    def test_returns_empty_list_when_no_articles(self, client):
        response = client.get("/api/v1/news")

        assert response.status_code == 200
        body = response.json()
        assert body["articles"] == []
        assert body["total"] == 0

    def test_pagination_metadata_is_correct(self, client, repository):
        for i in range(5):
            repository.add_article(_make_article(id=f"art-{i}", hours_ago=i))

        response = client.get("/api/v1/news?page=1&page_size=2")

        body = response.json()
        assert len(body["articles"]) == 2
        assert body["page"] == 1
        assert body["page_size"] == 2
        assert body["total"] == 5
        assert body["total_pages"] == 3


class TestNewsFiltering:
    def test_filters_by_symbol(self, client, repository):
        repository.add_article(_make_article(id="aapl-news", symbols=["AAPL"]))
        repository.add_article(_make_article(id="tsla-news", symbols=["TSLA"]))

        response = client.get("/api/v1/news?symbol=AAPL")

        ids = [a["id"] for a in response.json()["articles"]]
        assert ids == ["aapl-news"]

    def test_filters_by_category(self, client, repository):
        repository.add_article(_make_article(id="tech-news", category="Technology"))
        repository.add_article(_make_article(id="macro-news", category="Macro"))

        response = client.get("/api/v1/news?category=Technology")

        ids = [a["id"] for a in response.json()["articles"]]
        assert ids == ["tech-news"]

    def test_filters_by_source(self, client, repository):
        repository.add_article(_make_article(id="reuters-news", source="Reuters"))
        repository.add_article(_make_article(id="bloomberg-news", source="Bloomberg"))

        response = client.get("/api/v1/news?source=Bloomberg")

        ids = [a["id"] for a in response.json()["articles"]]
        assert ids == ["bloomberg-news"]

    def test_filters_by_search(self, client, repository):
        repository.add_article(_make_article(id="fed-news", headline="Fed Cuts Rates"))
        repository.add_article(_make_article(id="other-news", headline="Oil Prices Slide"))

        response = client.get("/api/v1/news?search=Fed")

        ids = [a["id"] for a in response.json()["articles"]]
        assert ids == ["fed-news"]

    def test_filters_by_date_range(self, client, repository):
        repository.add_article(_make_article(id="today", hours_ago=1))
        repository.add_article(_make_article(id="old", hours_ago=24 * 30))

        response = client.get(
            f"/api/v1/news?from={TODAY.isoformat()}&to={TODAY.isoformat()}"
        )

        ids = [a["id"] for a in response.json()["articles"]]
        assert ids == ["today"]


class TestNewsInvalidInput:
    def test_from_after_to_returns_400(self, client):
        yesterday = (TODAY - timedelta(days=1)).isoformat()

        response = client.get(f"/api/v1/news?from={TODAY.isoformat()}&to={yesterday}")

        assert response.status_code == 400

    def test_page_zero_returns_422(self, client):
        response = client.get("/api/v1/news?page=0")

        assert response.status_code == 422

    def test_page_size_above_max_returns_422(self, client):
        response = client.get("/api/v1/news?page_size=1000")

        assert response.status_code == 422

    def test_malformed_date_returns_422(self, client):
        response = client.get("/api/v1/news?from=not-a-date")

        assert response.status_code == 422

    def test_no_params_required_and_returns_200(self, client):
        response = client.get("/api/v1/news")

        assert response.status_code == 200


class TestNewsProviderError:
    def test_provider_error_returns_502_without_leaking_internals(self, client, repository):
        repository.fail_with_provider_error()

        response = client.get("/api/v1/news")

        assert response.status_code == 502
        body = response.json()
        assert isinstance(body["detail"], str)
        assert "Traceback" not in body["detail"]
        assert "File \"" not in body["detail"]
