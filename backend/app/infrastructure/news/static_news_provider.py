"""
Infrastructure Implementation: StaticNewsProvider

Implementasi konkret dari NewsRepository berbasis dataset statis (bukan
memanggil vendor berita eksternal sungguhan).

KETERBATASAN YANG DISENGAJA: sama seperti StaticEconomicCalendarProvider
(lihat docstring-nya) -- QuantEdge saat ini tidak berlangganan provider
berita finansial mana pun (NewsAPI, Alpha Vantage News, Polygon, dst).
Membangun client untuk vendor tertentu tanpa API key/kontrak nyata untuk
diuji hanya akan menebak bentuk response mereka, yang berisiko salah
dan menyesatkan.

Kelas ini menyediakan dataset artikel berita yang REALISTIS (headline,
sumber, kategori sesuai berita finansial sungguhan) tapi WAKTU
PUBLIKASINYA dihitung relatif terhadap "sekarang" supaya filter
tanggal/"recent" tetap masuk akal kapan pun kode ini dijalankan. INI
ADALAH DATASET DEMO, BUKAN BERITA PASAR LIVE -- jangan pernah
diperlakukan sebagai sumber kebenaran finansial sungguhan.

Untuk mengganti dengan provider sungguhan di masa depan: cukup buat
implementasi NewsRepository baru (mengikuti pola
FinnhubMarketDataRepository/StaticEconomicCalendarProvider) dan ganti
di news_dependencies.py -- use case & router tidak perlu disentuh sama
sekali.
"""

from datetime import date, datetime, timedelta, timezone

from app.domain.entities.news_article import NewsArticle
from app.domain.repositories.news_repository import NewsRepository


class StaticNewsProvider(NewsRepository):
    """Implementasi NewsRepository berbasis dataset statis/demo."""

    async def get_news(
        self,
        symbol: str | None = None,
        category: str | None = None,
        source: str | None = None,
        search: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[NewsArticle], int]:
        """Mengambil artikel dari dataset statis, difilter & di-paginate."""
        all_articles = self._generate_articles()

        search_lower = search.lower() if search else None

        filtered = [
            a
            for a in all_articles
            if (symbol is None or symbol.upper() in [s.upper() for s in a.symbols])
            and (category is None or a.category.upper() == category.upper())
            and (source is None or a.source.upper() == source.upper())
            and (
                search_lower is None
                or search_lower in a.headline.lower()
                or search_lower in a.summary.lower()
            )
            and (from_date is None or a.published_at.date() >= from_date)
            and (to_date is None or a.published_at.date() <= to_date)
        ]

        filtered.sort(key=lambda a: a.published_at, reverse=True)

        total = len(filtered)
        start = (page - 1) * page_size
        end = start + page_size
        return filtered[start:end], total

    @staticmethod
    def _generate_articles() -> list[NewsArticle]:
        """Menghasilkan dataset artikel relatif terhadap waktu saat ini."""
        now = datetime.now(timezone.utc)

        def ago(**kwargs) -> datetime:
            return now - timedelta(**kwargs)

        articles = [
            NewsArticle(
                id="news-1",
                headline="Fed Signals Potential Rate Cut as Inflation Cools",
                summary=(
                    "Federal Reserve officials hinted at a possible interest rate reduction "
                    "in the coming months as the latest CPI data showed inflation continuing "
                    "to trend toward the central bank's 2% target."
                ),
                source="Reuters",
                published_at=ago(minutes=45),
                category="Central Banks",
                symbols=[],
                image_url="https://example.com/images/fed-rate-cut.jpg",
                article_url="https://example.com/news/fed-signals-rate-cut",
            ),
            NewsArticle(
                id="news-2",
                headline="Apple Unveils New AI Chip for Next-Generation Devices",
                summary=(
                    "Apple announced a new custom silicon chip designed specifically for "
                    "on-device AI processing, positioning the company to compete more "
                    "directly in the generative AI hardware race."
                ),
                source="Bloomberg",
                published_at=ago(hours=2),
                category="Technology",
                symbols=["AAPL"],
                image_url="https://example.com/images/apple-ai-chip.jpg",
                article_url="https://example.com/news/apple-ai-chip",
            ),
            NewsArticle(
                id="news-3",
                headline="Tesla Deliveries Beat Estimates Despite EV Demand Concerns",
                summary=(
                    "Tesla reported quarterly delivery numbers that topped analyst "
                    "expectations, easing concerns about slowing electric vehicle demand "
                    "in key markets."
                ),
                source="CNBC",
                published_at=ago(hours=3, minutes=20),
                category="Equities",
                symbols=["TSLA"],
                image_url="https://example.com/images/tesla-deliveries.jpg",
                article_url="https://example.com/news/tesla-deliveries-beat",
            ),
            NewsArticle(
                id="news-4",
                headline="Bitcoin Climbs Past Key Resistance Level Amid ETF Inflows",
                summary=(
                    "Bitcoin broke through a closely watched resistance level as spot "
                    "Bitcoin ETFs recorded their largest weekly inflows since launch, "
                    "signaling renewed institutional demand."
                ),
                source="CoinDesk",
                published_at=ago(hours=5),
                category="Crypto",
                symbols=["BTC"],
                image_url="https://example.com/images/bitcoin-etf-inflows.jpg",
                article_url="https://example.com/news/bitcoin-etf-inflows",
            ),
            NewsArticle(
                id="news-5",
                headline="Oil Prices Slide on Rising US Inventory Data",
                summary=(
                    "Crude oil futures fell after government data showed a larger than "
                    "expected build in US crude inventories, raising concerns about "
                    "softening demand."
                ),
                source="MarketWatch",
                published_at=ago(hours=6, minutes=30),
                category="Commodities",
                symbols=[],
                image_url=None,
                article_url="https://example.com/news/oil-prices-slide",
            ),
            NewsArticle(
                id="news-6",
                headline="Euro Weakens Against Dollar Ahead of ECB Rate Decision",
                summary=(
                    "The euro slipped against the US dollar as traders positioned "
                    "cautiously ahead of the European Central Bank's upcoming interest "
                    "rate announcement."
                ),
                source="Financial Times",
                published_at=ago(hours=8),
                category="Currencies",
                symbols=[],
                image_url=None,
                article_url="https://example.com/news/euro-weakens-ecb",
            ),
            NewsArticle(
                id="news-7",
                headline="Microsoft Beats Earnings Estimates on Cloud Growth",
                summary=(
                    "Microsoft posted quarterly earnings that exceeded Wall Street "
                    "expectations, driven by continued strong growth in its Azure cloud "
                    "computing division."
                ),
                source="Reuters",
                published_at=ago(hours=10),
                category="Equities",
                symbols=["MSFT"],
                image_url="https://example.com/images/microsoft-earnings.jpg",
                article_url="https://example.com/news/microsoft-earnings-beat",
            ),
            NewsArticle(
                id="news-8",
                headline="NVIDIA Shares Surge on Strong AI Chip Demand Outlook",
                summary=(
                    "NVIDIA shares jumped after the company raised its revenue guidance, "
                    "citing continued strong demand for its data center AI accelerator "
                    "chips."
                ),
                source="CNBC",
                published_at=ago(hours=14),
                category="Technology",
                symbols=["NVDA"],
                image_url="https://example.com/images/nvidia-surge.jpg",
                article_url="https://example.com/news/nvidia-ai-demand",
            ),
            NewsArticle(
                id="news-9",
                headline="Global Manufacturing PMI Signals Continued Expansion",
                summary=(
                    "The latest global manufacturing PMI reading came in above the 50 "
                    "threshold that separates expansion from contraction, suggesting "
                    "resilient industrial activity heading into the next quarter."
                ),
                source="Bloomberg",
                published_at=ago(hours=18),
                category="Macro",
                symbols=[],
                image_url=None,
                article_url="https://example.com/news/global-pmi-expansion",
            ),
            NewsArticle(
                id="news-10",
                headline="Gold Hits Fresh High as Investors Seek Safe Haven",
                summary=(
                    "Gold prices climbed to a new record as investors sought safe-haven "
                    "assets amid heightened geopolitical uncertainty and a softer dollar."
                ),
                source="MarketWatch",
                published_at=ago(days=1, hours=2),
                category="Commodities",
                symbols=[],
                image_url="https://example.com/images/gold-record-high.jpg",
                article_url="https://example.com/news/gold-fresh-high",
            ),
            NewsArticle(
                id="news-11",
                headline="Ethereum Network Upgrade Completes Successfully",
                summary=(
                    "Ethereum developers confirmed the successful rollout of a network "
                    "upgrade aimed at improving transaction throughput and reducing gas "
                    "fees for users."
                ),
                source="CoinDesk",
                published_at=ago(days=1, hours=6),
                category="Crypto",
                symbols=["ETH"],
                image_url=None,
                article_url="https://example.com/news/ethereum-upgrade-complete",
            ),
            NewsArticle(
                id="news-12",
                headline="Amazon Expands Same-Day Delivery to More Regions",
                summary=(
                    "Amazon announced an expansion of its same-day delivery service to "
                    "dozens of additional metropolitan areas, intensifying competition "
                    "with rival retailers."
                ),
                source="Reuters",
                published_at=ago(days=2, hours=3),
                category="Equities",
                symbols=["AMZN"],
                image_url=None,
                article_url="https://example.com/news/amazon-same-day-expansion",
            ),
            NewsArticle(
                id="news-13",
                headline="Bank of Japan Holds Rates Steady, Signals Caution",
                summary=(
                    "The Bank of Japan kept its benchmark interest rate unchanged, "
                    "citing the need for further evidence of sustained wage growth before "
                    "considering additional policy tightening."
                ),
                source="Financial Times",
                published_at=ago(days=3),
                category="Central Banks",
                symbols=[],
                image_url=None,
                article_url="https://example.com/news/boj-holds-rates",
            ),
            NewsArticle(
                id="news-14",
                headline="US Retail Sales Rise More Than Expected in Latest Report",
                summary=(
                    "US retail sales grew faster than economists had forecast, pointing "
                    "to continued resilience in consumer spending despite elevated "
                    "borrowing costs."
                ),
                source="Bloomberg",
                published_at=ago(days=4, hours=5),
                category="Macro",
                symbols=[],
                image_url=None,
                article_url="https://example.com/news/us-retail-sales-rise",
            ),
        ]

        return articles
