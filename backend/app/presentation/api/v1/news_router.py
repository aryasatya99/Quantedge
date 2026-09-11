"""
Presentation Layer: News Router

Endpoint ini TIDAK memerlukan autentikasi -- berita pasar adalah data
publik yang sama untuk semua user, bukan data pribadi (mengikuti pola
yang sama dengan economic_calendar_router/market_data_router: stateless,
tanpa ownership per-user).
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.application.dto.news_dto import GetNewsInput
from app.application.use_cases.get_news import GetNewsUseCase
from app.domain.exceptions.domain_exceptions import (
    InvalidDateRangeError,
    InvalidPaginationError,
    NewsProviderError,
)
from app.presentation.dependencies.news_dependencies import get_news_use_case
from app.presentation.schemas.news_schema import NewsListResponseSchema

router = APIRouter(prefix="/news", tags=["News"])


@router.get("", response_model=NewsListResponseSchema)
async def get_news(
    symbol: str | None = Query(None, description="Filter symbol terkait, mis. 'AAPL'"),
    category: str | None = Query(None, description="Filter kategori, mis. 'Technology'"),
    source: str | None = Query(None, description="Filter sumber berita, mis. 'Reuters'"),
    search: str | None = Query(None, description="Cari headline/ringkasan berdasarkan kata kunci"),
    from_date: date | None = Query(None, alias="from", description="Tanggal awal (YYYY-MM-DD)"),
    to_date: date | None = Query(None, alias="to", description="Tanggal akhir (YYYY-MM-DD)"),
    page: int = Query(1, ge=1, description="Nomor halaman, mulai dari 1"),
    page_size: int = Query(20, ge=1, le=100, description="Jumlah artikel per halaman"),
    use_case: GetNewsUseCase = Depends(get_news_use_case),
) -> NewsListResponseSchema:
    """Mengambil artikel berita pasar finansial dengan filter & pagination."""
    try:
        result = await use_case.execute(
            GetNewsInput(
                symbol=symbol,
                category=category,
                source=source,
                search=search,
                from_date=from_date,
                to_date=to_date,
                page=page,
                page_size=page_size,
            )
        )
    except InvalidDateRangeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except InvalidPaginationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except NewsProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return NewsListResponseSchema(
        articles=[a.__dict__ for a in result.articles],
        page=result.page,
        page_size=result.page_size,
        total=result.total,
        total_pages=result.total_pages,
    )
