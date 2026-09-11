"""
Presentation Schemas: Backtest Request & Response
"""

from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.domain.value_objects.analysis_availability import AnalysisAvailability

# Sama dengan batas yang sudah dipakai POST /ml/train & POST /ml/signal
# (lihat ml_signal_schema.py) -- mencegah payload prices tak terbatas
# (endpoint ini public, tanpa autentikasi) memicu komputasi pandas yang
# sangat mahal dalam satu request.
_MAX_PRICE_POINTS = 5000

# `allow_inf_nan=False` menolak NaN/Infinity langsung di lapisan schema
# untuk field benchmark baru -- pola yang sama dengan _FinitePrice di
# ml_signal_schema.py.
_FiniteBenchmarkPrice = Annotated[float, Field(allow_inf_nan=False)]


class RunBacktestRequestSchema(BaseModel):
    """Request body untuk POST /backtest/run."""

    prices: list[float] = Field(
        ...,
        min_length=60,
        max_length=_MAX_PRICE_POINTS,
        description="Array harga historis (minimal 60 titik data)",
    )
    short_window: int = Field(20, gt=0, description="Periode moving average jangka pendek")
    long_window: int = Field(50, gt=0, description="Periode moving average jangka panjang")
    initial_capital: float = Field(10_000.0, gt=0)
    transaction_cost_pct: float = Field(0.0, ge=0, lt=1, description="Biaya transaksi per trade, misal 0.001 = 0.1%")
    benchmark_prices: list[_FiniteBenchmarkPrice] | None = Field(
        None,
        min_length=60,
        max_length=_MAX_PRICE_POINTS,
        description=(
            "Opsional -- array harga benchmark untuk dibandingkan (mis. SPY), HARUS "
            "berjumlah titik yang sama dengan `prices` (korespondensi index langsung, "
            "tidak ada tanggal di endpoint ini). None berarti tidak ada perbandingan "
            "benchmark -- hasil backtest lain sama sekali tidak berubah."
        ),
    )
    risk_free_rate: float = Field(
        0.02,
        description=(
            "Risk-free rate untuk kalkulasi alpha benchmark (lewat CAPMService), TERPISAH "
            "dari asumsi Sharpe ratio backtest (tetap rf=0, tidak diubah field ini)."
        ),
    )
    slippage_pct: float = Field(
        0.0,
        ge=0,
        lt=1,
        description=(
            "Degradasi return per posisi berubah, misal 0.0005 = 0.05% -- TERPISAH dari "
            "transaction_cost_pct (dua term independen, tidak digabung), mekanisme sama "
            "(lihat BacktestingService). Default 0.0 -- hasil backtest existing tidak berubah."
        ),
    )
    spread_cost_pct: float = Field(
        0.0,
        ge=0,
        lt=1,
        allow_inf_nan=False,
        description=(
            "Milestone 19 -- bid-ask spread, dikonfigurasi manual (aplikasi ini TIDAK punya "
            "sumber data bid/ask historis riil), mekanisme SAMA PERSIS transaction_cost_pct/"
            "slippage_pct. Default 0.0 -- hasil backtest existing tidak berubah."
        ),
    )
    fixed_fee: float = Field(
        0.0,
        ge=0,
        allow_inf_nan=False,
        description=(
            "Milestone 19 -- biaya TETAP dalam dolar per transaksi (BUKAN persentase). "
            "Default 0.0 -- hasil backtest existing tidak berubah."
        ),
    )
    include_trades: bool = Field(
        False,
        description=(
            "Opsional -- kalau True, response juga menyertakan `trades`/`trade_stats` "
            "(entry/exit, return per-trade sudah termasuk cost & slippage, statistik "
            "agregat). Default False -- rekonstruksi trade TIDAK dijalankan sama sekali "
            "& response shape sama persis dengan sebelum fitur ini ada."
        ),
    )


class TradeResponseSchema(BaseModel):
    """
    Satu trade (entry->exit) yang direkonstruksi dari posisi internal
    engine (lihat TradeReconstructionService) -- `return_pct` SUDAH
    termasuk transaction_cost_pct & slippage_pct, KONSISTEN dengan
    equity_curve. `entry_date`/`exit_date` None untuk flow raw-array
    (tidak ada tanggal), terisi untuk flow historical-data.
    """

    model_config = ConfigDict(from_attributes=True)

    entry_index: int
    exit_index: int
    direction: str = Field(description="Saat ini selalu 'long' -- strategi yang ada HANYA long/flat.")
    return_pct: float
    holding_periods: int
    is_open_at_end: bool = Field(
        description=(
            "True kalau posisi masih terbuka di akhir data -- trade ini TETAP muncul di "
            "`trades`, TAPI dikecualikan dari trade_win_rate/profit_factor di trade_stats "
            "(belum direalisasi, bukan win/loss)."
        )
    )
    entry_date: date | None = None
    exit_date: date | None = None


class TradeStatsResponseSchema(BaseModel):
    """
    Statistik agregat trade-level. `trade_win_rate` TERPISAH dari
    `win_rate` yang sudah ada (period-based, tidak berubah) -- dua
    metrik yang berbeda maknanya, TIDAK PERNAH boleh disamakan.
    """

    model_config = ConfigDict(from_attributes=True)

    total_trades: int
    winning_trades: int
    losing_trades: int
    trade_win_rate: float
    profit_factor: float | None = Field(
        None, description="None kalau tidak ada losing trade (TIDAK PERNAH infinity)."
    )
    expectancy: float
    average_win: float | None = None
    average_loss: float | None = None
    largest_win: float | None = None
    largest_loss: float | None = None
    winning_streak: int = Field(
        0, description="Streak win terpanjang (closed trades, urutan kronologis)."
    )
    losing_streak: int = Field(
        0, description="Streak loss terpanjang (closed trades, urutan kronologis)."
    )


class RunBacktestResponseSchema(BaseModel):
    """Response hasil backtest lengkap."""

    total_return: float
    annualized_return: float
    annualized_volatility: float
    sharpe_ratio: float
    sortino_ratio: float = Field(
        description="SAMA seperti sharpe_ratio, TAPI penyebutnya HANYA downside deviation "
        "(std periode return negatif, disetahunkan) -- 0.0 kalau tidak ada periode negatif."
    )
    calmar_ratio: float = Field(
        description="annualized_return / max_drawdown -- 0.0 kalau max_drawdown=0."
    )
    max_drawdown: float
    max_drawdown_duration: int = Field(
        description="Run terpanjang periode berturut-turut 'underwater' (di bawah puncak equity_curve sebelumnya)."
    )
    recovery_duration: int | None = Field(
        description="Periode dari titik terendah episode max_drawdown sampai equity_curve pertama kali kembali ke puncak sebelumnya -- None kalau belum pulih sampai akhir data."
    )
    recovery_factor: float = Field(
        description="total_return / abs(max_drawdown) -- 0.0 kalau max_drawdown=0."
    )
    num_trades: int
    win_rate: float
    equity_curve: list[float]
    gross_return: float = Field(
        0.0,
        description="total_return TANPA transaction_cost_pct/slippage_pct/spread_cost_pct/fixed_fee sama sekali.",
    )
    total_transaction_cost: float = Field(
        0.0,
        description="Total biaya eksekusi dalam DOLAR -- 0.0 kalau semua parameter cost = 0.0 (default).",
    )
    benchmark_return: float | None = Field(
        None,
        description=(
            "Rata-rata return PER-PERIODE benchmark (bukan CAGR/annualized/cumulative) -- "
            "None kalau tidak ada benchmark yang diminta atau tidak bisa diresolusi."
        ),
    )
    alpha: float | None = Field(None, description="Alpha strategi vs benchmark (CAPMService.analyze()).")
    beta: float | None = Field(None, description="Beta strategi vs benchmark (CAPMService.analyze()).")
    trades: list[TradeResponseSchema] | None = Field(
        None,
        description="None kalau include_trades=False (default) atau tidak diminta.",
    )
    trade_stats: TradeStatsResponseSchema | None = Field(
        None,
        description="None kalau include_trades=False (default) atau tidak diminta.",
    )


class RunBacktestHistoricalRequestSchema(BaseModel):
    """
    Request body untuk POST /backtest/run/historical -- SAMA PERSIS
    dengan RunBacktestRequestSchema, kecuali `prices` diganti
    `symbol`/`start_date`/`end_date` (harga diresolusi lewat Historical
    Market Data infra yang sudah ada, bukan disuplai caller). TIDAK ADA
    benchmark_prices di sini -- endpoint generik ini sengaja dibatasi
    ke lingkup minimal (lihat RunBacktestFromHistoricalDataUseCase);
    perbandingan benchmark historis sudah tersedia lewat
    POST /strategies/{id}/backtest/historical.
    """

    symbol: str = Field(..., max_length=20)
    start_date: date
    end_date: date
    short_window: int = Field(20, gt=0)
    long_window: int = Field(50, gt=0)
    initial_capital: float = Field(10_000.0, gt=0)
    transaction_cost_pct: float = Field(0.0, ge=0, lt=1)
    slippage_pct: float = Field(0.0, ge=0, lt=1)
    spread_cost_pct: float = Field(0.0, ge=0, lt=1, allow_inf_nan=False)
    fixed_fee: float = Field(0.0, ge=0, allow_inf_nan=False)
    include_trades: bool = False


class RunBacktestHistoricalResponseSchema(BaseModel):
    """Response POST /backtest/run/historical."""

    status: AnalysisAvailability
    result: RunBacktestResponseSchema | None
    reason: str | None
    observations_used: int
