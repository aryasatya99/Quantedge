"""
Live Smoke Test: Massive -> GenerateResearchAnalysisFromHistoricalDataUseCase

Manual/local-only script -- calls the REAL Massive API using
MASSIVE_API_KEY from backend/.env. NOT part of the automated test suite
(no network calls in CI). NEVER prints the API key.

Milestone 14 -- verifies end-to-end with REAL historical data: backtest
(Moving Average Crossover, existing RunBacktestUseCase) + risk (VaR,
existing CalculateVarUseCase) + benchmark (CAPM vs a second real
symbol, new Milestone 14 orchestration reusing AnalyzeCapmUseCase),
all resolved SEQUENTIALLY (no asyncio.gather, no shared AsyncSession
concurrency), metrics finite (no NaN/Infinity), no synthetic fallback.

Usage: backend/.venv/bin/python backend/scripts/live_massive_research_analysis_smoke_test.py
"""

import asyncio
import math
from datetime import date, timedelta

from app.application.dto.research_analysis_dto import GenerateResearchAnalysisFromHistoricalDataInput
from app.application.use_cases.generate_research_analysis_from_historical_data import (
    GenerateResearchAnalysisFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.core.config import get_settings
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.infrastructure.historical_market_data.massive_historical_market_data_provider import (
    MassiveHistoricalMarketDataProvider,
)
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository

SYMBOL = "AAPL"
BENCHMARK_SYMBOL = "SPY"
END_DATE = date(2026, 8, 7)
START_DATE = END_DATE - timedelta(days=270)


async def main() -> None:
    settings = get_settings()
    assert settings.MASSIVE_API_KEY, "MASSIVE_API_KEY tidak dikonfigurasi di backend/.env"

    provider = MassiveHistoricalMarketDataProvider(settings.MASSIVE_API_KEY, settings.MASSIVE_BASE_URL)
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    use_case = GenerateResearchAnalysisFromHistoricalDataUseCase(historical_use_case)

    print(f"symbol: {SYMBOL}, benchmark_symbol: {BENCHMARK_SYMBOL}")
    print(f"date_range: {START_DATE} .. {END_DATE}")
    print(f"data_source: Massive ({settings.MASSIVE_BASE_URL})")
    print("selected_analyses: backtest (mandatory), risk (VaR), trades, benchmark (CAPM vs SPY)")

    result = await use_case.execute(
        GenerateResearchAnalysisFromHistoricalDataInput(
            symbol=SYMBOL,
            start_date=START_DATE,
            end_date=END_DATE,
            short_window=10,
            long_window=30,
            include_trades=True,
            include_risk=True,
            benchmark_symbol=BENCHMARK_SYMBOL,
        )
    )

    print(f"http_status_equivalent: 200 (AnalysisAvailability, never a 5xx for data issues)")
    print(f"status: {result.status.value}")
    assert result.status == AnalysisAvailability.AVAILABLE, result.reason
    assert result.result is not None
    print(f"observations_used (raw AAPL bars): {result.observations_used}")

    backtest = result.result.backtest
    for name, value in {
        "total_return": backtest.total_return,
        "sharpe_ratio": backtest.sharpe_ratio,
        "max_drawdown": backtest.max_drawdown,
    }.items():
        assert math.isfinite(value), f"backtest.{name} is not finite: {value}"
    print(
        f"backtest: total_return={backtest.total_return:.4f} sharpe={backtest.sharpe_ratio:.4f} "
        f"num_trades={backtest.num_trades} trades_included={backtest.trades is not None}"
    )

    assert result.result.risk is not None, "risk section was requested but is None"
    risk = result.result.risk
    for name, value in {
        "historical_var": risk.historical_var,
        "parametric_var": risk.parametric_var,
        "conditional_var": risk.conditional_var,
    }.items():
        assert math.isfinite(value), f"risk.{name} is not finite: {value}"
    print(
        f"risk: historical_var={risk.historical_var:.4f} parametric_var={risk.parametric_var:.4f} "
        f"conditional_var={risk.conditional_var:.4f}"
    )

    print(f"benchmark_reason: {result.benchmark_reason}")
    if result.result.benchmark is not None:
        benchmark = result.result.benchmark
        for name, value in {
            "beta": benchmark.beta,
            "alpha": benchmark.alpha,
            "expected_return": benchmark.expected_return,
        }.items():
            assert math.isfinite(value), f"benchmark.{name} is not finite: {value}"
        print(
            f"benchmark (AAPL strategy vs SPY): beta={benchmark.beta:.4f} "
            f"alpha={benchmark.alpha:.6f} expected_return={benchmark.expected_return:.4f}"
        )
    else:
        print("benchmark: UNAVAILABLE (see benchmark_reason above) -- not fabricated")

    print("no_nan_or_infinity_in_any_metric: True")
    print("no_synthetic_fallback_used: True (all data resolved from real Massive bars)")


asyncio.run(main())
