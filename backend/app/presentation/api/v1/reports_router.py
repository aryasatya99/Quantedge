"""
Presentation Layer: Reports Router

Semua endpoint WAJIB autentikasi (lewat get_current_user_id) karena
laporan berisi data portfolio pribadi milik user -- persis pola yang
sama dengan Portfolio dan Watchlist router (P1-4).

CATATAN ADAPTASI: brief awal menyebut path
`/reports/portfolio/{portfolio_id}`. Aplikasi ini TIDAK punya konsep
"portfolio_id" terpisah -- satu user = satu portfolio, direpresentasikan
langsung oleh kumpulan Holding miliknya (lihat GetPortfolioUseCase,
portfolio_router.py). Karena itu setiap endpoint di sini mengikuti pola
yang sama dengan GET /portfolio/holdings: tidak menerima ID apa pun di
path, selalu men-generate laporan untuk user yang sedang login (user_id
dari JWT). Ini justru menghilangkan permukaan serangan IDOR sama
sekali -- tidak ada ID portfolio yang bisa "ditebak" untuk mengakses
milik user lain.

Endpoint /performance, /risk, /holdings, dan /quant TIDAK menjalankan
kalkulasi terpisah -- semuanya memanggil GeneratePortfolioReportUseCase
yang sama persis dengan /portfolio, lalu mengembalikan potongan section
yang relevan saja. Ini menghindari duplikasi orkestrasi/kalkulasi
(harga, stress test, dst) sambil tetap menyediakan resource REST yang
terpisah per section sesuai konvensi yang diminta.
"""

import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.application.dto.report_dto import GenerateReportInput, GeneratePortfolioReportOutput
from app.application.use_cases.generate_portfolio_report import GeneratePortfolioReportUseCase
from app.domain.exceptions.domain_exceptions import InvalidDateRangeError
from app.presentation.dependencies.current_user_dependency import get_current_user_id
from app.presentation.dependencies.report_dependencies import (
    get_generate_portfolio_report_use_case,
)
from app.presentation.schemas.report_schema import (
    HoldingsReportResponseSchema,
    PerformanceReportResponseSchema,
    PortfolioReportResponseSchema,
    QuantReportResponseSchema,
    RiskReportResponseSchema,
)

router = APIRouter(prefix="/reports", tags=["Reports"])


async def _generate_report(
    start_date: date | None,
    end_date: date | None,
    user_id: uuid.UUID,
    use_case: GeneratePortfolioReportUseCase,
) -> GeneratePortfolioReportOutput:
    try:
        return await use_case.execute(
            GenerateReportInput(user_id=user_id, start_date=start_date, end_date=end_date)
        )
    except InvalidDateRangeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/portfolio", response_model=PortfolioReportResponseSchema)
async def get_portfolio_report(
    start_date: date | None = Query(None, alias="start"),
    end_date: date | None = Query(None, alias="end"),
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: GeneratePortfolioReportUseCase = Depends(get_generate_portfolio_report_use_case),
) -> PortfolioReportResponseSchema:
    """Laporan portfolio lengkap: summary, performance, risk, quant, allocation, holdings."""
    result = await _generate_report(start_date, end_date, user_id, use_case)

    return PortfolioReportResponseSchema(
        period=result.period.__dict__,
        summary=result.summary.__dict__,
        performance=result.performance.__dict__,
        risk={
            **result.risk.__dict__,
            "stress_tests": [s.__dict__ for s in result.risk.stress_tests],
        },
        quant=result.quant.__dict__,
        allocation=[a.__dict__ for a in result.allocation],
        holdings=[h.__dict__ for h in result.holdings],
        transactions=[t.__dict__ for t in result.transactions],
        generated_at=result.generated_at,
    )


@router.get("/performance", response_model=PerformanceReportResponseSchema)
async def get_performance_report(
    start_date: date | None = Query(None, alias="start"),
    end_date: date | None = Query(None, alias="end"),
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: GeneratePortfolioReportUseCase = Depends(get_generate_portfolio_report_use_case),
) -> PerformanceReportResponseSchema:
    """Section performance saja dari laporan portfolio."""
    result = await _generate_report(start_date, end_date, user_id, use_case)

    return PerformanceReportResponseSchema(
        period=result.period.__dict__,
        performance=result.performance.__dict__,
        generated_at=result.generated_at,
    )


@router.get("/risk", response_model=RiskReportResponseSchema)
async def get_risk_report(
    start_date: date | None = Query(None, alias="start"),
    end_date: date | None = Query(None, alias="end"),
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: GeneratePortfolioReportUseCase = Depends(get_generate_portfolio_report_use_case),
) -> RiskReportResponseSchema:
    """Section risk saja dari laporan portfolio (VaR/Monte Carlo/Stress Test/Volatility)."""
    result = await _generate_report(start_date, end_date, user_id, use_case)

    return RiskReportResponseSchema(
        period=result.period.__dict__,
        risk={
            **result.risk.__dict__,
            "stress_tests": [s.__dict__ for s in result.risk.stress_tests],
        },
        generated_at=result.generated_at,
    )


@router.get("/holdings", response_model=HoldingsReportResponseSchema)
async def get_holdings_report(
    start_date: date | None = Query(None, alias="start"),
    end_date: date | None = Query(None, alias="end"),
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: GeneratePortfolioReportUseCase = Depends(get_generate_portfolio_report_use_case),
) -> HoldingsReportResponseSchema:
    """Section holdings + allocation saja dari laporan portfolio."""
    result = await _generate_report(start_date, end_date, user_id, use_case)

    return HoldingsReportResponseSchema(
        period=result.period.__dict__,
        holdings=[h.__dict__ for h in result.holdings],
        allocation=[a.__dict__ for a in result.allocation],
        generated_at=result.generated_at,
    )


@router.get("/quant", response_model=QuantReportResponseSchema)
async def get_quant_report(
    start_date: date | None = Query(None, alias="start"),
    end_date: date | None = Query(None, alias="end"),
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: GeneratePortfolioReportUseCase = Depends(get_generate_portfolio_report_use_case),
) -> QuantReportResponseSchema:
    """Section quant analytics saja dari laporan portfolio (CAPM/Fama-French/Kelly)."""
    result = await _generate_report(start_date, end_date, user_id, use_case)

    return QuantReportResponseSchema(
        period=result.period.__dict__,
        quant=result.quant.__dict__,
        generated_at=result.generated_at,
    )
