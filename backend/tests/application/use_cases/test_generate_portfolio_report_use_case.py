"""
Unit Tests: GeneratePortfolioReportUseCase
"""

import uuid
from datetime import date
from decimal import Decimal

import pytest

from app.application.dto.report_dto import GenerateReportInput
from app.application.use_cases.generate_portfolio_report import GeneratePortfolioReportUseCase
from app.domain.entities.holding import Holding
from app.domain.exceptions.domain_exceptions import InvalidDateRangeError
from app.domain.value_objects.stock_symbol import StockSymbol
from tests.fakes.fake_holding_repository import FakeHoldingRepository
from tests.fakes.fake_market_data_repository import FakeMarketDataRepository

USER_A = uuid.uuid4()
USER_B = uuid.uuid4()


def _make_holding(user_id, symbol, quantity, average_buy_price) -> Holding:
    return Holding.create_new(
        user_id=user_id,
        symbol=StockSymbol(symbol),
        quantity=Decimal(quantity),
        average_buy_price=Decimal(average_buy_price),
    )


@pytest.fixture
def holding_repository() -> FakeHoldingRepository:
    return FakeHoldingRepository()


@pytest.fixture
def market_data_repository() -> FakeMarketDataRepository:
    return FakeMarketDataRepository()


@pytest.fixture
def use_case(holding_repository, market_data_repository) -> GeneratePortfolioReportUseCase:
    return GeneratePortfolioReportUseCase(holding_repository, market_data_repository)


class TestEmptyPortfolio:
    async def test_returns_zeroed_report_for_user_with_no_holdings(self, use_case):
        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        assert result.summary.portfolio_value == 0.0
        assert result.summary.total_invested == 0.0
        assert result.summary.total_pnl == 0.0
        assert result.holdings == []
        assert result.allocation == []
        assert result.risk.stress_tests == []

    async def test_transactions_are_always_empty(self, use_case):
        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        assert result.transactions == []


class TestSingleHolding:
    async def test_computes_summary_and_pnl(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "AAPL", "10", "100"))
        market_data_repository.set_price("AAPL", 150.0)

        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        assert result.summary.portfolio_value == pytest.approx(1500.0)
        assert result.summary.total_invested == pytest.approx(1000.0)
        assert result.summary.total_pnl == pytest.approx(500.0)
        assert result.summary.total_return_percent == pytest.approx(50.0)
        assert result.summary.data_complete is True

    async def test_holding_item_fields_are_correct(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "AAPL", "10", "100"))
        market_data_repository.set_price("AAPL", 150.0)

        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        item = result.holdings[0]
        assert item.symbol == "AAPL"
        assert item.current_price == 150.0
        assert item.market_value == pytest.approx(1500.0)
        assert item.unrealized_pnl == pytest.approx(500.0)
        assert item.weight_percent == pytest.approx(100.0)
        assert item.price_available is True

    async def test_allocation_weight_is_100_percent_for_single_holding(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "AAPL", "10", "100"))
        market_data_repository.set_price("AAPL", 150.0)

        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        assert len(result.allocation) == 1
        assert result.allocation[0].weight_percent == pytest.approx(100.0)


class TestMultipleHoldings:
    async def test_allocation_weights_sum_to_100_percent(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "AAPL", "10", "100"))
        await holding_repository.save(_make_holding(USER_A, "MSFT", "5", "200"))
        market_data_repository.set_price("AAPL", 150.0)
        market_data_repository.set_price("MSFT", 200.0)

        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        total_weight = sum(a.weight_percent for a in result.allocation)
        assert total_weight == pytest.approx(100.0)

    async def test_only_returns_holdings_for_requesting_user(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "AAPL", "10", "100"))
        await holding_repository.save(_make_holding(USER_B, "GOOGL", "3", "500"))
        market_data_repository.set_price("AAPL", 150.0)
        market_data_repository.set_price("GOOGL", 600.0)

        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        symbols = [h.symbol for h in result.holdings]
        assert symbols == ["AAPL"]


class TestPriceUnavailable:
    async def test_holding_with_unavailable_quote_is_marked_unavailable(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "UNKNOWN", "10", "100"))
        market_data_repository.fail_quote_for("UNKNOWN")

        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        item = result.holdings[0]
        assert item.price_available is False
        assert item.current_price is None
        assert item.market_value is None
        assert item.unrealized_pnl is None
        assert result.summary.data_complete is False

    async def test_provider_error_does_not_crash_report(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "AAPL", "10", "100"))
        market_data_repository.raise_provider_error_for("AAPL")

        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        assert result.holdings[0].price_available is False
        assert result.summary.data_complete is False

    async def test_unavailable_holding_excluded_from_allocation(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "AAPL", "10", "100"))
        await holding_repository.save(_make_holding(USER_A, "UNKNOWN", "5", "50"))
        market_data_repository.set_price("AAPL", 150.0)
        market_data_repository.fail_quote_for("UNKNOWN")

        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        symbols_in_allocation = [a.symbol for a in result.allocation]
        assert symbols_in_allocation == ["AAPL"]


class TestRiskMetrics:
    async def test_volatility_sharpe_var_are_unavailable(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "AAPL", "10", "100"))
        market_data_repository.set_price("AAPL", 150.0)

        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        assert result.risk.volatility is None
        assert result.risk.sharpe_ratio is None
        assert result.risk.value_at_risk_95 is None
        assert result.risk.unavailable_note != ""

    async def test_stress_tests_run_when_portfolio_has_value(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "AAPL", "10", "100"))
        market_data_repository.set_price("AAPL", 150.0)

        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        assert len(result.risk.stress_tests) > 0
        for scenario in result.risk.stress_tests:
            assert scenario.portfolio_value_before == pytest.approx(1500.0)

    async def test_no_stress_tests_when_portfolio_value_is_zero(self, use_case):
        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        assert result.risk.stress_tests == []


class TestPerformance:
    async def test_period_return_is_marked_unavailable(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "AAPL", "10", "100"))
        market_data_repository.set_price("AAPL", 150.0)

        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        assert result.performance.period_return_available is False
        assert result.performance.total_return_percent == pytest.approx(50.0)


class TestReportPeriod:
    async def test_no_dates_produces_since_inception_label(self, use_case):
        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        assert result.period.label == "Since Inception"

    async def test_custom_dates_are_reflected_in_period(self, use_case):
        result = await use_case.execute(
            GenerateReportInput(
                user_id=USER_A,
                start_date=date(2026, 1, 1),
                end_date=date(2026, 6, 1),
            )
        )

        assert result.period.label == "Custom"
        assert result.period.start_date == date(2026, 1, 1)
        assert result.period.end_date == date(2026, 6, 1)

    async def test_invalid_date_range_raises_error(self, use_case):
        with pytest.raises(InvalidDateRangeError):
            await use_case.execute(
                GenerateReportInput(
                    user_id=USER_A,
                    start_date=date(2026, 6, 1),
                    end_date=date(2026, 1, 1),
                )
            )


class TestSummaryExtendedFields:
    async def test_number_of_holdings_reflects_holding_count(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "AAPL", "10", "100"))
        await holding_repository.save(_make_holding(USER_A, "MSFT", "5", "200"))
        market_data_repository.set_price("AAPL", 150.0)
        market_data_repository.set_price("MSFT", 200.0)

        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        assert result.summary.number_of_holdings == 2

    async def test_number_of_holdings_is_zero_for_empty_portfolio(self, use_case):
        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        assert result.summary.number_of_holdings == 0

    async def test_cash_balance_and_realized_pnl_are_unavailable(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "AAPL", "10", "100"))
        market_data_repository.set_price("AAPL", 150.0)

        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        assert result.summary.cash_balance is None
        assert result.summary.realized_pnl is None

    async def test_unrealized_pnl_equals_total_pnl(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "AAPL", "10", "100"))
        market_data_repository.set_price("AAPL", 150.0)

        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        assert result.summary.unrealized_pnl == result.summary.total_pnl == pytest.approx(500.0)


class TestQuantAnalyticsSummary:
    async def test_all_quant_metrics_are_unavailable(
        self, use_case, holding_repository, market_data_repository
    ):
        await holding_repository.save(_make_holding(USER_A, "AAPL", "10", "100"))
        market_data_repository.set_price("AAPL", 150.0)

        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        assert result.quant.beta is None
        assert result.quant.alpha is None
        assert result.quant.sharpe_ratio is None
        assert result.quant.kelly_fraction is None
        assert result.quant.fama_french_available is False
        assert result.quant.unavailable_note != ""

    async def test_quant_section_present_for_empty_portfolio(self, use_case):
        result = await use_case.execute(GenerateReportInput(user_id=USER_A))

        assert result.quant.beta is None
        assert result.quant.unavailable_note != ""
