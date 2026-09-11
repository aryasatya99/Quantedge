"""
Unit Tests: StaticNewsProvider
"""

from datetime import datetime, timedelta, timezone

from app.infrastructure.news.static_news_provider import StaticNewsProvider

TODAY = datetime.now(timezone.utc).date()


class TestStaticNewsProvider:
    async def test_returns_articles_for_default_query(self):
        provider = StaticNewsProvider()

        articles, total = await provider.get_news()

        assert len(articles) > 0
        assert total == len(articles) or total >= len(articles)

    async def test_returns_empty_for_narrow_future_date_range(self):
        provider = StaticNewsProvider()

        articles, total = await provider.get_news(
            from_date=TODAY + timedelta(days=365), to_date=TODAY + timedelta(days=370)
        )

        assert articles == []
        assert total == 0

    async def test_filters_by_category(self):
        provider = StaticNewsProvider()

        articles, _total = await provider.get_news(category="Technology")

        assert len(articles) > 0
        assert all(a.category == "Technology" for a in articles)

    async def test_filters_by_symbol_case_insensitive(self):
        provider = StaticNewsProvider()

        articles, _total = await provider.get_news(symbol="aapl")

        assert len(articles) > 0
        assert all("AAPL" in [s.upper() for s in a.symbols] for a in articles)

    async def test_results_ordered_newest_first(self):
        provider = StaticNewsProvider()

        articles, _total = await provider.get_news(page_size=100)

        timestamps = [a.published_at for a in articles]
        assert timestamps == sorted(timestamps, reverse=True)

    async def test_pagination_respects_page_size(self):
        provider = StaticNewsProvider()

        articles, total = await provider.get_news(page=1, page_size=3)

        assert len(articles) == 3
        assert total > 3

    async def test_source_and_headline_are_populated_not_placeholder(self):
        """Provider ini demo, tapi konten tetap harus realistis (bukan placeholder kosong)."""
        provider = StaticNewsProvider()

        articles, _total = await provider.get_news(page_size=1)

        assert articles[0].headline
        assert articles[0].source
        assert articles[0].summary
