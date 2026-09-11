"""
Use Case: BacktestStrategyFromHistoricalDataUseCase

Titik integrasi Strategy Builder <-> Historical Market Data infra.
TIDAK ADA engine backtesting baru di sini -- use case ini HANYA:

1. Memuat StrategyDefinition milik user (dengan cek ownership -- SAMA
   PERSIS dengan BacktestStrategyUseCase yang sudah ada).
2. Menghitung period indicator terbesar yang dipakai strategi
   (StrategyDefinition.max_indicator_period()) untuk menentukan berapa
   observasi minimum yang dibutuhkan.
3. Mengambil harga historis lewat GetHistoricalMarketDataUseCase yang
   SUDAH ADA (reuse penuh, infra yang sama dipakai CAPM/Fama-French/
   Factor Model).
4. Mengonversi bar historis menjadi pd.Series harga close -- format
   yang SUDAH diharapkan BacktestingService, TIDAK ADA transformasi
   data baru.
5. Membangun DynamicStrategy dari StrategyDefinition yang SUDAH ADA.
6. Memanggil BacktestingService.run() yang SUDAH ADA -- persis fungsi
   yang sama dipakai BacktestStrategyUseCase (raw-array) dan
   RunBacktestUseCase (Moving Average Crossover langsung).

Kegagalan resolusi historis (mis. Massive rate limit/auth/network,
symbol tidak valid, observasi kurang) TIDAK melempar exception -- dikembalikan sebagai
status UNAVAILABLE + reason yang jelas, konsisten dengan pola
CAPM/Fama-French/Factor Model historical-data use case. Kegagalan
ownership (StrategyNotFoundError/UnauthorizedStrategyAccessError)
TETAP melempar exception seperti BacktestStrategyUseCase yang sudah
ada, supaya router bisa memetakannya ke 404/403 seperti biasa.

BENCHMARK COMPARISON (opsional, `benchmark_symbol`):
Kalau disuplai, deret return benchmark diresolusi lewat
GetReturnSeriesUseCase yang dibangun dari
`get_historical_market_data_use_case` yang SAMA (reuse penuh instance,
provider/cache/request-coalescing yang sudah ada TIDAK PERNAH
di-bypass), lalu diselaraskan dengan return strategi (dari equity_curve)
berdasarkan tanggal lewat ReturnSeriesService.align yang SUDAH ADA
(irisan tanggal, TIDAK PERNAH forward-fill/interpolasi) sebelum
diserahkan ke BacktestBenchmarkComparisonService (yang mendelegasikan
alpha/beta ke CAPMService.analyze() -- TIDAK ADA rumus beta/alpha
kedua). Kegagalan resolusi benchmark ATAU observasi overlap yang tidak
cukup TIDAK menggagalkan backtest utama yang sudah berhasil -- hanya
benchmark_return/alpha/beta yang tetap None, backtest tetap
status=AVAILABLE dengan metrik yang sudah ada apa adanya (benchmark
bersifat aditif terhadap hasil yang valid, bukan syarat).

INTEGRASI ML SIGNAL ENGINE (opsional, backward compatible):
Kalau StrategyDefinition memakai operand ML_SIGNAL/ML_PROBABILITY
(lihat StrategyDefinition.uses_ml_operands()), use case ini
me-resolve SATU MLStrategyContext lewat GenerateMLSignalUseCase yang
SUDAH ADA (ML Signal Engine tetap satu-satunya sumber
feature-engineering/inference/probability, TIDAK ADA logic ML baru di
sini) memakai prices historis yang SAMA yang sudah diambil untuk
backtest -- TIDAK ADA panggilan/permintaan data historis kedua.
Kegagalan resolusi (belum ada model terlatih untuk symbol tersebut,
dataset tidak valid) mengembalikan UNAVAILABLE + reason yang jelas,
TIDAK PERNAH melatih model baru secara diam-diam saat evaluasi
strategy. Strategy TANPA operand ML sama sekali tidak terpengaruh --
`generate_ml_signal_use_case` bahkan tidak pernah dipanggil.
"""

import pandas as pd

from app.application.dto.backtest_dto import RunBacktestOutput, trade_output_from_domain
from app.application.dto.historical_market_data_dto import (
    GetHistoricalPricesInput,
    GetReturnSeriesInput,
)
from app.application.dto.ml_signal_dto import GenerateMLSignalInput
from app.application.dto.strategy_dto import (
    BacktestStrategyFromHistoricalDataInput,
    BacktestStrategyFromHistoricalDataOutput,
)
from app.application.use_cases.generate_ml_signal import GenerateMLSignalUseCase
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar
from app.domain.entities.ml_strategy_context import MLStrategyContext
from app.domain.exceptions.domain_exceptions import (
    DomainError,
    StrategyNotFoundError,
    UnauthorizedStrategyAccessError,
)
from app.domain.repositories.strategy_repository import StrategyRepository
from app.domain.services.backtest_benchmark_comparison_service import (
    BacktestBenchmarkComparisonService,
)
from app.domain.services.backtesting_service import BacktestingService
from app.domain.services.return_series_service import ReturnSeriesService
from app.domain.services.strategies.dynamic_strategy import DynamicStrategy
from app.domain.services.trade_reconstruction_service import TradeReconstructionService
from app.domain.value_objects.analysis_availability import AnalysisAvailability

# Sama dengan batas minimum yang sudah dipakai /backtest/run dan
# /strategies/{id}/backtest (raw-array) -- lihat backtest_schema.py &
# strategy_schema.py. Buffer +10 di atas period indicator terbesar
# supaya strategi punya cukup titik SETELAH indicator berhenti NaN
# untuk benar-benar menghasilkan sinyal, bukan cuma memenuhi panjang minimum.
_BASELINE_MIN_OBSERVATIONS = 60
_LOOKBACK_BUFFER = 10
_DEFAULT_ML_MODEL_NAME = "xgboost_signal_v1"


class BacktestStrategyFromHistoricalDataUseCase:
    """Use case untuk menjalankan backtest strategy dari symbol + rentang tanggal (bukan array mentah)."""

    def __init__(
        self,
        strategy_repository: StrategyRepository,
        get_historical_market_data_use_case: GetHistoricalMarketDataUseCase,
        generate_ml_signal_use_case: GenerateMLSignalUseCase | None = None,
    ) -> None:
        self._strategy_repository = strategy_repository
        self._get_historical_market_data_use_case = get_historical_market_data_use_case
        self._generate_ml_signal_use_case = generate_ml_signal_use_case

    async def execute(
        self, input_data: BacktestStrategyFromHistoricalDataInput
    ) -> BacktestStrategyFromHistoricalDataOutput:
        strategy = await self._strategy_repository.find_by_id(input_data.strategy_id)
        if strategy is None:
            raise StrategyNotFoundError(
                f"Strategy dengan id {input_data.strategy_id} tidak ditemukan"
            )
        if strategy.user_id != input_data.user_id:
            raise UnauthorizedStrategyAccessError(
                "Anda tidak memiliki akses untuk menjalankan backtest strategy ini"
            )

        min_required_observations = max(
            _BASELINE_MIN_OBSERVATIONS, strategy.max_indicator_period() + _LOOKBACK_BUFFER
        )

        try:
            historical_result = await self._get_historical_market_data_use_case.execute(
                GetHistoricalPricesInput(
                    symbol=input_data.symbol,
                    start_date=input_data.start_date,
                    end_date=input_data.end_date,
                )
            )
        except DomainError as exc:
            return BacktestStrategyFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=0,
            )

        bars = historical_result.bars
        if len(bars) < min_required_observations:
            return BacktestStrategyFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"Only {len(bars)} historical observation(s) available for "
                    f"{input_data.symbol} in the requested range -- at least "
                    f"{min_required_observations} are required for this strategy "
                    f"(largest indicator period: {strategy.max_indicator_period()})."
                ),
                observations_used=len(bars),
            )

        prices = pd.Series([b.close for b in bars])

        ml_context: MLStrategyContext | None = None
        if strategy.uses_ml_operands():
            if self._generate_ml_signal_use_case is None:
                return BacktestStrategyFromHistoricalDataOutput(
                    status=AnalysisAvailability.UNAVAILABLE,
                    result=None,
                    reason="Strategy uses ML operands but no ML Signal Engine is configured.",
                    observations_used=len(bars),
                )

            model_name = strategy.ml_model_name() or _DEFAULT_ML_MODEL_NAME
            try:
                signal_result = await self._generate_ml_signal_use_case.execute(
                    GenerateMLSignalInput(
                        symbol=input_data.symbol,
                        prices=[float(b.close) for b in bars],
                        model_name=model_name,
                    )
                )
            except DomainError as exc:
                return BacktestStrategyFromHistoricalDataOutput(
                    status=AnalysisAvailability.UNAVAILABLE,
                    result=None,
                    reason=str(exc),
                    observations_used=len(bars),
                )

            ml_context = MLStrategyContext(
                signal=signal_result.signal,
                probability_up=signal_result.probability,
                model_name=signal_result.model_name,
            )

        dynamic_strategy = DynamicStrategy(strategy, ml_context=ml_context)

        state = BacktestingService.run_with_internal_state(
            prices=prices,
            strategy=dynamic_strategy,
            initial_capital=input_data.initial_capital,
            transaction_cost_pct=input_data.transaction_cost_pct,
            slippage_pct=input_data.slippage_pct,
            spread_cost_pct=input_data.spread_cost_pct,
            fixed_fee=input_data.fixed_fee,
        )
        result = state.result

        trades = trade_stats = None
        if input_data.include_trades:
            domain_trades = TradeReconstructionService.reconstruct(
                state.executed_position, state.strategy_returns_after_cost
            )
            # entry_index/exit_index selalu index valid dalam `bars`
            # (0..len(bars)-1) -- prices dibangun langsung dari
            # [b.close for b in bars], jadi index-nya berkorespondensi
            # 1:1, TIDAK ADA data historis kedua yang diambil di sini.
            trades = [
                trade_output_from_domain(
                    t,
                    entry_date=bars[t.entry_index].date,
                    exit_date=bars[t.exit_index].date,
                )
                for t in domain_trades
            ]
            trade_stats = TradeReconstructionService.compute_stats(domain_trades)

        benchmark_return, alpha, beta = await self._resolve_benchmark_comparison(
            input_data, bars, result.equity_curve
        )

        return BacktestStrategyFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=RunBacktestOutput(
                total_return=result.total_return,
                annualized_return=result.annualized_return,
                annualized_volatility=result.annualized_volatility,
                sharpe_ratio=result.sharpe_ratio,
                sortino_ratio=result.sortino_ratio,
                calmar_ratio=result.calmar_ratio,
                max_drawdown=result.max_drawdown,
                max_drawdown_duration=result.max_drawdown_duration,
                recovery_duration=result.recovery_duration,
                recovery_factor=result.recovery_factor,
                num_trades=result.num_trades,
                win_rate=result.win_rate,
                equity_curve=result.equity_curve,
                gross_return=result.gross_return,
                total_transaction_cost=result.total_transaction_cost,
                benchmark_return=benchmark_return,
                alpha=alpha,
                beta=beta,
                trades=trades,
                trade_stats=trade_stats,
            ),
            reason=None,
            observations_used=len(bars),
        )

    async def _resolve_benchmark_comparison(
        self,
        input_data: BacktestStrategyFromHistoricalDataInput,
        bars: list[HistoricalPriceBar],
        equity_curve: list[float],
    ) -> tuple[float | None, float | None, float | None]:
        """
        Mengembalikan (benchmark_return, alpha, beta) -- ketiganya None
        kalau `benchmark_symbol` tidak disuplai, gagal diresolusi, atau
        observasi overlap tidak cukup. TIDAK PERNAH melempar exception ke
        caller (backtest utama yang sudah berhasil tidak boleh gagal
        gara-gara benchmark opsional).
        """
        if input_data.benchmark_symbol is None:
            return None, None, None

        try:
            benchmark_result = await GetReturnSeriesUseCase(
                self._get_historical_market_data_use_case
            ).execute(
                GetReturnSeriesInput(
                    symbol=input_data.benchmark_symbol,
                    start_date=input_data.start_date,
                    end_date=input_data.end_date,
                )
            )
        except DomainError:
            return None, None, None

        strategy_returns = pd.Series(equity_curve).pct_change().dropna().tolist()
        strategy_dates = [b.date for b in bars[1:]]

        aligned_strategy_returns, aligned_benchmark_returns = ReturnSeriesService.align(
            strategy_dates,
            strategy_returns,
            benchmark_result.dates,
            benchmark_result.returns,
        )

        comparison = BacktestBenchmarkComparisonService.compare(
            strategy_returns=aligned_strategy_returns,
            benchmark_returns=aligned_benchmark_returns,
            risk_free_rate=input_data.risk_free_rate,
        )
        if comparison is None:
            return None, None, None

        return comparison.benchmark_return, comparison.alpha, comparison.beta
