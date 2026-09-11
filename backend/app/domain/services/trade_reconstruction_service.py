"""
Domain Service: TradeReconstructionService

Merekonstruksi individual trades dari state INTERNAL yang sudah
dihitung BacktestingService.run() -- `executed_position` &
`strategy_returns_after_cost` -- BUKAN dari `equity_curve`+`prices`.
Rekonstruksi dari equity_curve+prices SENGAJA DIHINDARI: begitu
transaction_cost_pct/slippage_pct nonzero, posisi tidak bisa
diinvert balik secara andal dari equity_curve saja (dua hal yang
tidak diketahui -- apakah posisi berubah hari itu, dan berapa
daily_return hari itu -- collapse jadi satu angka yang teramati).
Lihat BacktestingService.run_with_internal_state, yang mengekspos
kedua deret ini TANPA mengubah rumus/kalkulasi apa pun yang sudah ada.

DEFINISI RETURN TRADE (kritikal, lihat juga modul BacktestingService):
Trade return = compounded strategy_returns_after_cost SELAMA rentang
index trade tsb -- SUDAH termasuk transaction_cost_pct & slippage_pct
(term yang sama persis dipakai equity_curve), BUKAN raw price return
atau gross return sebelum biaya. Ini memastikan hasil trade-level
rekonsiliasi dengan equity_curve/total_return yang sudah ada -- TIDAK
ADA rumus return baru.

BATAS TRADE: `executed_position` HANYA berisi 0 (flat) atau nonzero
(in-position) -- strategi yang ada saat ini (MovingAverageCrossover &
DynamicStrategy) HANYA menghasilkan sinyal 1/0, TIDAK PERNAH -1
(short). `direction` tetap field eksplisit di Trade (bukan
hard-coded di lapisan API) supaya strategi short di masa depan tidak
butuh migrasi skema -- TAPI short selling TIDAK diimplementasikan di
sini.

- Trade CLOSED: entry_index = hari posisi 0->nonzero. exit_index =
  hari posisi nonzero->0 (hari settle, cost exit dikenakan hari ini,
  return pasar hari ini 0 karena posisi sudah flat). Rentang return
  yang dipakai: [entry_index, exit_index] INKLUSIF (mencakup hari
  settle exit, supaya cost exit ikut terhitung di trade -- lihat
  BacktestingService: transaction_cost/slippage dikenakan di HARI
  position_changes != 0, termasuk hari exit). holding_periods =
  exit_index - entry_index (jumlah hari posisi BENAR-BENAR dipegang,
  yaitu entry_index..exit_index-1 -- hari settle bukan hari "holding").
- Trade OPEN-AT-END: posisi masih nonzero di baris terakhir data.
  exit_index = index baris terakhir (n-1) -- TIDAK ADA hari settle
  (data берhenti, bukan posisi ditutup). Rentang return: [entry_index,
  n) (seluruh sisa data, termasuk baris terakhir). holding_periods =
  exit_index - entry_index + 1 (seluruh hari entry_index..n-1 memang
  benar-benar dipegang, tidak ada hari settle terpisah).

Trade yang open-at-end TETAP masuk hasil `reconstruct()`, tapi
DIKECUALIKAN dari trade_win_rate/profit_factor/expectancy/dst di
`compute_stats()` -- belum direalisasi, bukan win atau loss.
"""

import pandas as pd

from app.domain.entities.trade import Trade
from app.domain.entities.trade_stats import TradeStats


class TradeReconstructionService:
    """Domain service pure untuk merekonstruksi trades dari state internal backtest."""

    @staticmethod
    def reconstruct(
        executed_position: pd.Series,
        strategy_returns_after_cost: pd.Series,
    ) -> list[Trade]:
        n = len(executed_position)
        trades: list[Trade] = []
        entry_index: int | None = None
        entry_direction: str | None = None
        previous_position = 0.0

        for i in range(n):
            position = executed_position.iloc[i]

            if previous_position == 0 and position != 0:
                entry_index = i
                entry_direction = "long" if position > 0 else "short"
            elif previous_position != 0 and position == 0 and entry_index is not None:
                trades.append(
                    TradeReconstructionService._closed_trade(
                        entry_index, i, entry_direction, strategy_returns_after_cost
                    )
                )
                entry_index = None
                entry_direction = None

            previous_position = position

        if entry_index is not None:
            trades.append(
                TradeReconstructionService._open_trade(
                    entry_index, n, entry_direction, strategy_returns_after_cost
                )
            )

        return trades

    @staticmethod
    def _closed_trade(
        entry_index: int,
        exit_index: int,
        direction: str,
        strategy_returns_after_cost: pd.Series,
    ) -> Trade:
        period_returns = strategy_returns_after_cost.iloc[entry_index : exit_index + 1]
        return_pct = float((1 + period_returns).prod() - 1)
        return Trade(
            entry_index=entry_index,
            exit_index=exit_index,
            direction=direction,
            return_pct=return_pct,
            holding_periods=exit_index - entry_index,
            is_open_at_end=False,
        )

    @staticmethod
    def _open_trade(
        entry_index: int,
        n: int,
        direction: str,
        strategy_returns_after_cost: pd.Series,
    ) -> Trade:
        last_index = n - 1
        period_returns = strategy_returns_after_cost.iloc[entry_index:n]
        return_pct = float((1 + period_returns).prod() - 1)
        return Trade(
            entry_index=entry_index,
            exit_index=last_index,
            direction=direction,
            return_pct=return_pct,
            holding_periods=last_index - entry_index + 1,
            is_open_at_end=True,
        )

    @staticmethod
    def compute_stats(trades: list[Trade]) -> TradeStats:
        closed = [t for t in trades if not t.is_open_at_end]
        winners = [t for t in closed if t.return_pct > 0]
        losers = [t for t in closed if t.return_pct < 0]
        closed_count = len(closed)

        trade_win_rate = float(len(winners) / closed_count) if closed_count > 0 else 0.0

        gross_profit = sum(t.return_pct for t in winners)
        gross_loss = sum(t.return_pct for t in losers)
        profit_factor = float(gross_profit / abs(gross_loss)) if losers else None

        expectancy = (
            float(sum(t.return_pct for t in closed) / closed_count) if closed_count > 0 else 0.0
        )

        average_win = float(gross_profit / len(winners)) if winners else None
        average_loss = float(gross_loss / len(losers)) if losers else None
        largest_win = float(max(t.return_pct for t in winners)) if winners else None
        largest_loss = float(min(t.return_pct for t in losers)) if losers else None

        winning_streak, losing_streak = TradeReconstructionService._longest_streaks(closed)

        return TradeStats(
            total_trades=len(trades),
            winning_trades=len(winners),
            losing_trades=len(losers),
            trade_win_rate=trade_win_rate,
            profit_factor=profit_factor,
            expectancy=expectancy,
            average_win=average_win,
            average_loss=average_loss,
            largest_win=largest_win,
            largest_loss=largest_loss,
            winning_streak=winning_streak,
            losing_streak=losing_streak,
        )

    @staticmethod
    def _longest_streaks(closed: list[Trade]) -> tuple[int, int]:
        """
        Menghitung streak win/loss TERPANJANG dalam urutan kronologis
        `closed` (SUDAH terurut secara alami -- `reconstruct()`
        mem-append trade sesuai urutan index harga, TIDAK di-sort
        ulang di sini). Trade `return_pct == 0` memutus KEDUA streak
        (bukan win, bukan loss -- lihat docstring TradeStats).
        """
        longest_winning = current_winning = 0
        longest_losing = current_losing = 0

        for trade in closed:
            if trade.return_pct > 0:
                current_winning += 1
                current_losing = 0
            elif trade.return_pct < 0:
                current_losing += 1
                current_winning = 0
            else:
                current_winning = 0
                current_losing = 0

            longest_winning = max(longest_winning, current_winning)
            longest_losing = max(longest_losing, current_losing)

        return longest_winning, longest_losing
