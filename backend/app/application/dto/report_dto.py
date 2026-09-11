"""
Application DTOs untuk Portfolio Report Use Case

Reports adalah lapisan orkestrasi/agregasi murni -- TIDAK ada
perhitungan finansial baru yang diduplikasi di sini. Setiap angka
berasal dari data/kalkulasi yang sudah ada di aplikasi ini:

- Holding & total_cost()          -> HoldingRepository (sudah ada, P1-2)
- Harga terkini per symbol        -> MarketDataRepository (sudah ada)
- Stress test scenario            -> RunStressTestUseCase (sudah ada)

Aplikasi ini TIDAK menyimpan snapshot nilai portfolio historis maupun
riwayat transaksi apa pun -- hanya posisi holding saat ini. Karena itu:

- Performance/return HANYA bisa dihitung "since inception" (cost basis
  vs nilai sekarang), BUKAN return per-periode (1D/1W/1M/dst).
- Volatility, Sharpe Ratio, dan VaR portfolio TIDAK bisa dihitung
  secara valid tanpa deret waktu return historis -- field-field ini
  sengaja bernilai None (bukan angka yang dikarang), sesuai instruksi
  "display an appropriate unavailable state rather than inventing a
  number".
- Transactions SELALU list kosong -- tidak ada entity/repository
  transaksi di aplikasi ini sama sekali. Karena itu Realized P&L juga
  SELALU None (realized P&L hanya bisa dihitung dari riwayat transaksi
  jual, yang tidak pernah tercatat).
- Cash balance SELALU None -- aplikasi ini hanya melacak Holding aset,
  tidak ada konsep saldo kas/cash account sama sekali.
- CAPM (beta/alpha), Fama-French factor exposure, dan Kelly Criterion
  SEMUANYA membutuhkan deret waktu return historis (asset returns,
  market returns, win/loss history) sebagai input -- lihat
  CAPMService, FamaFrenchService, KellyCriterionService masing-masing.
  Karena aplikasi ini tidak menyimpan data historis apa pun, metrik ini
  TIDAK BISA dihitung secara valid untuk portfolio user dan sengaja
  bernilai None di Quant Analytics Summary.
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from app.application.dto.risk_analytics_dto import StressTestOutput


@dataclass(frozen=True)
class GenerateReportInput:
    """Input untuk GeneratePortfolioReportUseCase."""

    user_id: uuid.UUID
    start_date: date | None = None
    end_date: date | None = None


@dataclass(frozen=True)
class ReportPeriodOutput:
    """Rentang tanggal laporan yang diminta user (metadata, lihat catatan modul)."""

    start_date: date | None
    end_date: date | None
    label: str


@dataclass(frozen=True)
class ReportSummaryOutput:
    """Ringkasan nilai portfolio saat ini."""

    portfolio_value: float
    total_invested: float
    cash_balance: float | None
    unrealized_pnl: float
    realized_pnl: float | None
    total_pnl: float
    total_return_percent: float
    number_of_holdings: int
    data_complete: bool


@dataclass(frozen=True)
class ReportPerformanceOutput:
    """Performance since-inception -- lihat catatan modul soal keterbatasan periode."""

    total_return_percent: float
    cumulative_return_percent: float
    period_return_available: bool
    note: str


@dataclass(frozen=True)
class ReportRiskOutput:
    """Risk metrics -- volatility/sharpe/VaR None bila tidak bisa dihitung valid."""

    volatility: float | None
    sharpe_ratio: float | None
    value_at_risk_95: float | None
    stress_tests: list[StressTestOutput]
    unavailable_note: str


@dataclass(frozen=True)
class ReportQuantOutput:
    """
    Ringkasan quant analytics -- SEMUA field None karena CAPM/Fama-French/
    Kelly membutuhkan deret waktu return historis yang tidak disimpan
    aplikasi ini. Lihat catatan modul di atas.
    """

    beta: float | None
    alpha: float | None
    sharpe_ratio: float | None
    fama_french_available: bool
    kelly_fraction: float | None
    unavailable_note: str


@dataclass(frozen=True)
class ReportAllocationItemOutput:
    """Satu baris alokasi portfolio berdasarkan symbol."""

    symbol: str
    value: float
    weight_percent: float


@dataclass(frozen=True)
class ReportHoldingItemOutput:
    """Satu baris holding lengkap dengan harga terkini (bila tersedia)."""

    symbol: str
    quantity: Decimal
    average_cost: Decimal
    current_price: float | None
    market_value: float | None
    unrealized_pnl: float | None
    weight_percent: float | None
    price_available: bool


@dataclass(frozen=True)
class ReportTransactionItemOutput:
    """Satu baris transaksi -- lihat catatan modul, selalu list kosong saat ini."""

    date: str
    symbol: str
    side: str
    quantity: Decimal
    price: Decimal
    value: Decimal


@dataclass(frozen=True)
class GeneratePortfolioReportOutput:
    """Output lengkap laporan portfolio."""

    period: ReportPeriodOutput
    summary: ReportSummaryOutput
    performance: ReportPerformanceOutput
    risk: ReportRiskOutput
    quant: ReportQuantOutput
    allocation: list[ReportAllocationItemOutput]
    holdings: list[ReportHoldingItemOutput]
    transactions: list[ReportTransactionItemOutput]
    generated_at: datetime
