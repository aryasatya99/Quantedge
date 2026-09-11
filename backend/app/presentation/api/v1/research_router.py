"""
Presentation Layer: Research & Analytics Router

Endpoint ini mengagregasi hasil use case yang SUDAH ADA (backtest,
risk, factor regression, ML strategy comparison) -- TIDAK ADA
kalkulasi kuantitatif baru di lapisan ini sama sekali (lihat
GenerateResearchAnalysisUseCase). Router BARU dibuat (bukan menambah
ke /backtest, /risk, /factors, /ml, atau /portfolio-theory) karena
kapabilitas ini secara genuin lintas-domain (cross-cutting) -- tidak
ada router yang sudah ada yang menjadi lokasi arsitektural yang tepat
untuk orkestrasi lintas backtest+risk+factor+ML.

Stateless/raw-array, TIDAK memerlukan autentikasi -- konsisten dengan
seluruh endpoint komputasi murni lain (backtest/risk/factor/ML) yang
sudah ada, TIDAK menyimpan/mengakses data milik user mana pun.
"""

from fastapi import APIRouter, Depends, HTTPException, status

from app.application.dto.research_analysis_dto import (
    GenerateResearchAnalysisFromHistoricalDataInput,
    GenerateResearchAnalysisInput,
)
from app.application.use_cases.generate_research_analysis import GenerateResearchAnalysisUseCase
from app.application.use_cases.generate_research_analysis_from_historical_data import (
    GenerateResearchAnalysisFromHistoricalDataUseCase,
)
from app.domain.exceptions.domain_exceptions import (
    InvalidFactorModelError,
    InvalidPriceSeriesError,
    MLDatasetValidationError,
)
from app.presentation.dependencies.rate_limit_dependencies import rate_limit_ml_walk_forward
from app.presentation.dependencies.research_dependencies import (
    get_generate_research_analysis_from_historical_data_use_case,
)
from app.presentation.schemas.backtest_schema import RunBacktestResponseSchema
from app.presentation.schemas.ml_strategy_comparison_schema import (
    CompareMlStrategyToBaselineResponseSchema,
)
from app.presentation.schemas.portfolio_theory_schema import (
    AnalyzeCapmResponseSchema,
    RunFactorRegressionResponseSchema,
)
from app.presentation.schemas.research_analysis_schema import (
    GenerateResearchAnalysisHistoricalRequestSchema,
    GenerateResearchAnalysisHistoricalResponseSchema,
    GenerateResearchAnalysisRequestSchema,
    GenerateResearchAnalysisResponseSchema,
)
from app.presentation.schemas.risk_analytics_schema import CalculateVarResponseSchema

router = APIRouter(prefix="/research", tags=["Research & Analytics"])


def _build_response_schema(result) -> GenerateResearchAnalysisResponseSchema:
    """Konversi GenerateResearchAnalysisOutput -> response schema, dipakai BERSAMA oleh endpoint raw-array dan historical-data (TIDAK diduplikasi)."""
    return GenerateResearchAnalysisResponseSchema(
        backtest=RunBacktestResponseSchema(**result.backtest.__dict__),
        risk=CalculateVarResponseSchema(**result.risk.__dict__) if result.risk else None,
        benchmark=AnalyzeCapmResponseSchema(**result.benchmark.__dict__) if result.benchmark else None,
        factor=RunFactorRegressionResponseSchema(**result.factor.__dict__) if result.factor else None,
        ml_comparison=CompareMlStrategyToBaselineResponseSchema(**result.ml_comparison.__dict__)
        if result.ml_comparison
        else None,
        insights=result.insights,
    )


@router.post(
    "/analyze",
    response_model=GenerateResearchAnalysisResponseSchema,
    dependencies=[Depends(rate_limit_ml_walk_forward)],
)
async def analyze(
    request: GenerateResearchAnalysisRequestSchema,
) -> GenerateResearchAnalysisResponseSchema:
    """
    Menyusun hasil riset gabungan: backtest (WAJIB) + risk (opsional)
    + factor regression (opsional, kalau factor_returns disuplai) +
    ML walk-forward vs Buy & Hold comparison (opsional, kalau
    ml_features disuplai) -- lihat GenerateResearchAnalysisUseCase
    untuk urutan orkestrasi lengkap (SATU backtest, SATU risk calc,
    SATU factor regression, SATU ML comparison -- TIDAK ADA komputasi
    yang diulang).
    """
    if request.short_window >= request.long_window:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="short_window harus lebih kecil dari long_window",
        )

    try:
        use_case = GenerateResearchAnalysisUseCase()
        result = await use_case.execute(
            GenerateResearchAnalysisInput(
                prices=request.prices,
                short_window=request.short_window,
                long_window=request.long_window,
                initial_capital=request.initial_capital,
                transaction_cost_pct=request.transaction_cost_pct,
                slippage_pct=request.slippage_pct,
                include_trades=request.include_trades,
                include_risk=request.include_risk,
                var_confidence_level=request.var_confidence_level,
                benchmark_returns=request.benchmark_returns,
                risk_free_rate=request.risk_free_rate,
                factor_returns=request.factor_returns,
                ml_features=request.ml_features,
                ml_training_window=request.ml_training_window,
                ml_prediction_horizon=request.ml_prediction_horizon,
                ml_retrain_every=request.ml_retrain_every,
                ml_min_training_observations=request.ml_min_training_observations,
                ml_window_mode=request.ml_window_mode,
                ml_threshold=request.ml_threshold,
            )
        )
    except (MLDatasetValidationError, InvalidFactorModelError, InvalidPriceSeriesError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return _build_response_schema(result)


@router.post(
    "/analyze/historical",
    response_model=GenerateResearchAnalysisHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_ml_walk_forward)],
)
async def analyze_from_historical_data(
    request: GenerateResearchAnalysisHistoricalRequestSchema,
    use_case: GenerateResearchAnalysisFromHistoricalDataUseCase = Depends(
        get_generate_research_analysis_from_historical_data_use_case
    ),
) -> GenerateResearchAnalysisHistoricalResponseSchema:
    """
    Menyusun hasil riset gabungan dari symbol + rentang tanggal (bukan
    array harga mentah) -- meresolusi harga historis lewat Historical
    Market Data infra yang sudah ada (SAMA PERSIS dipakai CAPM/
    Fama-French/Backtest Strategy historical), lalu menjalankan
    GenerateResearchAnalysisUseCase yang SAMA PERSIS dengan POST
    /research/analyze. Factor/ML section TETAP opsional raw-array
    (tidak diresolusi otomatis dari symbol -- lihat
    GenerateResearchAnalysisFromHistoricalDataUseCase). Publik (tanpa
    autentikasi), konsisten dengan endpoint raw-array yang sudah ada.

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    historis gagal diresolusi (mis. Massive rate limit/auth/network)
    atau observasi historis tidak cukup.
    """
    if request.short_window >= request.long_window:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="short_window harus lebih kecil dari long_window",
        )

    try:
        output = await use_case.execute(
            GenerateResearchAnalysisFromHistoricalDataInput(
                symbol=request.symbol,
                start_date=request.start_date,
                end_date=request.end_date,
                short_window=request.short_window,
                long_window=request.long_window,
                initial_capital=request.initial_capital,
                transaction_cost_pct=request.transaction_cost_pct,
                slippage_pct=request.slippage_pct,
                include_trades=request.include_trades,
                include_risk=request.include_risk,
                var_confidence_level=request.var_confidence_level,
                benchmark_symbol=request.benchmark_symbol,
                risk_free_rate=request.risk_free_rate,
                factor_returns=request.factor_returns,
                ml_features=request.ml_features,
                ml_training_window=request.ml_training_window,
                ml_prediction_horizon=request.ml_prediction_horizon,
                ml_retrain_every=request.ml_retrain_every,
                ml_min_training_observations=request.ml_min_training_observations,
                ml_window_mode=request.ml_window_mode,
                ml_threshold=request.ml_threshold,
            )
        )
    except (MLDatasetValidationError, InvalidFactorModelError, InvalidPriceSeriesError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return GenerateResearchAnalysisHistoricalResponseSchema(
        status=output.status,
        result=_build_response_schema(output.result) if output.result else None,
        reason=output.reason,
        observations_used=output.observations_used,
        benchmark_reason=output.benchmark_reason,
    )
