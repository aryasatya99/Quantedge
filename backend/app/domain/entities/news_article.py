"""
Domain Entity: NewsArticle

Merepresentasikan satu artikel berita pasar finansial. `id` bertipe str
(bukan UUID) karena identitas artikel berasal dari provider berita
eksternal, bukan dari database kita sendiri -- entity ini tidak pernah
disimpan/dimiliki oleh QuantEdge (read-only, mengikuti pola yang sama
dengan Quote dan EconomicEvent).
"""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class NewsArticle:
    """Merepresentasikan satu artikel berita pasar finansial."""

    id: str
    headline: str
    summary: str
    source: str
    published_at: datetime
    category: str
    symbols: list[str]
    image_url: str | None
    article_url: str | None
