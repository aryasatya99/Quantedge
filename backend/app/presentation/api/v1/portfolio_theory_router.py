"""
Presentation Layer: Portfolio Theory Router

Endpoint untuk CAPM, Portfolio Optimization, dan Efficient Frontier.
"""

from fastapi import APIRouter, Depends

from app.application.dto.portfolio_theory_dto import (
    AnalyzeCapmFromHistoricalDataInput,
    AnalyzeCapmInput,
    AnalyzePortfolioMetricsFromHistoricalDataInput,
    AnalyzePortfolioMetricsInput,
    BlackLittermanViewInput,
    EfficientFrontierFromHistoricalDataInput,
    EfficientFrontierInput,
    OptimizePortfolioFromHistoricalDataInput,
    OptimizePortfolioInput,
    RunBlackLittermanFromHistoricalDataInput,
    RunBlackLittermanInput,
    RunFactorRegressionInput,
    RunPortfolioRebalancingFromHistoricalDataInput,
)
from app.application.use_cases.analyze_capm import AnalyzeCapmUseCase
from app.application.use_cases.analyze_capm_from_historical_data import (
    AnalyzeCapmFromHistoricalDataUseCase,
)
from app.application.use_cases.analyze_portfolio_metrics import AnalyzePortfolioMetricsUseCase
from app.application.use_cases.analyze_portfolio_metrics_from_historical_data import (
    AnalyzePortfolioMetricsFromHistoricalDataUseCase,
)
from app.application.use_cases.get_efficient_frontier import GetEfficientFrontierUseCase
from app.application.use_cases.get_efficient_frontier_from_historical_data import (
    GetEfficientFrontierFromHistoricalDataUseCase,
)
from app.application.use_cases.optimize_portfolio import OptimizePortfolioUseCase
from app.application.use_cases.optimize_portfolio_from_historical_data import (
    OptimizePortfolioFromHistoricalDataUseCase,
)
from app.application.use_cases.run_black_litterman import RunBlackLittermanUseCase
from app.application.use_cases.run_black_litterman_from_historical_data import (
    RunBlackLittermanFromHistoricalDataUseCase,
)
from app.application.use_cases.run_factor_regression import RunFactorRegressionUseCase
from app.application.use_cases.run_portfolio_rebalancing_from_historical_data import (
    RunPortfolioRebalancingFromHistoricalDataUseCase,
)
from app.presentation.dependencies.portfolio_theory_dependencies import (
    get_analyze_capm_from_historical_data_use_case,
    get_analyze_portfolio_metrics_from_historical_data_use_case,
    get_efficient_frontier_from_historical_data_use_case,
    get_optimize_portfolio_from_historical_data_use_case,
    get_run_black_litterman_from_historical_data_use_case,
    get_run_portfolio_rebalancing_from_historical_data_use_case,
)
from app.presentation.dependencies.rate_limit_dependencies import rate_limit_capm
from app.presentation.schemas.portfolio_theory_schema import (
    AnalyzeCapmHistoricalRequestSchema,
    AnalyzeCapmHistoricalResponseSchema,
    AnalyzeCapmRequestSchema,
    AnalyzeCapmResponseSchema,
    AnalyzePortfolioMetricsHistoricalRequestSchema,
    AnalyzePortfolioMetricsHistoricalResponseSchema,
    AnalyzePortfolioMetricsRequestSchema,
    AnalyzePortfolioMetricsResponseSchema,
    BlackLittermanViewSchema,
    EfficientFrontierHistoricalRequestSchema,
    EfficientFrontierHistoricalResponseSchema,
    EfficientFrontierPointResponseSchema,
    EfficientFrontierRequestSchema,
    OptimizePortfolioHistoricalRequestSchema,
    OptimizePortfolioHistoricalResponseSchema,
    OptimizePortfolioRequestSchema,
    OptimizePortfolioResponseSchema,
    RunBlackLittermanHistoricalRequestSchema,
    RunBlackLittermanHistoricalResponseSchema,
    RunBlackLittermanRequestSchema,
    RunBlackLittermanResponseSchema,
    RunFactorRegressionRequestSchema,
    RunFactorRegressionResponseSchema,
    RunPortfolioRebalancingHistoricalRequestSchema,
    RunPortfolioRebalancingHistoricalResponseSchema,
    RunPortfolioRebalancingResponseSchema,
)

router = APIRouter(prefix="/portfolio-theory", tags=["Portfolio Theory"])


@router.post(
    "/capm", response_model=AnalyzeCapmResponseSchema, dependencies=[Depends(rate_limit_capm)]
)
def analyze_capm(request: AnalyzeCapmRequestSchema) -> AnalyzeCapmResponseSchema:
    """Menjalankan analisis CAPM: Beta, Expected Return, Alpha."""
    use_case = AnalyzeCapmUseCase()
    result = use_case.execute(AnalyzeCapmInput(
        asset_returns=request.asset_returns,
        market_returns=request.market_returns,
        risk_free_rate=request.risk_free_rate,
    ))
    return AnalyzeCapmResponseSchema(**result.__dict__)


@router.post(
    "/capm/historical",
    response_model=AnalyzeCapmHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_capm)],
)
async def analyze_capm_from_historical_data(
    request: AnalyzeCapmHistoricalRequestSchema,
    use_case: AnalyzeCapmFromHistoricalDataUseCase = Depends(
        get_analyze_capm_from_historical_data_use_case
    ),
) -> AnalyzeCapmHistoricalResponseSchema:
    """
    Menjalankan analisis CAPM dari symbol + rentang tanggal (bukan
    array return mentah) -- meresolusi return series lewat Historical
    Market Data infra, lalu menjalankan CAPMService yang sama persis
    dengan POST /portfolio-theory/capm. Publik (tanpa autentikasi),
    konsisten dengan endpoint CAPM yang sudah ada -- data historis
    harga bukan data pribadi milik user mana pun.

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    historis gagal diresolusi (mis. Massive rate limit/auth/network)
    atau observasi yang overlap tidak cukup.
    """
    result = await use_case.execute(
        AnalyzeCapmFromHistoricalDataInput(
            asset_symbol=request.asset_symbol,
            market_symbol=request.market_symbol,
            start_date=request.start_date,
            end_date=request.end_date,
            risk_free_rate=request.risk_free_rate,
        )
    )
    return AnalyzeCapmHistoricalResponseSchema(
        status=result.status,
        result=AnalyzeCapmResponseSchema(**result.result.__dict__) if result.result else None,
        reason=result.reason,
        observations_used=result.observations_used,
    )


@router.post("/optimize", response_model=OptimizePortfolioResponseSchema)
def optimize_portfolio(request: OptimizePortfolioRequestSchema) -> OptimizePortfolioResponseSchema:
    """Mencari bobot portfolio optimal (Minimum Variance atau Maximum Sharpe)."""
    use_case = OptimizePortfolioUseCase()
    result = use_case.execute(OptimizePortfolioInput(
        returns_matrix=request.returns_matrix,
        optimization_type=request.optimization_type,
        risk_free_rate=request.risk_free_rate,
    ))
    return OptimizePortfolioResponseSchema(**result.__dict__)


@router.post(
    "/optimize/historical",
    response_model=OptimizePortfolioHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_capm)],
)
async def optimize_portfolio_from_historical_data(
    request: OptimizePortfolioHistoricalRequestSchema,
    use_case: OptimizePortfolioFromHistoricalDataUseCase = Depends(
        get_optimize_portfolio_from_historical_data_use_case
    ),
) -> OptimizePortfolioHistoricalResponseSchema:
    """
    Mencari bobot portfolio optimal (Minimum Variance atau Maximum
    Sharpe) dari daftar symbol + rentang tanggal (bukan returns_matrix
    mentah) -- meresolusi return N-symbol lewat Historical Market Data
    infra yang sudah ada, lalu menjalankan PortfolioOptimizationService
    yang SAMA PERSIS dengan POST /portfolio-theory/optimize. Publik
    (tanpa autentikasi), konsisten dengan endpoint raw-array yang
    sudah ada.

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    historis gagal diresolusi untuk symbol mana pun, atau observasi
    overlap tidak cukup.
    """
    output = await use_case.execute(
        OptimizePortfolioFromHistoricalDataInput(
            symbols=request.symbols,
            start_date=request.start_date,
            end_date=request.end_date,
            optimization_type=request.optimization_type,
            risk_free_rate=request.risk_free_rate,
        )
    )
    return OptimizePortfolioHistoricalResponseSchema(
        status=output.status,
        result=OptimizePortfolioResponseSchema(**output.result.__dict__) if output.result else None,
        reason=output.reason,
        observations_used=output.observations_used,
    )


def _build_black_litterman_response_schema(result) -> RunBlackLittermanResponseSchema:
    """
    Konversi RunBlackLittermanOutput -> response schema, dipakai
    BERSAMA oleh endpoint raw-array dan historical-data (TIDAK
    diduplikasi) -- `views` dikonversi eksplisit (bukan **dict blind
    unpack) karena isinya list dataclass, bukan primitive.
    """
    return RunBlackLittermanResponseSchema(
        symbols=result.symbols,
        equilibrium_weights=result.equilibrium_weights,
        equilibrium_returns=result.equilibrium_returns,
        posterior_returns=result.posterior_returns,
        risk_aversion=result.risk_aversion,
        tau=result.tau,
        views=[
            BlackLittermanViewSchema(
                symbol=v.symbol, view_return=v.view_return, confidence=v.confidence
            )
            for v in result.views
        ],
        weights=result.weights,
        expected_return=result.expected_return,
        volatility=result.volatility,
        sharpe_ratio=result.sharpe_ratio,
    )


@router.post("/black-litterman", response_model=RunBlackLittermanResponseSchema)
def run_black_litterman(
    request: RunBlackLittermanRequestSchema,
) -> RunBlackLittermanResponseSchema:
    """
    Menghitung equilibrium returns (pi = delta*Sigma*w_mkt) + posterior
    returns Black-Litterman (blending equilibrium dengan investor
    views), lalu mengoptimalkan portfolio (Minimum Variance atau
    Maximum Sharpe) terhadap posterior returns tsb -- lewat
    PortfolioOptimizationService yang SUDAH ADA (TIDAK ADA engine
    optimasi kedua), lihat BlackLittermanService untuk detail
    matematis lengkap.

    TIDAK ADA sumber market-cap riil di aplikasi ini --
    `equilibrium_weights` HARUS disuplai eksplisit (long-only, sum=1).
    """
    use_case = RunBlackLittermanUseCase()
    result = use_case.execute(
        RunBlackLittermanInput(
            symbols=request.symbols,
            returns_matrix=request.returns_matrix,
            equilibrium_weights=request.equilibrium_weights,
            views=[
                BlackLittermanViewInput(
                    symbol=v.symbol, view_return=v.view_return, confidence=v.confidence
                )
                for v in request.views
            ],
            risk_aversion=request.risk_aversion,
            tau=request.tau,
            optimization_type=request.optimization_type,
            risk_free_rate=request.risk_free_rate,
        )
    )
    return _build_black_litterman_response_schema(result)


@router.post(
    "/black-litterman/historical",
    response_model=RunBlackLittermanHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_capm)],
)
async def run_black_litterman_from_historical_data(
    request: RunBlackLittermanHistoricalRequestSchema,
    use_case: RunBlackLittermanFromHistoricalDataUseCase = Depends(
        get_run_black_litterman_from_historical_data_use_case
    ),
) -> RunBlackLittermanHistoricalResponseSchema:
    """
    SAMA PERSIS POST /portfolio-theory/black-litterman, kecuali
    `returns_matrix` diganti daftar symbol + rentang tanggal --
    meresolusi return N-symbol lewat Historical Market Data infra yang
    sudah ada (SAMA PERSIS dipakai POST /portfolio-theory/optimize/
    historical). Publik (tanpa autentikasi), konsisten dengan endpoint
    raw-array yang sudah ada.

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    historis gagal diresolusi untuk symbol mana pun, atau observasi
    overlap tidak cukup.
    """
    output = await use_case.execute(
        RunBlackLittermanFromHistoricalDataInput(
            symbols=request.symbols,
            start_date=request.start_date,
            end_date=request.end_date,
            equilibrium_weights=request.equilibrium_weights,
            views=[
                BlackLittermanViewInput(
                    symbol=v.symbol, view_return=v.view_return, confidence=v.confidence
                )
                for v in request.views
            ],
            risk_aversion=request.risk_aversion,
            tau=request.tau,
            optimization_type=request.optimization_type,
            risk_free_rate=request.risk_free_rate,
        )
    )
    return RunBlackLittermanHistoricalResponseSchema(
        status=output.status,
        result=_build_black_litterman_response_schema(output.result) if output.result else None,
        reason=output.reason,
        observations_used=output.observations_used,
    )


@router.post("/efficient-frontier", response_model=list[EfficientFrontierPointResponseSchema])
def get_efficient_frontier(
    request: EfficientFrontierRequestSchema,
) -> list[EfficientFrontierPointResponseSchema]:
    """Membangun kurva Efficient Frontier."""
    use_case = GetEfficientFrontierUseCase()
    results = use_case.execute(EfficientFrontierInput(
        returns_matrix=request.returns_matrix,
        num_points=request.num_points,
    ))
    return [EfficientFrontierPointResponseSchema(**r.__dict__) for r in results]


@router.post(
    "/efficient-frontier/historical",
    response_model=EfficientFrontierHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_capm)],
)
async def get_efficient_frontier_from_historical_data(
    request: EfficientFrontierHistoricalRequestSchema,
    use_case: GetEfficientFrontierFromHistoricalDataUseCase = Depends(
        get_efficient_frontier_from_historical_data_use_case
    ),
) -> EfficientFrontierHistoricalResponseSchema:
    """
    Membangun kurva Efficient Frontier dari daftar symbol + rentang
    tanggal (bukan returns_matrix mentah) -- meresolusi return
    N-symbol lewat Historical Market Data infra yang sudah ada, lalu
    menjalankan PortfolioOptimizationService yang SAMA PERSIS dengan
    POST /portfolio-theory/efficient-frontier. Publik (tanpa
    autentikasi), konsisten dengan endpoint raw-array yang sudah ada.

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    historis gagal diresolusi untuk symbol mana pun, atau observasi
    overlap tidak cukup.
    """
    output = await use_case.execute(
        EfficientFrontierFromHistoricalDataInput(
            symbols=request.symbols,
            start_date=request.start_date,
            end_date=request.end_date,
            num_points=request.num_points,
        )
    )
    return EfficientFrontierHistoricalResponseSchema(
        status=output.status,
        result=[EfficientFrontierPointResponseSchema(**r.__dict__) for r in output.result]
        if output.result is not None
        else None,
        reason=output.reason,
        observations_used=output.observations_used,
    )


@router.post(
    "/metrics",
    response_model=AnalyzePortfolioMetricsResponseSchema,
    dependencies=[Depends(rate_limit_capm)],
)
def analyze_portfolio_metrics(
    request: AnalyzePortfolioMetricsRequestSchema,
) -> AnalyzePortfolioMetricsResponseSchema:
    """
    Mengevaluasi SATU portfolio dengan bobot yang SUDAH ditentukan
    caller: expected return, variance, volatility, Sharpe ratio, serta
    covariance & correlation matrix -- beda dari /optimize atau
    /efficient-frontier yang MENCARI bobot optimal. weights HARUS
    berjumlah 1.0 dan long-only (>=0, short-selling belum didukung,
    lihat PortfolioOptimizationService).
    """
    use_case = AnalyzePortfolioMetricsUseCase()
    result = use_case.execute(AnalyzePortfolioMetricsInput(
        returns_matrix=request.returns_matrix,
        weights=request.weights,
        risk_free_rate=request.risk_free_rate,
    ))
    return AnalyzePortfolioMetricsResponseSchema(**result.__dict__)


@router.post(
    "/metrics/historical",
    response_model=AnalyzePortfolioMetricsHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_capm)],
)
async def analyze_portfolio_metrics_from_historical_data(
    request: AnalyzePortfolioMetricsHistoricalRequestSchema,
    use_case: AnalyzePortfolioMetricsFromHistoricalDataUseCase = Depends(
        get_analyze_portfolio_metrics_from_historical_data_use_case
    ),
) -> AnalyzePortfolioMetricsHistoricalResponseSchema:
    """
    Mengevaluasi SATU portfolio (bobot SUDAH ditentukan caller) dari
    daftar symbol + rentang tanggal (bukan returns_matrix mentah) --
    meresolusi return N-symbol lewat Historical Market Data infra yang
    sudah ada, lalu menjalankan PortfolioMathService yang SAMA PERSIS
    dengan POST /portfolio-theory/metrics. Publik (tanpa autentikasi),
    konsisten dengan endpoint raw-array yang sudah ada.

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    historis gagal diresolusi untuk symbol mana pun, jumlah `weights`
    tidak sama dengan jumlah `symbols`, atau observasi overlap tidak
    cukup.
    """
    output = await use_case.execute(
        AnalyzePortfolioMetricsFromHistoricalDataInput(
            symbols=request.symbols,
            start_date=request.start_date,
            end_date=request.end_date,
            weights=request.weights,
            risk_free_rate=request.risk_free_rate,
        )
    )
    return AnalyzePortfolioMetricsHistoricalResponseSchema(
        status=output.status,
        result=AnalyzePortfolioMetricsResponseSchema(**output.result.__dict__)
        if output.result
        else None,
        reason=output.reason,
        observations_used=output.observations_used,
    )


@router.post(
    "/factor-model",
    response_model=RunFactorRegressionResponseSchema,
    dependencies=[Depends(rate_limit_capm)],
)
def run_factor_regression(
    request: RunFactorRegressionRequestSchema,
) -> RunFactorRegressionResponseSchema:
    """
    Regresi Generic Multi-Factor Model (R = alpha + F*beta + epsilon)
    via OLS -- `factor_returns` bebas ditentukan caller (BEDA dari
    GET/POST /factors yang sudah ada, yang menghitung exposure
    PER-FACTOR univariate terhadap whitelist Market/Size/Value/dst
    untuk PORTFOLIO user yang sedang login; endpoint ini adalah regresi
    SIMULTAN raw-array publik, konsisten dengan /capm & /metrics).
    Kegagalan validasi (panjang tidak sama, observasi tidak cukup,
    NaN/Infinity, design matrix rank-deficient) otomatis dipetakan ke
    HTTP 400 lewat fallback handler DomainError global.
    """
    use_case = RunFactorRegressionUseCase()
    result = use_case.execute(RunFactorRegressionInput(
        asset_returns=request.asset_returns,
        factor_returns=request.factor_returns,
    ))
    return RunFactorRegressionResponseSchema(**result.__dict__)


@router.post(
    "/rebalance/historical",
    response_model=RunPortfolioRebalancingHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_capm)],
)
async def run_portfolio_rebalancing_from_historical_data(
    request: RunPortfolioRebalancingHistoricalRequestSchema,
    use_case: RunPortfolioRebalancingFromHistoricalDataUseCase = Depends(
        get_run_portfolio_rebalancing_from_historical_data_use_case
    ),
) -> RunPortfolioRebalancingHistoricalResponseSchema:
    """
    Milestone 20 -- mensimulasikan bagaimana portfolio N-symbol
    berevolusi kalau bobotnya dijaga dekat `target_weights` lewat
    rebalancing PERIODIC (monthly/quarterly/yearly) atau THRESHOLD
    (deviasi bobot > `threshold`). BUKAN broker/execution simulator --
    beroperasi pada bobot portfolio & return harian yang diresolusi
    lewat Historical Market Data infra yang SUDAH ADA (SAMA dipakai
    /optimize/historical, /metrics/historical, dst), REUSE PERSIS model
    biaya transaksi Milestone 19 (commission/slippage/spread/fixed_fee)
    diterapkan pada turnover portfolio-level tiap rebalance event.

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    historis gagal diresolusi untuk symbol mana pun, jumlah
    `target_weights`/`initial_weights` tidak sama dengan jumlah
    `symbols`, atau observasi overlap tidak cukup.
    """
    output = await use_case.execute(
        RunPortfolioRebalancingFromHistoricalDataInput(
            symbols=request.symbols,
            start_date=request.start_date,
            end_date=request.end_date,
            target_weights=request.target_weights,
            mode=request.mode,
            frequency=request.frequency,
            threshold=request.threshold,
            initial_weights=request.initial_weights,
            initial_capital=request.initial_capital,
            transaction_cost_pct=request.transaction_cost_pct,
            slippage_pct=request.slippage_pct,
            spread_cost_pct=request.spread_cost_pct,
            fixed_fee=request.fixed_fee,
        )
    )
    return RunPortfolioRebalancingHistoricalResponseSchema(
        status=output.status,
        result=RunPortfolioRebalancingResponseSchema(
            net_equity_curve=output.result.net_equity_curve,
            gross_equity_curve=output.result.gross_equity_curve,
            total_return=output.result.total_return,
            gross_return=output.result.gross_return,
            annualized_return=output.result.annualized_return,
            annualized_volatility=output.result.annualized_volatility,
            sharpe_ratio=output.result.sharpe_ratio,
            sortino_ratio=output.result.sortino_ratio,
            max_drawdown=output.result.max_drawdown,
            num_rebalances=output.result.num_rebalances,
            total_turnover=output.result.total_turnover,
            total_transaction_cost=output.result.total_transaction_cost,
            events=[
                {"date": e.date, "reason": e.reason, "turnover": e.turnover, "cost": e.cost}
                for e in output.result.events
            ],
        )
        if output.result
        else None,
        reason=output.reason,
        observations_used=output.observations_used,
    )
