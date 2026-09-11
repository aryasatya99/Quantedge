"""
Domain Service: DynamicStrategy (Strategy Adapter)

Adapter: StrategyDefinition (buatan user lewat Visual Strategy Builder)
-> Strategy (kontrak abstrak yang sudah ada, lihat base_strategy.py).

Ini SATU-SATUNYA jembatan antara Strategy Builder dan
BacktestingService yang sudah ada -- TIDAK ada engine simulasi baru di
sini, hanya `generate_signals()` yang dipanggil persis sama seperti
MovingAverageCrossoverStrategy, lalu diserahkan ke
BacktestingService.run() yang sudah ada tanpa perubahan apa pun.

Alur sinyal:
1. entry_signal[t]  = True jika entry_rule terpenuhi di titik t
2. exit_signal[t]   = True jika exit_rule terpenuhi di titik t
3. Posisi berjalan sekuensial: mulai flat (0), masuk (1) saat
   entry_signal True DAN sedang flat, keluar (0) saat exit_signal True
   DAN sedang posisi. Ini state machine sederhana yang path-dependent
   -- tidak bisa murni vectorized element-wise, karena itu memakai loop
   eksplisit di atas Series boolean yang SUDAH dihitung vectorized.
4. HANYA long (exposure_fraction)/flat (0) -- tidak ada short (-1),
   konsisten dengan MovingAverageCrossoverStrategy yang sudah ada.

POSITION SIZING (PERCENT_OF_CAPITAL): `BacktestingService.run()` sudah
memperlakukan `signals`/`executed_position` sebagai pengali generik
terhadap daily_returns (BUKAN flag biner 0/1 hardcoded -- lihat
`strategy_returns = executed_position * daily_returns` &
`position_changes.abs() * transaction_cost_pct`/`slippage_pct`), jadi
posisi "masuk" TIDAK selalu berarti `1` -- dipetakan ke
`position_sizing.value / 100` (fraction 0 < f <= 1, sudah divalidasi
StrategyValidationService: MAX_PERCENT_OF_CAPITAL=100, value>0). TIDAK
ADA perubahan apa pun di BacktestingService -- exposure fraction murni
ditentukan di sini, satu-satunya jembatan StrategyDefinition ->
Strategy. `value=100` (all-in) mereproduksi perilaku existing SEBELUM
position sizing diaktifkan secara byte-identical.

POSITION SIZING (FIXED_QUANTITY): TIDAK didukung oleh engine yang
berbasis return (fraction-of-capital), bukan share/harga -- exposure
fraction dari fixed share quantity akan drift setiap periode seiring
equity ber-compound (`fraction(t) = quantity * price(t) / equity(t)`),
butuh engine fill-price/share-level yang SENGAJA di luar scope (lihat
audit position sizing). Strategy dengan FIXED_QUANTITY TETAP backtest
di exposure penuh (1.0) -- SAMA PERSIS dengan perilaku SEBELUM position
sizing diaktifkan -- ini keterbatasan yang didokumentasikan secara
eksplisit, BUKAN bug atau silent fabrication.

Sinyal ini nantinya di-shift(1) oleh BacktestingService untuk mencegah
look-ahead bias -- perilaku itu TIDAK diduplikasi di sini.

`ml_context` (opsional, default None -- PENUH backward compatible)
diteruskan APA ADANYA ke StrategyConditionEvaluatorService supaya
operand ML_SIGNAL/ML_PROBABILITY bisa di-resolve, lihat
MLStrategyContext & BacktestStrategyFromHistoricalDataUseCase untuk
titik integrasi lengkapnya. TIDAK ADA logic ML apa pun di sini --
DynamicStrategy tetap murni adapter StrategyDefinition -> Strategy.
"""

import pandas as pd

from app.domain.entities.ml_strategy_context import MLStrategyContext
from app.domain.entities.strategy_definition import PositionSizingType, StrategyDefinition
from app.domain.services.strategies.base_strategy import Strategy
from app.domain.services.strategy_condition_evaluator_service import (
    StrategyConditionEvaluatorService,
)

_PERCENT_OF_CAPITAL_DIVISOR = 100.0


class DynamicStrategy(Strategy):
    """Strategy yang dibangun secara dinamis dari StrategyDefinition user."""

    def __init__(
        self, definition: StrategyDefinition, ml_context: MLStrategyContext | None = None
    ) -> None:
        self._definition = definition
        self._ml_context = ml_context

    def generate_signals(self, prices: pd.Series) -> pd.Series:
        entry_signal = StrategyConditionEvaluatorService.evaluate_group(
            self._definition.entry_rule, prices, self._ml_context
        ).fillna(False)
        exit_signal = StrategyConditionEvaluatorService.evaluate_group(
            self._definition.exit_rule, prices, self._ml_context
        ).fillna(False)

        exposure = self._exposure_fraction()

        positions = []
        in_position = False
        for should_enter, should_exit in zip(entry_signal, exit_signal):
            if not in_position and should_enter:
                in_position = True
            elif in_position and should_exit:
                in_position = False
            positions.append(exposure if in_position else 0.0)

        return pd.Series(positions, index=prices.index, dtype=float)

    def _exposure_fraction(self) -> float:
        """
        PERCENT_OF_CAPITAL -> value/100 (sudah divalidasi 0 < value <= 100
        oleh StrategyValidationService, value=100 = exposure penuh =
        perilaku existing sebelum position sizing diaktifkan).
        FIXED_QUANTITY -> exposure penuh (1.0), TIDAK didukung oleh engine
        return-based ini (lihat docstring modul) -- bukan bug, keterbatasan
        yang didokumentasikan eksplisit.
        """
        sizing = self._definition.position_sizing
        if sizing.type == PositionSizingType.PERCENT_OF_CAPITAL:
            return sizing.value / _PERCENT_OF_CAPITAL_DIVISOR
        return 1.0
