"""
Application DTOs untuk Strategy Builder Use Cases
"""

import uuid
from dataclasses import dataclass
from datetime import date as date_type

from app.application.dto.backtest_dto import RunBacktestOutput
from app.domain.entities.strategy_definition import ConditionGroup, PositionSizing
from app.domain.value_objects.analysis_availability import AnalysisAvailability


@dataclass(frozen=True)
class SaveStrategyInput:
    """Input untuk CreateStrategyUseCase/UpdateStrategyUseCase."""

    user_id: uuid.UUID
    name: str
    description: str
    symbol: str | None
    timeframe: str | None
    entry_rule: ConditionGroup
    exit_rule: ConditionGroup
    position_sizing: PositionSizing


@dataclass(frozen=True)
class StrategyOutput:
    """Output merepresentasikan satu StrategyDefinition, dikembalikan oleh use case."""

    id: uuid.UUID
    name: str
    description: str
    symbol: str | None
    timeframe: str | None
    entry_rule: ConditionGroup
    exit_rule: ConditionGroup
    position_sizing: PositionSizing
    condition_count: int
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class BacktestStrategyInput:
    """Input untuk BacktestStrategyUseCase -- prices disediakan client, sama seperti /backtest/run."""

    strategy_id: uuid.UUID
    user_id: uuid.UUID
    prices: list[float]
    initial_capital: float
    transaction_cost_pct: float
    # Opsional -- SAMA PERSIS dengan benchmark_prices/risk_free_rate di
    # RunBacktestInput (/backtest/run): HARUS berjumlah titik yang sama
    # dengan prices (tidak ada tanggal di endpoint raw-array ini). None
    # (default) berarti tidak ada perbandingan benchmark.
    benchmark_prices: list[float] | None = None
    risk_free_rate: float = 0.02
    # Opsional -- SAMA PERSIS dengan slippage_pct di RunBacktestInput.
    # Default 0.0 -- hasil backtest existing sama sekali tidak berubah.
    slippage_pct: float = 0.0
    # Milestone 19 -- SAMA PERSIS spread_cost_pct/fixed_fee di
    # RunBacktestInput. Default 0.0 -- hasil backtest existing tidak berubah.
    spread_cost_pct: float = 0.0
    fixed_fee: float = 0.0
    # Opsional -- SAMA PERSIS dengan include_trades di RunBacktestInput.
    # Default False -- response shape sama persis dengan sebelum fitur ini ada.
    include_trades: bool = False


@dataclass(frozen=True)
class BacktestStrategyFromHistoricalDataInput:
    """
    Input untuk BacktestStrategyFromHistoricalDataUseCase -- alih-alih
    caller mengirim array harga mentah, cukup kirim symbol + rentang
    tanggal. Historical Market Data infra yang mengambil harganya.
    """

    strategy_id: uuid.UUID
    user_id: uuid.UUID
    symbol: str
    start_date: date_type
    end_date: date_type
    initial_capital: float = 10_000.0
    transaction_cost_pct: float = 0.0
    # Opsional -- symbol benchmark untuk dibandingkan (mis. "SPY"),
    # diresolusi lewat Historical Market Data infra yang SAMA (reuse
    # penuh GetReturnSeriesUseCase, TIDAK bypass provider/coalescing).
    # None (default) berarti tidak ada perbandingan benchmark. Kalau
    # resolusi gagal/observasi overlap tidak cukup, hasil backtest UTAMA
    # TETAP AVAILABLE seperti biasa -- hanya benchmark_return/alpha/beta
    # yang None (benchmark bersifat aditif/opsional terhadap backtest
    # yang sudah valid, TIDAK PERNAH menggagalkan backtest yang berhasil).
    benchmark_symbol: str | None = None
    risk_free_rate: float = 0.02
    # Opsional -- SAMA PERSIS dengan slippage_pct di RunBacktestInput.
    # Default 0.0 -- hasil backtest existing sama sekali tidak berubah.
    slippage_pct: float = 0.0
    # Milestone 19 -- SAMA PERSIS spread_cost_pct/fixed_fee di
    # RunBacktestInput. Default 0.0 -- hasil backtest existing tidak berubah.
    spread_cost_pct: float = 0.0
    fixed_fee: float = 0.0
    # Opsional -- SAMA PERSIS dengan include_trades di RunBacktestInput.
    # entry_date/exit_date trade akan diisi dari HistoricalPriceBar.date
    # yang SUDAH diambil untuk backtest ini (TIDAK ADA request kedua).
    include_trades: bool = False


@dataclass(frozen=True)
class BacktestStrategyFromHistoricalDataOutput:
    """Output BacktestStrategyFromHistoricalDataUseCase -- lihat AnalysisAvailability."""

    status: AnalysisAvailability
    result: RunBacktestOutput | None
    reason: str | None
    observations_used: int
