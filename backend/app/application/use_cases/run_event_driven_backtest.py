"""
Use Case: RunEventDrivenBacktestUseCase

Orchestrates the discrete, next-bar-open event-driven backtest engine:
resolve historical candles via the EXISTING GetHistoricalMarketDataUseCase
(same crypto-aware/equity-aware infra as every other historical-data
feature -- no new market-data provider), build the requested strategy,
run EventDrivenBacktestEngine, analyze with EventDrivenPerformanceAnalyzer,
and map to output DTOs.

Failure to resolve historical data (bad symbol, vendor error, too few
observations) is NOT an exception -- it is returned as
`status=UNAVAILABLE` + `reason`, matching the existing convention used
by CAPM/Fama-French/Research/ML/the older backtest historical use case.
"""

from decimal import Decimal

from app.application.dto.event_driven_backtest_dto import (
    TIMEFRAME_TO_INTERVAL,
    OrderOutput,
    RunEventDrivenBacktestInput,
    RunEventDrivenBacktestOutput,
    RunEventDrivenBacktestResult,
    SnapshotOutput,
    SummaryOutput,
    TradeOutput,
)
from app.application.dto.historical_market_data_dto import GetHistoricalPricesInput
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.domain.exceptions.domain_exceptions import DomainError
from app.domain.services.event_driven_backtesting.ema_crossover_strategy import EMACrossoverStrategy
from app.domain.services.event_driven_backtesting.engine import EngineConfig, EventDrivenBacktestEngine
from app.domain.services.event_driven_backtesting.performance_analyzer import (
    EventDrivenPerformanceAnalyzer,
)
from app.domain.services.event_driven_backtesting.position_sizing import PositionSizingMethod
from app.domain.services.event_driven_backtesting.rsi_mean_reversion_strategy import (
    RSIMeanReversionStrategy,
)
from app.domain.services.event_driven_backtesting.sma_crossover_strategy import SMACrossoverStrategy
from app.domain.services.event_driven_backtesting.strategy import EventDrivenStrategy
from app.domain.value_objects.analysis_availability import AnalysisAvailability

_MIN_OBSERVATIONS = 60

# Same crypto quote-currency suffixes ALREADY recognized elsewhere in
# this codebase as meaning "this is a Binance crypto pair" -- see
# `_BINANCE_CRYPTO_PATTERN` in massive_historical_market_data_provider.py
# (`^BINANCE:([A-Z0-9]+?)(USDT|USDC|BUSD|USD)$`). Reused here verbatim
# (not a new convention) to detect the M23-confirmed case: a bare
# "BTCUSDT" (missing the required "BINANCE:" exchange prefix) would
# otherwise fall through `classify_symbol()`'s prefix-based check to
# MarketSegment.US_EQUITY by default and get silently routed to the
# equities provider (Massive), which has no such ticker.
_BARE_CRYPTO_QUOTE_SUFFIXES = ("USDT", "USDC", "BUSD", "USD")


def _looks_like_unprefixed_crypto_pair(symbol: str) -> bool:
    """True for a symbol shaped like a Binance crypto pair (BASE+known quote
    currency) that is missing its required 'BINANCE:' exchange prefix --
    e.g. 'BTCUSDT'. Never true for an already-prefixed symbol (BINANCE:.../
    IDX:...), which are left to existing classify_symbol() routing."""
    upper = symbol.strip().upper()
    if upper.startswith("BINANCE:") or upper.startswith("IDX:"):
        return False
    return any(upper.endswith(suffix) and len(upper) > len(suffix) for suffix in _BARE_CRYPTO_QUOTE_SUFFIXES)

# Approximate bars/year per timeframe, assuming 24/7 continuous trading
# (correct for crypto; an over-estimate for equities, which only trade
# ~6.5h/weekday -- there is no market-calendar service yet, see the M21
# audit's "P: Market calendar/session/timezone handling" finding. This
# annualization is therefore a documented simplification, not a bug.)
_MINUTES_PER_BAR: dict[str, int] = {
    "1m": 1,
    "5m": 5,
    "15m": 15,
    "30m": 30,
    "1h": 60,
    "4h": 240,
    "1D": 1440,
}
_MINUTES_PER_YEAR = 365 * 24 * 60


class InvalidBacktestRequestError(DomainError):
    """Raised when the backtest request itself is structurally invalid."""


def _build_strategy(strategy_name: str, params: dict) -> EventDrivenStrategy:
    if strategy_name == "sma_crossover":
        return SMACrossoverStrategy(
            fast_period=int(params["fast_period"]), slow_period=int(params["slow_period"])
        )
    if strategy_name == "ema_crossover":
        return EMACrossoverStrategy(
            fast_period=int(params["fast_period"]), slow_period=int(params["slow_period"])
        )
    if strategy_name == "rsi_mean_reversion":
        return RSIMeanReversionStrategy(
            rsi_period=int(params["rsi_period"]),
            oversold=float(params["oversold"]),
            overbought=float(params["overbought"]),
        )
    raise InvalidBacktestRequestError(f"Unknown strategy: {strategy_name!r}")


def _to_historical_price_bar(symbol: str, bar, interval: PriceInterval) -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol=symbol,
        date=bar.date,
        interval=interval,
        open=Decimal(str(bar.open)),
        high=Decimal(str(bar.high)),
        low=Decimal(str(bar.low)),
        close=Decimal(str(bar.close)),
        adjusted_close=Decimal(str(bar.adjusted_close)) if bar.adjusted_close is not None else None,
        volume=bar.volume,
        timestamp=bar.timestamp,
    )


class RunEventDrivenBacktestUseCase:
    def __init__(self, get_historical_market_data_use_case: GetHistoricalMarketDataUseCase) -> None:
        self._get_historical_market_data_use_case = get_historical_market_data_use_case
        self._analyzer = EventDrivenPerformanceAnalyzer()

    async def execute(
        self, input_data: RunEventDrivenBacktestInput
    ) -> RunEventDrivenBacktestOutput:
        if _looks_like_unprefixed_crypto_pair(input_data.symbol):
            suggested = f"BINANCE:{input_data.symbol.strip().upper()}"
            raise InvalidBacktestRequestError(
                f"{input_data.symbol!r} looks like a crypto trading pair missing its "
                f"exchange prefix. The event-driven backtest requires the canonical "
                f"symbol format, e.g. {suggested!r} -- a bare quote-currency suffix "
                f"(USDT/USDC/BUSD/USD) with no exchange prefix would otherwise be "
                f"misrouted to the equities data provider."
            )
        if input_data.start_date >= input_data.end_date:
            raise InvalidBacktestRequestError("start_date must be before end_date")
        if input_data.initial_capital <= 0:
            raise InvalidBacktestRequestError("initial_capital must be positive")
        if input_data.commission < 0 or input_data.slippage < 0:
            raise InvalidBacktestRequestError("commission and slippage must be >= 0")
        if input_data.timeframe not in TIMEFRAME_TO_INTERVAL:
            raise InvalidBacktestRequestError(f"Unsupported timeframe: {input_data.timeframe!r}")
        try:
            sizing_method = PositionSizingMethod(input_data.position_sizing_method)
        except ValueError as exc:
            raise InvalidBacktestRequestError(
                f"Unsupported position_sizing_method: {input_data.position_sizing_method!r}"
            ) from exc
        if input_data.position_size <= 0:
            raise InvalidBacktestRequestError("position_size must be positive")

        strategy = _build_strategy(input_data.strategy, input_data.strategy_parameters)

        try:
            historical_result = await self._get_historical_market_data_use_case.execute(
                GetHistoricalPricesInput(
                    symbol=input_data.symbol,
                    start_date=input_data.start_date,
                    end_date=input_data.end_date,
                    interval=TIMEFRAME_TO_INTERVAL[input_data.timeframe],
                )
            )
        except DomainError as exc:
            return RunEventDrivenBacktestOutput(
                status=AnalysisAvailability.UNAVAILABLE, result=None, reason=str(exc), observations_used=0
            )

        bars = historical_result.bars
        min_required = max(_MIN_OBSERVATIONS, strategy.min_candles_required() + 1)
        if len(bars) < min_required:
            return RunEventDrivenBacktestOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"Only {len(bars)} historical observation(s) available for "
                    f"{input_data.symbol} at {input_data.timeframe}; need at least {min_required}."
                ),
                observations_used=len(bars),
            )

        # Authoritative timeframe -> PriceInterval mapping is TIMEFRAME_TO_INTERVAL,
        # the SAME lookup already used above to request these bars from
        # GetHistoricalMarketDataUseCase -- reusing it here (rather than
        # hardcoding PriceInterval.DAILY, the M23-confirmed bug) means
        # there is exactly one source of truth for "which interval was
        # actually requested", not two.
        requested_interval = PriceInterval(TIMEFRAME_TO_INTERVAL[input_data.timeframe])
        candles = [_to_historical_price_bar(input_data.symbol, b, requested_interval) for b in bars]

        engine = EventDrivenBacktestEngine(
            strategy,
            EngineConfig(
                initial_capital=input_data.initial_capital,
                commission_rate=input_data.commission,
                slippage_rate=input_data.slippage,
                position_sizing_method=sizing_method,
                position_size=input_data.position_size,
            ),
        )
        run = engine.run(candles)

        benchmark_return = await self._resolve_benchmark_return(input_data)
        periods_per_year = _MINUTES_PER_YEAR / _MINUTES_PER_BAR[input_data.timeframe]
        metrics = self._analyzer.analyze(
            run, periods_per_year=periods_per_year, benchmark_return=benchmark_return
        )

        result = RunEventDrivenBacktestResult(
            summary=SummaryOutput(
                initial_capital=metrics.initial_capital,
                final_equity=metrics.final_equity,
                total_return=metrics.total_return,
                cagr=metrics.cagr,
                annualized_return=metrics.annualized_return,
                annualized_volatility=metrics.annualized_volatility,
                sharpe_ratio=metrics.sharpe_ratio,
                sortino_ratio=metrics.sortino_ratio,
                calmar_ratio=metrics.calmar_ratio,
                max_drawdown=metrics.max_drawdown,
                max_drawdown_duration_bars=metrics.max_drawdown_duration_bars,
                total_trades=metrics.total_trades,
                winning_trades=metrics.winning_trades,
                losing_trades=metrics.losing_trades,
                win_rate=metrics.win_rate,
                average_win=metrics.average_win,
                average_loss=metrics.average_loss,
                profit_factor=metrics.profit_factor,
                expectancy=metrics.expectancy,
                average_holding_period_bars=metrics.average_holding_period_bars,
                benchmark_return=metrics.benchmark_return,
                excess_return=metrics.excess_return,
            ),
            equity_curve=[
                SnapshotOutput(
                    timestamp=s.timestamp.isoformat(),
                    cash=float(s.cash),
                    position_value=float(s.position_value),
                    total_equity=float(s.total_equity),
                    period_return=s.period_return,
                    cumulative_return=s.cumulative_return,
                    drawdown=s.drawdown,
                )
                for s in run.snapshots
            ],
            drawdown_curve=[s.drawdown for s in run.snapshots],
            trades=[
                TradeOutput(
                    entry_timestamp=t.entry_timestamp.isoformat(),
                    entry_price=float(t.entry_price),
                    exit_timestamp=t.exit_timestamp.isoformat(),
                    exit_price=float(t.exit_price),
                    quantity=float(t.quantity),
                    gross_pnl=float(t.gross_pnl),
                    commission=float(t.commission),
                    slippage=float(t.slippage),
                    net_pnl=float(t.net_pnl),
                    return_pct=t.return_pct,
                    holding_period_bars=t.holding_period_bars,
                )
                for t in run.trades
            ],
            orders=[
                OrderOutput(
                    order_id=o.order_id,
                    timestamp=o.created_at.isoformat(),
                    symbol=o.symbol,
                    side=o.side.value,
                    quantity=float(o.quantity),
                    requested_price=float(o.requested_price),
                    execution_price=float(o.execution_price) if o.execution_price is not None else None,
                    commission=float(o.commission),
                    slippage=float(o.slippage_cost),
                    status=o.status.value,
                    rejection_reason=o.rejection_reason,
                )
                for o in run.orders
            ],
        )

        return RunEventDrivenBacktestOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=result,
            reason=None,
            observations_used=len(bars),
        )

    async def _resolve_benchmark_return(
        self, input_data: RunEventDrivenBacktestInput
    ) -> float | None:
        if not input_data.benchmark:
            return None
        try:
            benchmark_result = await self._get_historical_market_data_use_case.execute(
                GetHistoricalPricesInput(
                    symbol=input_data.benchmark,
                    start_date=input_data.start_date,
                    end_date=input_data.end_date,
                    interval=TIMEFRAME_TO_INTERVAL[input_data.timeframe],
                )
            )
        except DomainError:
            return None
        bars = benchmark_result.bars
        if len(bars) < 2 or bars[0].close == 0:
            return None
        return float(bars[-1].close / bars[0].close - 1)
