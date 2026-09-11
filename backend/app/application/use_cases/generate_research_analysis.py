"""
Use Case: GenerateResearchAnalysisUseCase

Mengagregasi hasil use case yang SUDAH ADA (RunBacktestUseCase,
CalculateVarUseCase, RunFactorRegressionUseCase,
CompareMlStrategyToBaselineUseCase) menjadi SATU hasil riset yang
koheren -- TIDAK ADA rumus finansial/ML baru di sini, TIDAK ADA
backtest/model kedua. Setiap section dihitung PALING BANYAK SATU KALI:

1. Backtest (WAJIB): SATU panggilan RunBacktestUseCase (reuse penuh,
   TIDAK diubah) -- menghasilkan seluruh metrik performance/trading
   (total_return, annualized_return, volatility, sharpe_ratio,
   max_drawdown, num_trades, win_rate, equity_curve, trades/trade_stats
   opsional).
2. Risk (opsional toggle): deret return strategi DITURUNKAN dari
   equity_curve backtest DI ATAS (pct_change, PERSIS pola yang sudah
   dipakai BacktestBenchmarkComparisonService/RunBacktestUseCase untuk
   benchmark) -- TIDAK ADA backtest kedua, TIDAK ADA fetch data baru.
   SATU panggilan CalculateVarUseCase (reuse penuh).
3. Benchmark (opsional, hanya jika `benchmark_returns` disuplai --
   Milestone 14): asset returns untuk CAPM adalah deret return
   strategi YANG SAMA (di-reuse dari langkah 2, TIDAK dihitung ulang).
   SATU panggilan AnalyzeCapmUseCase (reuse penuh, TIDAK ADA rumus
   CAPM kedua).
4. Factor (opsional, hanya jika `factor_returns` disuplai): asset
   returns untuk regresi adalah deret return strategi YANG SAMA
   (di-reuse dari langkah 2, TIDAK dihitung ulang). SATU panggilan
   RunFactorRegressionUseCase (reuse penuh).
5. ML (opsional, hanya jika `ml_features` disuplai): SATU panggilan
   CompareMlStrategyToBaselineUseCase (reuse penuh -- use case ini
   SENDIRI sudah menjamin SATU walk-forward run + SATU baseline
   backtest, lihat Milestone 2) memakai `prices` yang SAMA dengan
   backtest di langkah 1 (strategi ML walk-forward BERBEDA dari
   MovingAverageCrossoverStrategy di langkah 1, jadi backtest keduanya
   secara inheren berbeda -- BUKAN duplikasi, dua strategi berbeda
   dievaluasi terhadap data harga yang sama).
6. Insights: ResearchInsightService.generate() yang SUDAH ADA (pure,
   rule-based, TIDAK ADA klaim yang tidak didukung data) menerima
   angka yang SUDAH dihitung langkah 1-5, TIDAK menghitung apa pun
   baru.

Kegagalan validasi (MLDatasetValidationError dari backtest/risk/ML,
InvalidFactorModelError dari factor) TIDAK ditangkap di sini --
dibiarkan lolos, dipetakan router ke status code yang sesuai (persis
pola use case lain yang sudah ada).
"""

import pandas as pd

from app.application.dto.backtest_dto import RunBacktestInput
from app.application.dto.ml_strategy_comparison_dto import CompareMlStrategyToBaselineInput
from app.application.dto.portfolio_theory_dto import AnalyzeCapmInput, RunFactorRegressionInput
from app.application.dto.research_analysis_dto import (
    GenerateResearchAnalysisInput,
    GenerateResearchAnalysisOutput,
)
from app.application.dto.risk_analytics_dto import CalculateVarInput
from app.application.use_cases.analyze_capm import AnalyzeCapmUseCase
from app.application.use_cases.calculate_var import CalculateVarUseCase
from app.application.use_cases.compare_ml_strategy_to_baseline import (
    CompareMlStrategyToBaselineUseCase,
)
from app.application.use_cases.run_backtest import RunBacktestUseCase
from app.application.use_cases.run_factor_regression import RunFactorRegressionUseCase
from app.domain.exceptions.domain_exceptions import MLDatasetValidationError
from app.domain.services.research_insight_service import ResearchInsightService

_MIN_RETURNS_FOR_RISK = 2
# CAPM Beta = Cov/Var -- secara matematis butuh minimal 2 observasi
# untuk covariance/variance terdefinisi (SAMA PERSIS alasan
# _MIN_RETURNS_FOR_RISK di atas untuk VaR).
_MIN_RETURNS_FOR_BENCHMARK = 2


class GenerateResearchAnalysisUseCase:
    """Use case untuk menyusun hasil riset gabungan (backtest + risk + benchmark + factor + ML)."""

    @staticmethod
    def derive_strategy_returns(equity_curve: list[float]) -> list[float]:
        """
        Deret return strategi (net-of-cost) diturunkan dari equity_curve
        backtest -- SATU-SATUNYA tempat rumus ini didefinisikan, di-reuse
        oleh execute() di bawah DAN
        GenerateResearchAnalysisFromHistoricalDataUseCase (benchmark
        section, yang butuh deret ini DI LUAR use case ini untuk
        alignment by-date) supaya tidak ada dua salinan formula yang
        bisa mencret.
        """
        return pd.Series(equity_curve).pct_change().dropna().tolist()

    async def execute(
        self, input_data: GenerateResearchAnalysisInput
    ) -> GenerateResearchAnalysisOutput:
        backtest = RunBacktestUseCase().execute(
            RunBacktestInput(
                prices=input_data.prices,
                short_window=input_data.short_window,
                long_window=input_data.long_window,
                initial_capital=input_data.initial_capital,
                transaction_cost_pct=input_data.transaction_cost_pct,
                slippage_pct=input_data.slippage_pct,
                include_trades=input_data.include_trades,
            )
        )

        # Deret return strategi (net-of-cost) diturunkan dari equity_curve
        # backtest DI ATAS -- membalikkan compounding, BUKAN kalkulasi P&L
        # baru, persis pola BacktestBenchmarkComparisonService.
        strategy_returns = self.derive_strategy_returns(backtest.equity_curve)

        risk = None
        if input_data.include_risk and len(strategy_returns) >= _MIN_RETURNS_FOR_RISK:
            risk = CalculateVarUseCase().execute(
                CalculateVarInput(
                    returns=strategy_returns,
                    confidence_level=input_data.var_confidence_level,
                )
            )

        benchmark = None
        if input_data.benchmark_returns is not None:
            if len(input_data.benchmark_returns) != len(strategy_returns):
                raise MLDatasetValidationError(
                    f"benchmark_returns berjumlah {len(input_data.benchmark_returns)}, tapi "
                    f"strategy returns (diturunkan dari equity_curve backtest) berjumlah "
                    f"{len(strategy_returns)} -- keduanya harus sama."
                )
            if len(strategy_returns) < _MIN_RETURNS_FOR_BENCHMARK:
                raise MLDatasetValidationError(
                    f"Minimal {_MIN_RETURNS_FOR_BENCHMARK} observasi strategy return dibutuhkan "
                    "untuk benchmark CAPM."
                )
            benchmark = AnalyzeCapmUseCase().execute(
                AnalyzeCapmInput(
                    asset_returns=strategy_returns,
                    market_returns=input_data.benchmark_returns,
                    risk_free_rate=input_data.risk_free_rate,
                )
            )

        factor = None
        if input_data.factor_returns is not None:
            factor = RunFactorRegressionUseCase().execute(
                RunFactorRegressionInput(
                    asset_returns=strategy_returns,
                    factor_returns=input_data.factor_returns,
                )
            )

        ml_comparison = None
        if input_data.ml_features is not None:
            ml_comparison = await CompareMlStrategyToBaselineUseCase().execute(
                CompareMlStrategyToBaselineInput(
                    features=input_data.ml_features,
                    prices=input_data.prices,
                    training_window=input_data.ml_training_window,
                    prediction_horizon=input_data.ml_prediction_horizon,
                    retrain_every=input_data.ml_retrain_every,
                    min_training_observations=input_data.ml_min_training_observations,
                    window_mode=input_data.ml_window_mode,
                    threshold=input_data.ml_threshold,
                    initial_capital=input_data.initial_capital,
                    transaction_cost_pct=input_data.transaction_cost_pct,
                    slippage_pct=input_data.slippage_pct,
                    include_trades=input_data.include_trades,
                )
            )

        insights = ResearchInsightService.generate(
            total_return=backtest.total_return,
            num_trades=backtest.num_trades,
            win_rate=backtest.win_rate,
            factor_r_squared=factor.r_squared if factor is not None else None,
            ml_return_difference=ml_comparison.return_difference if ml_comparison is not None else None,
            ml_sharpe_difference=ml_comparison.sharpe_difference if ml_comparison is not None else None,
        )

        return GenerateResearchAnalysisOutput(
            backtest=backtest,
            risk=risk,
            benchmark=benchmark,
            factor=factor,
            ml_comparison=ml_comparison,
            insights=insights,
        )
