"""
Presentation Schemas: Portfolio Report Response
"""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel


class ReportPeriodSchema(BaseModel):
    """Rentang tanggal laporan (metadata -- lihat catatan di report_dto.py)."""

    start_date: date | None
    end_date: date | None
    label: str


class ReportSummarySchema(BaseModel):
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


class ReportPerformanceSchema(BaseModel):
    """Performance since-inception."""

    total_return_percent: float
    cumulative_return_percent: float
    period_return_available: bool
    note: str


class StressTestResultSchema(BaseModel):
    """Satu hasil stress test (reuse dari Risk Analytics)."""

    scenario: str
    price_shock_percent: float
    portfolio_value_before: float
    portfolio_value_after: float
    absolute_loss: float
    percent_loss: float


class ReportRiskSchema(BaseModel):
    """Risk metrics -- field None berarti tidak tersedia, bukan nol."""

    volatility: float | None
    sharpe_ratio: float | None
    value_at_risk_95: float | None
    stress_tests: list[StressTestResultSchema]
    unavailable_note: str


class ReportQuantSchema(BaseModel):
    """Quant analytics summary -- field None berarti tidak tersedia."""

    beta: float | None
    alpha: float | None
    sharpe_ratio: float | None
    fama_french_available: bool
    kelly_fraction: float | None
    unavailable_note: str


class ReportAllocationItemSchema(BaseModel):
    """Satu baris alokasi portfolio."""

    symbol: str
    value: float
    weight_percent: float


class ReportHoldingItemSchema(BaseModel):
    """Satu baris holding lengkap dengan harga terkini (bila tersedia)."""

    symbol: str
    quantity: Decimal
    average_cost: Decimal
    current_price: float | None
    market_value: float | None
    unrealized_pnl: float | None
    weight_percent: float | None
    price_available: bool


class ReportTransactionItemSchema(BaseModel):
    """Satu baris transaksi (saat ini selalu kosong -- lihat catatan modul)."""

    date: str
    symbol: str
    side: str
    quantity: Decimal
    price: Decimal
    value: Decimal


class PortfolioReportResponseSchema(BaseModel):
    """Response GET /reports/portfolio -- laporan lengkap, seluruh section."""

    period: ReportPeriodSchema
    summary: ReportSummarySchema
    performance: ReportPerformanceSchema
    risk: ReportRiskSchema
    quant: ReportQuantSchema
    allocation: list[ReportAllocationItemSchema]
    holdings: list[ReportHoldingItemSchema]
    transactions: list[ReportTransactionItemSchema]
    generated_at: datetime


class PerformanceReportResponseSchema(BaseModel):
    """Response GET /reports/performance -- hanya section performance."""

    period: ReportPeriodSchema
    performance: ReportPerformanceSchema
    generated_at: datetime


class RiskReportResponseSchema(BaseModel):
    """Response GET /reports/risk -- hanya section risk."""

    period: ReportPeriodSchema
    risk: ReportRiskSchema
    generated_at: datetime


class HoldingsReportResponseSchema(BaseModel):
    """Response GET /reports/holdings -- holdings + allocation."""

    period: ReportPeriodSchema
    holdings: list[ReportHoldingItemSchema]
    allocation: list[ReportAllocationItemSchema]
    generated_at: datetime


class QuantReportResponseSchema(BaseModel):
    """Response GET /reports/quant -- hanya section quant analytics."""

    period: ReportPeriodSchema
    quant: ReportQuantSchema
    generated_at: datetime
