"""
Use Case: GenerateResearchAnalysisFromHistoricalDataUseCase

Titik integrasi Research Analysis <-> Historical Market Data infra.
TIDAK ADA kalkulasi/orkestrasi baru di sini -- use case ini HANYA: (1)
mengambil harga historis lewat GetHistoricalMarketDataUseCase yang
SUDAH ADA (reuse penuh, infra yang sama dipakai CAPM/Fama-French/
Backtest Strategy historical), (2) mengonversi bar historis menjadi
`prices: list[float]` -- format yang SUDAH diharapkan
GenerateResearchAnalysisUseCase, lalu (3) memanggil
GenerateResearchAnalysisUseCase yang SUDAH ADA APA ADANYA (SATU
backtest, SATU risk calc, SATU factor regression opsional, SATU ML
comparison opsional -- lihat use case tersebut).

Factor/ML section TETAP butuh `factor_returns`/`ml_features` mentah
dari caller (TIDAK diresolusi otomatis dari symbol) -- aplikasi ini
tidak punya sumber SMB/HML/RMW/CMA historis maupun feature-engineering
pipeline otomatis dari harga historis. Mengarang salah satu dilarang
keras oleh brief task, jadi section itu tetap None (unavailable) kalau
caller tidak menyuplainya secara eksplisit -- SAMA PERSIS perilaku
raw-array /research/analyze.

Benchmark section (Milestone 14) BERBEDA -- `benchmark_symbol` BISA
diresolusi otomatis (SAMA PERSIS `market_symbol` pada
AnalyzeCapmFromHistoricalDataUseCase) karena Historical Market Data
infra yang SUDAH ADA cukup untuk itu (tidak butuh SMB/HML/dsb).
Setelah GenerateResearchAnalysisUseCase (langkah utama) selesai, deret
return strategi diturunkan ULANG lewat
GenerateResearchAnalysisUseCase.derive_strategy_returns (SATU-SATUNYA
definisi formula itu, di-reuse -- BUKAN duplikasi) dan diselaraskan
by-date dengan return benchmark lewat ReturnSeriesService.align() yang
SUDAH ADA (SAMA PERSIS dipakai CAPM/Fama-French N-way alignment,
TIDAK PERNAH forward-fill/interpolasi), lalu SATU panggilan
AnalyzeCapmUseCase. Kegagalan resolusi/alignment benchmark TIDAK
membuat SELURUH request UNAVAILABLE (analisis utama tetap valid) --
`result.benchmark` tetap None dan `benchmark_reason` di output
menjelaskan alasannya, TIDAK PERNAH dikarang jadi hasil CAPM palsu.

Kegagalan resolusi historis (mis. Massive rate limit/auth/network,
symbol tidak valid, observasi kurang) TIDAK melempar exception --
dikembalikan sebagai status UNAVAILABLE + reason yang jelas, konsisten
dengan pola CAPM/Fama-French/Backtest Strategy historical-data use
case.
"""

import dataclasses

from app.application.dto.historical_market_data_dto import GetHistoricalPricesInput
from app.application.dto.portfolio_theory_dto import AnalyzeCapmInput
from app.application.dto.research_analysis_dto import (
    GenerateResearchAnalysisFromHistoricalDataInput,
    GenerateResearchAnalysisFromHistoricalDataOutput,
    GenerateResearchAnalysisInput,
)
from app.application.use_cases.analyze_capm import AnalyzeCapmUseCase
from app.application.use_cases.generate_research_analysis import GenerateResearchAnalysisUseCase
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.domain.exceptions.domain_exceptions import DomainError
from app.domain.services.return_series_service import ReturnSeriesService
from app.domain.value_objects.analysis_availability import AnalysisAvailability

# Sama dengan batas minimum yang sudah dipakai POST /research/analyze
# raw-array (lihat GenerateResearchAnalysisRequestSchema.prices,
# min_length=60).
_MIN_OBSERVATIONS = 60
# SAMA PERSIS _MIN_RETURNS_FOR_BENCHMARK di GenerateResearchAnalysisUseCase.
_MIN_BENCHMARK_OBSERVATIONS = 2


class GenerateResearchAnalysisFromHistoricalDataUseCase:
    """Use case untuk menyusun hasil riset gabungan dari symbol + rentang tanggal."""

    def __init__(
        self,
        get_historical_market_data_use_case: GetHistoricalMarketDataUseCase,
        generate_research_analysis_use_case: GenerateResearchAnalysisUseCase | None = None,
    ) -> None:
        self._get_historical_market_data_use_case = get_historical_market_data_use_case
        self._generate_research_analysis_use_case = (
            generate_research_analysis_use_case or GenerateResearchAnalysisUseCase()
        )

    async def execute(
        self, input_data: GenerateResearchAnalysisFromHistoricalDataInput
    ) -> GenerateResearchAnalysisFromHistoricalDataOutput:
        try:
            historical_result = await self._get_historical_market_data_use_case.execute(
                GetHistoricalPricesInput(
                    symbol=input_data.symbol,
                    start_date=input_data.start_date,
                    end_date=input_data.end_date,
                )
            )
        except DomainError as exc:
            return GenerateResearchAnalysisFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=0,
            )

        bars = historical_result.bars
        if len(bars) < _MIN_OBSERVATIONS:
            return GenerateResearchAnalysisFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"Only {len(bars)} historical observation(s) available for "
                    f"{input_data.symbol} in the requested range -- at least "
                    f"{_MIN_OBSERVATIONS} are required for research analysis."
                ),
                observations_used=len(bars),
            )

        prices = [float(b.close) for b in bars]

        result = await self._generate_research_analysis_use_case.execute(
            GenerateResearchAnalysisInput(
                prices=prices,
                short_window=input_data.short_window,
                long_window=input_data.long_window,
                initial_capital=input_data.initial_capital,
                transaction_cost_pct=input_data.transaction_cost_pct,
                slippage_pct=input_data.slippage_pct,
                include_trades=input_data.include_trades,
                include_risk=input_data.include_risk,
                var_confidence_level=input_data.var_confidence_level,
                risk_free_rate=input_data.risk_free_rate,
                factor_returns=input_data.factor_returns,
                ml_features=input_data.ml_features,
                ml_training_window=input_data.ml_training_window,
                ml_prediction_horizon=input_data.ml_prediction_horizon,
                ml_retrain_every=input_data.ml_retrain_every,
                ml_min_training_observations=input_data.ml_min_training_observations,
                ml_window_mode=input_data.ml_window_mode,
                ml_threshold=input_data.ml_threshold,
            )
        )

        benchmark_reason: str | None = None
        if input_data.benchmark_symbol is not None:
            result, benchmark_reason = await self._attach_benchmark(
                result=result,
                asset_bars=bars,
                benchmark_symbol=input_data.benchmark_symbol,
                start_date=input_data.start_date,
                end_date=input_data.end_date,
                risk_free_rate=input_data.risk_free_rate,
            )

        return GenerateResearchAnalysisFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=result,
            reason=None,
            observations_used=len(bars),
            benchmark_reason=benchmark_reason,
        )

    async def _attach_benchmark(
        self,
        *,
        result,
        asset_bars,
        benchmark_symbol: str,
        start_date,
        end_date,
        risk_free_rate: float,
    ):
        """
        Meresolusi benchmark_symbol SECARA TERPISAH (sekuensial, SETELAH
        analisis utama selesai -- BUKAN asyncio.gather, tidak menyentuh
        AsyncSession sama sekali di sini tapi tetap sekuensial demi
        konsistensi & determinisme), lalu align by-date & CAPM. Selalu
        mengembalikan (result, reason) -- result TIDAK PERNAH memuat
        benchmark palsu; `reason` None hanya kalau berhasil.
        """
        try:
            benchmark_historical = await self._get_historical_market_data_use_case.execute(
                GetHistoricalPricesInput(
                    symbol=benchmark_symbol, start_date=start_date, end_date=end_date
                )
            )
        except DomainError as exc:
            return result, str(exc)

        benchmark_bars = benchmark_historical.bars
        if len(benchmark_bars) < 2:
            return result, (
                f"Only {len(benchmark_bars)} historical observation(s) available for "
                f"benchmark {benchmark_symbol} in the requested range -- at least 2 are "
                "required to compute returns."
            )

        benchmark_dates = [b.date for b in benchmark_bars[1:]]
        benchmark_returns = ReturnSeriesService.simple_returns(
            [float(b.close) for b in benchmark_bars]
        )
        asset_dates = [b.date for b in asset_bars[1:]]
        strategy_returns = GenerateResearchAnalysisUseCase.derive_strategy_returns(
            result.backtest.equity_curve
        )

        aligned_strategy, aligned_benchmark = ReturnSeriesService.align(
            asset_dates, strategy_returns, benchmark_dates, benchmark_returns
        )
        if len(aligned_strategy) < _MIN_BENCHMARK_OBSERVATIONS:
            return result, (
                f"No overlapping trading dates between the strategy and benchmark "
                f"{benchmark_symbol} -- at least {_MIN_BENCHMARK_OBSERVATIONS} are required "
                "for benchmark CAPM."
            )

        capm_result = AnalyzeCapmUseCase().execute(
            AnalyzeCapmInput(
                asset_returns=aligned_strategy,
                market_returns=aligned_benchmark,
                risk_free_rate=risk_free_rate,
            )
        )
        return dataclasses.replace(result, benchmark=capm_result), None
