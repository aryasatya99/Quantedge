"""
Use Case: GeneratePortfolioReportUseCase

Menyusun laporan analisis portfolio dengan MENG-ORKESTRASI kalkulasi
yang sudah ada di aplikasi ini (HoldingRepository, MarketDataRepository,
RunStressTestUseCase) -- tidak ada rumus finansial baru yang
diimplementasikan di sini. Lihat docstring app/application/dto/report_dto.py
untuk penjelasan lengkap batasan data (tidak ada riwayat transaksi,
tidak ada snapshot nilai historis).
"""

from datetime import datetime, timezone

from app.application.dto.report_dto import (
    GenerateReportInput,
    GeneratePortfolioReportOutput,
    ReportAllocationItemOutput,
    ReportHoldingItemOutput,
    ReportPeriodOutput,
    ReportPerformanceOutput,
    ReportQuantOutput,
    ReportRiskOutput,
    ReportSummaryOutput,
)
from app.application.use_cases.run_stress_test import RunStressTestUseCase
from app.domain.entities.holding import Holding
from app.domain.exceptions.domain_exceptions import InvalidDateRangeError
from app.domain.repositories.holding_repository import HoldingRepository
from app.domain.repositories.market_data_repository import MarketDataRepository
from app.domain.services.portfolio_valuation_service import PortfolioValuationService

_RISK_UNAVAILABLE_NOTE = (
    "Volatility, Sharpe Ratio, dan VaR tidak tersedia karena aplikasi ini belum "
    "menyimpan riwayat nilai portfolio historis. Stress test tersedia karena "
    "hanya membutuhkan nilai portfolio saat ini."
)

_PERFORMANCE_NOTE = (
    "Return dihitung sejak awal kepemilikan (cost basis vs nilai saat ini). "
    "Return per periode (mis. 1D/1W/1M) tidak tersedia karena aplikasi ini "
    "belum menyimpan snapshot nilai portfolio historis."
)

_QUANT_UNAVAILABLE_NOTE = (
    "Beta, Alpha, Sharpe Ratio, factor exposure (Fama-French), dan Kelly "
    "Criterion membutuhkan deret waktu return historis (asset returns, "
    "market returns, riwayat win/loss) sebagai input. Aplikasi ini tidak "
    "menyimpan data historis apa pun untuk portfolio user, sehingga "
    "metrik-metrik ini tidak dapat dihitung secara valid dan sengaja "
    "ditampilkan sebagai tidak tersedia, bukan angka yang dikarang."
)


class GeneratePortfolioReportUseCase:
    """Use case untuk menyusun laporan analisis portfolio milik satu user."""

    def __init__(
        self,
        holding_repository: HoldingRepository,
        market_data_repository: MarketDataRepository,
    ) -> None:
        self._holding_repository = holding_repository
        self._market_data_repository = market_data_repository

    async def execute(self, input_data: GenerateReportInput) -> GeneratePortfolioReportOutput:
        if (
            input_data.start_date is not None
            and input_data.end_date is not None
            and input_data.start_date > input_data.end_date
        ):
            raise InvalidDateRangeError("start_date tidak boleh setelah end_date")

        holdings = await self._holding_repository.find_all_by_user(input_data.user_id)

        valuation = await PortfolioValuationService.valuate(holdings, self._market_data_repository)
        prices = valuation.prices
        data_complete = valuation.data_complete
        portfolio_value = valuation.portfolio_value
        total_invested = sum(float(h.total_cost()) for h in holdings)
        total_pnl = portfolio_value - total_invested
        total_return_percent = (total_pnl / total_invested * 100) if total_invested > 0 else 0.0

        holding_items = self._build_holding_items(holdings, prices, portfolio_value)
        allocation = [
            ReportAllocationItemOutput(
                symbol=item.symbol,
                value=item.market_value,
                weight_percent=item.weight_percent,
            )
            for item in holding_items
            if item.market_value is not None and item.weight_percent is not None
        ]

        stress_tests = (
            RunStressTestUseCase().execute(portfolio_value) if portfolio_value > 0 else []
        )

        return GeneratePortfolioReportOutput(
            period=ReportPeriodOutput(
                start_date=input_data.start_date,
                end_date=input_data.end_date,
                label="Since Inception"
                if input_data.start_date is None and input_data.end_date is None
                else "Custom",
            ),
            summary=ReportSummaryOutput(
                portfolio_value=portfolio_value,
                total_invested=total_invested,
                cash_balance=None,
                unrealized_pnl=total_pnl,
                realized_pnl=None,
                total_pnl=total_pnl,
                total_return_percent=total_return_percent,
                number_of_holdings=len(holdings),
                data_complete=data_complete,
            ),
            performance=ReportPerformanceOutput(
                total_return_percent=total_return_percent,
                cumulative_return_percent=total_return_percent,
                period_return_available=False,
                note=_PERFORMANCE_NOTE,
            ),
            risk=ReportRiskOutput(
                volatility=None,
                sharpe_ratio=None,
                value_at_risk_95=None,
                stress_tests=stress_tests,
                unavailable_note=_RISK_UNAVAILABLE_NOTE,
            ),
            quant=ReportQuantOutput(
                beta=None,
                alpha=None,
                sharpe_ratio=None,
                fama_french_available=False,
                kelly_fraction=None,
                unavailable_note=_QUANT_UNAVAILABLE_NOTE,
            ),
            allocation=allocation,
            holdings=holding_items,
            transactions=[],
            generated_at=datetime.now(timezone.utc),
        )

    def _build_holding_items(
        self,
        holdings: list[Holding],
        prices: dict[str, float | None],
        portfolio_value: float,
    ) -> list[ReportHoldingItemOutput]:
        items = []
        for holding in holdings:
            price = prices.get(str(holding.symbol))
            if price is None:
                items.append(
                    ReportHoldingItemOutput(
                        symbol=str(holding.symbol),
                        quantity=holding.quantity,
                        average_cost=holding.average_buy_price,
                        current_price=None,
                        market_value=None,
                        unrealized_pnl=None,
                        weight_percent=None,
                        price_available=False,
                    )
                )
                continue

            market_value = float(holding.quantity) * price
            unrealized_pnl = market_value - float(holding.total_cost())
            weight_percent = (
                (market_value / portfolio_value * 100) if portfolio_value > 0 else 0.0
            )
            items.append(
                ReportHoldingItemOutput(
                    symbol=str(holding.symbol),
                    quantity=holding.quantity,
                    average_cost=holding.average_buy_price,
                    current_price=price,
                    market_value=market_value,
                    unrealized_pnl=unrealized_pnl,
                    weight_percent=weight_percent,
                    price_available=True,
                )
            )
        return items
