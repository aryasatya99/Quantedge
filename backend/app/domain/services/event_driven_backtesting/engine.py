"""
EventDrivenBacktestEngine: deterministic, discrete, next-bar-open
execution simulator.

EXECUTION MODEL (look-ahead bias prevention)
---------------------------------------------
For each candle N, in this exact order:

  1. Fill any order that was CREATED while evaluating candle N-1, using
     candle N's OPEN price (+ slippage/commission). This is the only
     place a pending order is ever filled.
  2. Mark the position to market using candle N's CLOSE, compute
     equity, and record a PortfolioSnapshot for candle N.
  3. Hand the strategy a context containing candles[0..N] (inclusive)
     -- i.e. everything up to and including candle N's CLOSE, which is
     now fully known -- and get back a Signal.
  4. If the signal is actionable (BUY while FLAT, or SELL while LONG),
     create a new pending Order sized off candle N's close/equity. This
     order is deliberately NOT filled this iteration -- it is filled on
     the NEXT iteration, at candle N+1's open (step 1 above).

Because step 3 only ever sees `candles[0..N]` and step 4's order is
filled strictly on iteration N+1, a signal computed from candle N's
close can never execute at a price attainable only with knowledge of
candle N's close, let alone any candle beyond N. The last candle in
the series can generate a signal but that signal is never filled
(there is no candle N+1 to fill it on) -- this is intentional and
documented, not a bug: it is the price of guaranteeing no look-ahead.

Performance: this is a single O(N) pass. Strategies are required to
maintain their own O(1)-per-candle incremental state (see
SMACrossoverStrategy/EMACrossoverStrategy/RSIMeanReversionStrategy) so
the whole engine stays O(N) even for 100k+ candles.
"""

from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal

from app.domain.entities.event_driven_backtest_run import EventDrivenBacktestRun
from app.domain.entities.event_driven_order import Order, OrderSide, OrderStatus
from app.domain.entities.event_driven_portfolio_snapshot import PortfolioSnapshot
from app.domain.entities.event_driven_position import Position, PositionState
from app.domain.entities.event_driven_trade import CompletedTrade
from app.domain.entities.historical_price_bar import HistoricalPriceBar
from app.domain.services.event_driven_backtesting.execution_simulator import (
    apply_slippage,
    calculate_commission,
)
from app.domain.services.event_driven_backtesting.position_sizing import (
    PositionSizingMethod,
    calculate_target_quantity,
)
from app.domain.services.event_driven_backtesting.strategy import (
    CandleWindow,
    EventDrivenStrategy,
    SignalAction,
    StrategyContext,
)


@dataclass(frozen=True)
class EngineConfig:
    initial_capital: Decimal
    commission_rate: Decimal
    slippage_rate: Decimal
    position_sizing_method: PositionSizingMethod
    position_size: Decimal


class EventDrivenBacktestEngine:
    def __init__(self, strategy: EventDrivenStrategy, config: EngineConfig) -> None:
        self._strategy = strategy
        self._config = config

    def run(self, candles: list[HistoricalPriceBar]) -> EventDrivenBacktestRun:
        cash = self._config.initial_capital
        symbol = candles[0].symbol if candles else ""
        position = Position(symbol=symbol)
        orders: list[Order] = []
        trades: list[CompletedTrade] = []
        snapshots: list[PortfolioSnapshot] = []
        pending_order: Order | None = None
        next_order_id = 1
        running_max_equity = self._config.initial_capital
        prev_equity = self._config.initial_capital

        for i, candle in enumerate(candles):
            if pending_order is not None:
                cash, position = self._fill_order(
                    pending_order, candle, cash, position, bar_index=i, trades=trades
                )
                pending_order = None

            position.mark_to_market(candle.close)
            equity = cash + position.market_value
            period_return = float(equity / prev_equity - 1) if prev_equity > 0 else 0.0
            running_max_equity = max(running_max_equity, equity)
            drawdown = float(equity / running_max_equity - 1) if running_max_equity > 0 else 0.0
            cumulative_return = (
                float(equity / self._config.initial_capital - 1)
                if self._config.initial_capital > 0
                else 0.0
            )
            snapshots.append(
                PortfolioSnapshot(
                    timestamp=candle.timestamp or candle.date,  # type: ignore[arg-type]
                    cash=cash,
                    position_value=position.market_value,
                    total_equity=equity,
                    period_return=period_return,
                    cumulative_return=cumulative_return,
                    drawdown=drawdown,
                )
            )
            prev_equity = equity

            context = StrategyContext(candles=CandleWindow(candles, i + 1), position=position)
            signal = self._strategy.on_candle(context)

            has_next_candle = i + 1 < len(candles)
            if has_next_candle:
                if signal.action is SignalAction.BUY and position.state is PositionState.FLAT:
                    quantity = calculate_target_quantity(
                        method=self._config.position_sizing_method,
                        position_size=self._config.position_size,
                        equity=equity,
                        reference_price=candle.close,
                    )
                    if quantity > 0:
                        pending_order = Order(
                            order_id=next_order_id,
                            created_at=candle.timestamp or candle.date,  # type: ignore[arg-type]
                            symbol=symbol,
                            side=OrderSide.BUY,
                            quantity=quantity,
                            requested_price=candle.close,
                        )
                        orders.append(pending_order)
                        next_order_id += 1
                elif signal.action is SignalAction.SELL and position.state is PositionState.LONG:
                    pending_order = Order(
                        order_id=next_order_id,
                        created_at=candle.timestamp or candle.date,  # type: ignore[arg-type]
                        symbol=symbol,
                        side=OrderSide.SELL,
                        quantity=position.quantity,
                        requested_price=candle.close,
                    )
                    orders.append(pending_order)
                    next_order_id += 1

        return EventDrivenBacktestRun(
            initial_capital=self._config.initial_capital,
            final_cash=cash,
            final_position=position,
            orders=orders,
            trades=trades,
            snapshots=snapshots,
        )

    def _fill_order(
        self,
        order: Order,
        candle: HistoricalPriceBar,
        cash: Decimal,
        position: Position,
        bar_index: int,
        trades: list[CompletedTrade],
    ) -> tuple[Decimal, Position]:
        fill_timestamp = candle.timestamp or candle.date  # type: ignore[assignment]
        execution_price = apply_slippage(candle.open, self._config.slippage_rate, order.side)

        if order.side is OrderSide.BUY:
            quantity = order.quantity
            commission = calculate_commission(execution_price, quantity, self._config.commission_rate)
            total_cost = execution_price * quantity + commission

            if total_cost > cash:
                unit_cost = execution_price * (Decimal(1) + self._config.commission_rate)
                quantity = (cash / unit_cost) if unit_cost > 0 else Decimal(0)
                quantity = quantity.quantize(Decimal("0.00000001"), rounding=ROUND_DOWN)
                commission = calculate_commission(execution_price, quantity, self._config.commission_rate)
                total_cost = execution_price * quantity + commission

            if quantity <= 0:
                order.status = OrderStatus.REJECTED
                order.rejection_reason = "Insufficient cash to fill any quantity"
                return cash, position

            slippage_cost = abs(execution_price - candle.open) * quantity
            order.quantity = quantity
            order.execution_price = execution_price
            order.execution_timestamp = fill_timestamp
            order.commission = commission
            order.slippage_cost = slippage_cost
            order.status = OrderStatus.FILLED

            cash -= total_cost
            position.open_long(
                timestamp=fill_timestamp,
                quantity=quantity,
                entry_price=execution_price,
                commission=commission,
                slippage_cost=slippage_cost,
                order_id=order.order_id,
                bar_index=bar_index,
            )
            return cash, position

        # SELL — always closes the full open position (LONG/FLAT only in V1)
        quantity = order.quantity
        commission = calculate_commission(execution_price, quantity, self._config.commission_rate)
        proceeds = execution_price * quantity - commission
        slippage_cost = abs(candle.open - execution_price) * quantity

        order.execution_price = execution_price
        order.execution_timestamp = fill_timestamp
        order.commission = commission
        order.slippage_cost = slippage_cost
        order.status = OrderStatus.FILLED

        cash += proceeds

        gross_pnl = (execution_price - position.average_entry_price) * quantity
        total_commission = position.entry_commission + commission
        total_slippage = position.entry_slippage_cost + slippage_cost
        net_pnl = gross_pnl - total_commission - total_slippage
        entry_notional = position.average_entry_price * quantity
        return_pct = float(net_pnl / entry_notional) if entry_notional != 0 else 0.0
        holding_period_bars = (
            bar_index - position.entry_bar_index if position.entry_bar_index is not None else 0
        )

        trades.append(
            CompletedTrade(
                entry_timestamp=position.entry_timestamp,  # type: ignore[arg-type]
                entry_price=position.average_entry_price,
                exit_timestamp=fill_timestamp,
                exit_price=execution_price,
                quantity=quantity,
                gross_pnl=gross_pnl,
                commission=total_commission,
                slippage=total_slippage,
                net_pnl=net_pnl,
                return_pct=return_pct,
                holding_period_bars=holding_period_bars,
            )
        )
        position.realized_pnl += net_pnl
        position.close()
        return cash, position
