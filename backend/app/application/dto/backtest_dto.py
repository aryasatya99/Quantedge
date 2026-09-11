"""
Application DTOs untuk Backtesting Use Case
"""

from dataclasses import dataclass
from datetime import date as date_type

from app.domain.entities.trade import Trade
from app.domain.entities.trade_stats import TradeStats
from app.domain.value_objects.analysis_availability import AnalysisAvailability


@dataclass(frozen=True)
class TradeOutput:
    """
    Trade domain (`Trade`) + tanggal OPSIONAL. `entry_date`/`exit_date`
    None untuk flow raw-array (/backtest/run, /strategies/{id}/backtest
    -- tidak ada tanggal sama sekali di endpoint itu, TIDAK PERNAH
    dikarang), terisi HANYA untuk flow historical-data (dipetakan dari
    `HistoricalPriceBar.date` yang sudah diambil, TIDAK ADA permintaan
    data historis kedua).
    """

    entry_index: int
    exit_index: int
    direction: str
    return_pct: float
    holding_periods: int
    is_open_at_end: bool
    entry_date: date_type | None = None
    exit_date: date_type | None = None


def trade_output_from_domain(
    trade: Trade,
    entry_date: date_type | None = None,
    exit_date: date_type | None = None,
) -> TradeOutput:
    """Mapper murni structural Trade (domain) -> TradeOutput (application DTO)."""
    return TradeOutput(
        entry_index=trade.entry_index,
        exit_index=trade.exit_index,
        direction=trade.direction,
        return_pct=trade.return_pct,
        holding_periods=trade.holding_periods,
        is_open_at_end=trade.is_open_at_end,
        entry_date=entry_date,
        exit_date=exit_date,
    )


@dataclass(frozen=True)
class RunBacktestInput:
    """Input untuk RunBacktestUseCase."""

    prices: list[float]
    short_window: int
    long_window: int
    initial_capital: float
    transaction_cost_pct: float
    # Opsional -- kalau disuplai, HARUS berjumlah titik yang SAMA dengan
    # `prices` (korespondensi index langsung, endpoint ini tidak punya
    # tanggal untuk alignment berbasis tanggal). None (default) berarti
    # tidak ada perbandingan benchmark -- hasil backtest existing sama
    # sekali tidak berubah.
    benchmark_prices: list[float] | None = None
    # Risk-free rate untuk kalkulasi alpha (lewat CAPMService.analyze()) --
    # TERPISAH dari asumsi Sharpe ratio BacktestingService (yang tetap
    # rf=0, tidak diubah oleh field ini). Default sama dengan default
    # POST /portfolio-theory/capm untuk konsistensi.
    risk_free_rate: float = 0.02
    # Opsional -- degradasi return per posisi berubah, TERPISAH dari
    # transaction_cost_pct (lihat BacktestingService untuk mekanisme
    # lengkap & alasan kedua term ini terpisah). Default 0.0 -- hasil
    # backtest existing sama sekali tidak berubah.
    slippage_pct: float = 0.0
    # Milestone 19 -- SAMA PERSIS mekanisme transaction_cost_pct/
    # slippage_pct (lihat BacktestingService), TERM KETIGA yang
    # terpisah. Default 0.0 -- hasil backtest existing tidak berubah.
    spread_cost_pct: float = 0.0
    # Milestone 19 -- biaya TETAP dalam dolar per transaksi (BEDA dari
    # 3 term proporsional di atas, lihat BacktestingService untuk
    # mekanisme lengkap). Default 0.0 -- hasil backtest existing tidak
    # berubah.
    fixed_fee: float = 0.0
    # Opsional -- kalau True, hasil juga menyertakan `trades`/`trade_stats`
    # (lihat TradeReconstructionService). Default False -- TIDAK
    # menjalankan rekonstruksi trade sama sekali & response shape sama
    # persis dengan sebelum fitur ini ada.
    include_trades: bool = False


@dataclass(frozen=True)
class RunBacktestOutput:
    """Output hasil backtest lengkap."""

    total_return: float
    annualized_return: float
    annualized_volatility: float
    sharpe_ratio: float
    sortino_ratio: float
    calmar_ratio: float
    max_drawdown: float
    max_drawdown_duration: int
    recovery_duration: int | None
    recovery_factor: float
    num_trades: int
    win_rate: float
    equity_curve: list[float]
    # Milestone 19 -- lihat BacktestResult (domain entity) untuk
    # definisi lengkap. gross_return == total_return &
    # total_transaction_cost == 0.0 kalau semua parameter cost = 0.0
    # (default).
    gross_return: float = 0.0
    total_transaction_cost: float = 0.0
    # None kalau tidak ada benchmark yang diminta ATAU benchmark historis
    # gagal diresolusi/observasi tidak cukup -- TIDAK PERNAH dikarang.
    # benchmark_return: rata-rata return PER-PERIODE benchmark (konvensi
    # yang SAMA dengan CAPMService.analyze(), lihat
    # BacktestBenchmarkComparisonService).
    benchmark_return: float | None = None
    alpha: float | None = None
    beta: float | None = None
    # None kalau include_trades=False (default) ATAU tidak diminta --
    # TIDAK PERNAH dikarang jadi list kosong (beda makna dengan "0
    # trades ditemukan"). num_trades (di atas, sudah ada) TETAP
    # menghitung position-change events seperti sebelumnya, TIDAK
    # berubah -- trade_stats.total_trades (rekonstruksi round-trip)
    # BISA berbeda, khususnya kalau posisi masih terbuka di akhir data.
    trades: list[TradeOutput] | None = None
    trade_stats: TradeStats | None = None


@dataclass(frozen=True)
class RunBacktestFromHistoricalDataInput:
    """
    Input untuk RunBacktestFromHistoricalDataUseCase -- SAMA PERSIS
    dengan RunBacktestInput, kecuali `prices` diganti
    `symbol`/`start_date`/`end_date` (harga diresolusi lewat Historical
    Market Data infra, bukan disuplai caller). TIDAK ADA benchmark di
    sini -- perbandingan benchmark historis SUDAH ADA di
    `/strategies/{id}/backtest/historical` (strategy-owned); endpoint
    generik ini sengaja dibatasi ke lingkup MINIMAL yang diminta
    milestone (symbol+date range -> BacktestingService bawaan).
    """

    symbol: str
    start_date: date_type
    end_date: date_type
    short_window: int
    long_window: int
    initial_capital: float = 10_000.0
    transaction_cost_pct: float = 0.0
    slippage_pct: float = 0.0
    spread_cost_pct: float = 0.0
    fixed_fee: float = 0.0
    include_trades: bool = False


@dataclass(frozen=True)
class RunBacktestFromHistoricalDataOutput:
    """
    Output RunBacktestFromHistoricalDataUseCase -- pola
    status/result/reason/observations_used yang SAMA PERSIS dengan
    CAPM/Fama-French/Research/ML historical-data use case yang sudah
    ada.
    """

    status: AnalysisAvailability
    result: RunBacktestOutput | None
    reason: str | None
    observations_used: int
