"""
Unit Tests: GetNewsUseCase
"""

from datetime import datetime, timedelta, timezone

import pytest

from app.application.dto.news_dto import GetNewsInput
from app.application.use_cases.get_news import GetNewsUseCase
from app.domain.entities.news_article import NewsArticle
from app.domain.exceptions.domain_exceptions import (
    InvalidDateRangeError,
    InvalidPaginationError,
    NewsProviderError,
)
from tests.fakes.fake_news_repository import FakeNewsRepository

TODAY = datetime.now(timezone.utc).date()


@pytest.fixture
def repository() -> FakeNewsRepository:
    return FakeNewsRepository()


@pytest.fixture
def use_case(repository) -> GetNewsUseCase:
    return GetNewsUseCase(repository)


def _make_article(
    id: str = "art-1",
    headline: str = "Fed Signals Rate Cut",
    summary: str = "Federal Reserve hints at policy easing.",
    source: str = "Reuters",
    category: str = "Central Banks",
    symbols: list[str] | None = None,
    hours_ago: int = 1,
) -> NewsArticle:
    return NewsArticle(
        id=id,
        headline=headline,
        summary=summary,
        source=source,
        published_at=datetime.now(timezone.utc) - timedelta(hours=hours_ago),
        category=category,
        symbols=symbols or [],
        image_url=None,
        article_url="https://example.com/article",
    )


class TestGetNewsSuccess:
    async def test_retrieves_news(self, use_case, repository):
        repository.add_article(_make_article(id="art-1"))
        repository.add_article(_make_article(id="art-2"))

        result = await use_case.execute(GetNewsInput())

        assert len(result.articles) == 2
        assert result.total == 2

    async def test_results_are_sorted_newest_first(self, use_case, repository):
        repository.add_article(_make_article(id="older", hours_ago=5))
        repository.add_article(_make_article(id="newer", hours_ago=1))

        result = await use_case.execute(GetNewsInput())

        assert [a.id for a in result.articles] == ["newer", "older"]

    async def test_empty_result_when_no_articles(self, use_case):
        result = await use_case.execute(GetNewsInput())

        assert result.articles == []
        assert result.total == 0


class TestGetNewsFiltering:
    async def test_filters_by_symbol(self, use_case, repository):
        repository.add_article(_make_article(id="aapl-news", symbols=["AAPL"]))
        repository.add_article(_make_article(id="tsla-news", symbols=["TSLA"]))

        result = await use_case.execute(GetNewsInput(symbol="AAPL"))

        assert [a.id for a in result.articles] == ["aapl-news"]

    async def test_filters_by_category(self, use_case, repository):
        repository.add_article(_make_article(id="tech-news", category="Technology"))
        repository.add_article(_make_article(id="macro-news", category="Macro"))

        result = await use_case.execute(GetNewsInput(category="Technology"))

        assert [a.id for a in result.articles] == ["tech-news"]

    async def test_filters_by_source(self, use_case, repository):
        repository.add_article(_make_article(id="reuters-news", source="Reuters"))
        repository.add_article(_make_article(id="bloomberg-news", source="Bloomberg"))

        result = await use_case.execute(GetNewsInput(source="Bloomberg"))

        assert [a.id for a in result.articles] == ["bloomberg-news"]

    async def test_filters_by_search_keyword_in_headline(self, use_case, repository):
        repository.add_article(
            _make_article(id="fed-news", headline="Fed Cuts Rates", summary="Policy update.")
        )
        repository.add_article(
            _make_article(id="other-news", headline="Oil Prices Slide", summary="Energy market update.")
        )

        result = await use_case.execute(GetNewsInput(search="fed"))

        assert [a.id for a in result.articles] == ["fed-news"]

    async def test_filters_by_search_keyword_in_summary(self, use_case, repository):
        repository.add_article(
            _make_article(id="match", headline="Market Update", summary="Contains keyword xyzzy")
        )
        repository.add_article(_make_article(id="no-match", headline="Other", summary="Nothing special"))

        result = await use_case.execute(GetNewsInput(search="xyzzy"))

        assert [a.id for a in result.articles] == ["match"]

    async def test_filters_by_date_range(self, use_case, repository):
        repository.add_article(_make_article(id="today", hours_ago=1))
        repository.add_article(_make_article(id="last-week", hours_ago=24 * 10))

        result = await use_case.execute(GetNewsInput(from_date=TODAY, to_date=TODAY))

        assert [a.id for a in result.articles] == ["today"]


class TestGetNewsPagination:
    async def test_paginates_results(self, use_case, repository):
        for i in range(5):
            repository.add_article(_make_article(id=f"art-{i}", hours_ago=i))

        page_1 = await use_case.execute(GetNewsInput(page=1, page_size=2))
        page_2 = await use_case.execute(GetNewsInput(page=2, page_size=2))

        assert len(page_1.articles) == 2
        assert len(page_2.articles) == 2
        assert page_1.total == 5
        assert page_1.total_pages == 3
        assert {a.id for a in page_1.articles}.isdisjoint({a.id for a in page_2.articles})

    async def test_page_beyond_range_returns_empty(self, use_case, repository):
        repository.add_article(_make_article(id="art-1"))

        result = await use_case.execute(GetNewsInput(page=99, page_size=20))

        assert result.articles == []
        assert result.total == 1


class TestGetNewsValidation:
    async def test_invalid_date_range_raises_error(self, use_case):
        with pytest.raises(InvalidDateRangeError):
            await use_case.execute(
                GetNewsInput(from_date=TODAY, to_date=TODAY - timedelta(days=1))
            )

    async def test_page_below_one_raises_error(self, use_case):
        with pytest.raises(InvalidPaginationError):
            await use_case.execute(GetNewsInput(page=0))

    async def test_page_size_below_one_raises_error(self, use_case):
        with pytest.raises(InvalidPaginationError):
            await use_case.execute(GetNewsInput(page_size=0))

    async def test_page_size_above_max_raises_error(self, use_case):
        with pytest.raises(InvalidPaginationError):
            await use_case.execute(GetNewsInput(page_size=101))


class TestGetNewsProviderError:
    async def test_provider_error_propagates(self, use_case, repository):
        repository.fail_with_provider_error()

        with pytest.raises(NewsProviderError):
            await use_case.execute(GetNewsInput())
