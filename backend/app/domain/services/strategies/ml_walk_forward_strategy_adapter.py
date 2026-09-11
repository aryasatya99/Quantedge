"""
Domain Service: MLWalkForwardStrategyAdapter (Strategy Adapter)

Adapter: MLWalkForwardResult.position_series (deret posisi PER-BAR
hasil walk-forward, lihat MLWalkForwardService) -> Strategy (kontrak
abstrak yang sudah ada) -- pola yang SAMA dengan DynamicStrategy dan
MLSignalStrategyAdapter. TIDAK ADA engine backtesting baru di sini --
`generate_signals()` hanya meneruskan position_series yang SUDAH
dihitung MLWalkForwardService (yang sudah menjamin tidak ada
look-ahead bias) ke BacktestingService.run() yang sudah ada, TANPA
PERUBAHAN APA PUN pada engine itu. BacktestingService sendiri yang
menerapkan shift(1) eksekusi standarnya di atas posisi ini, PERSIS
sama seperti untuk strategi lain.
"""

import pandas as pd

from app.domain.services.strategies.base_strategy import Strategy


class MLWalkForwardStrategyAdapter(Strategy):
    """Strategy yang meneruskan position_series hasil walk-forward backtesting apa adanya."""

    def __init__(self, position_series: pd.Series) -> None:
        self._position_series = position_series

    def generate_signals(self, prices: pd.Series) -> pd.Series:
        if len(self._position_series) != len(prices):
            raise ValueError(
                f"position_series ({len(self._position_series)} baris) harus punya panjang "
                f"yang sama dengan prices ({len(prices)} baris)."
            )
        return pd.Series(
            self._position_series.to_numpy(), index=prices.index, dtype=int
        )
