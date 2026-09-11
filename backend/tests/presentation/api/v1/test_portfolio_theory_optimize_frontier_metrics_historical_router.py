"""
Integration Tests: Portfolio Theory Router --
POST /portfolio-theory/optimize/historical
POST /portfolio-theory/efficient-frontier/historical
POST /portfolio-theory/metrics/historical

Fokus HANYA pada tiga endpoint historical-data baru (endpoint
raw-array /optimize, /efficient-frontier, /metrics sudah ada test-nya
sendiri -- tidak diubah sama sekali di milestone ini).
"""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.analyze_portfolio_metrics_from_historical_data import (
    AnalyzePortfolioMetricsFromHistoricalDataUseCase,
)
from app.application.use_cases.get_efficient_frontier_from_historical_data import (
    GetEfficientFrontierFromHistoricalDataUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.application.use_cases.optimize_portfolio_from_historical_data import (
    OptimizePortfolioFromHistoricalDataUseCase,
)
from app.application.use_cases.resolve_historical_portfolio_returns import (
    ResolveHistoricalPortfolioReturnsUseCase,
)
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from app.presentation.dependencies.portfolio_theory_dependencies import (
    get_analyze_portfolio_metrics_from_historical_data_use_case,
    get_efficient_frontier_from_historical_data_use_case,
    get_optimize_portfolio_from_historical_data_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_redis_client import FakeRedisClient


def _bars(symbol: str, n: int, seed: int) -> list[HistoricalPriceBar]:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.0), 1.0))
    return [
        HistoricalPriceBar(
            symbol=symbol,
            date=date(2026, 1, 1) + timedelta(days=i),
            interval=PriceInterval.DAILY,
            open=Decimal(str(p)),
            high=Decimal(str(p)),
            low=Decimal(str(p)),
            close=Decimal(str(p)),
            adjusted_close=Decimal(str(p)),
            volume=1000,
        )
        for i, p in enumerate(prices)
    ]


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def client(provider):
    repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(repository, provider)
    return_series_use_case = GetReturnSeriesUseCase(historical_use_case)
    resolver = ResolveHistoricalPortfolioReturnsUseCase(return_series_use_case)

    app.dependency_overrides[get_optimize_portfolio_from_historical_data_use_case] = (
        lambda: OptimizePortfolioFromHistoricalDataUseCase(resolver)
    )
    app.dependency_overrides[get_efficient_frontier_from_historical_data_use_case] = (
        lambda: GetEfficientFrontierFromHistoricalDataUseCase(resolver)
    )
    app.dependency_overrides[get_analyze_portfolio_metrics_from_historical_data_use_case] = (
        lambda: AnalyzePortfolioMetricsFromHistoricalDataUseCase(resolver)
    )
    app.dependency_overrides[get_redis_client] = lambda: FakeRedisClient()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestOptimizeHistoricalEndpoint:
    def test_returns_available_with_sufficient_data(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 60, seed=2))
        provider.set_bars("NVDA", _bars("NVDA", 60, seed=3))

        response = client.post(
            "/api/v1/portfolio-theory/optimize/historical",
            json={
                "symbols": ["AAPL", "MSFT", "NVDA"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-15",
                "optimization_type": "min_variance",
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"] is not None
        assert len(body["result"]["weights"]) == 3
        assert sum(body["result"]["weights"]) == pytest.approx(1.0, abs=1e-4)

    def test_max_sharpe_optimization_type(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 60, seed=2))

        response = client.post(
            "/api/v1/portfolio-theory/optimize/historical",
            json={
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-15",
                "optimization_type": "max_sharpe",
            },
        )

        assert response.status_code == 200
        assert response.json()["status"] == "AVAILABLE"

    def test_returns_unavailable_when_symbol_has_no_data(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.mark_unavailable("MSFT")

        response = client.post(
            "/api/v1/portfolio-theory/optimize/historical",
            json={
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-15",
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["result"] is None

    def test_single_symbol_returns_422(self, client):
        response = client.post(
            "/api/v1/portfolio-theory/optimize/historical",
            json={
                "symbols": ["AAPL"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-15",
            },
        )

        assert response.status_code == 422

    def test_existing_raw_array_optimize_endpoint_still_works_unchanged(self, client):
        rng = np.random.default_rng(1)
        returns_matrix = [[float(rng.normal(0.001, 0.01)) for _ in range(3)] for _ in range(60)]

        response = client.post(
            "/api/v1/portfolio-theory/optimize",
            json={"returns_matrix": returns_matrix, "optimization_type": "min_variance"},
        )

        assert response.status_code == 200

    def test_max_sharpe_infeasible_returns_400_not_500(self, client):
        """
        Milestone 16 regression -- the original bug (TypeError:
        unsupported operand type(s) for /: 'NoneType' and 'NoneType')
        surfaced as an unhandled 500 for exactly this input shape (every
        asset's expected return below risk_free_rate -> infeasible QP).
        Must now be a clean 400 (InvalidPortfolioError via the global
        DomainError fallback handler), never a 500, never a fabricated
        200 with garbage weights.
        """
        all_negative_returns = [
            [-0.001, -0.002, -0.0015],
            [-0.0012, -0.0018, -0.0011],
            [-0.0009, -0.0021, -0.0013],
        ] * 20

        response = client.post(
            "/api/v1/portfolio-theory/optimize",
            json={
                "returns_matrix": all_negative_returns,
                "optimization_type": "max_sharpe",
                "risk_free_rate": 0.02,
            },
        )

        assert response.status_code == 400
        assert "detail" in response.json()

    def test_risk_parity_optimization_type_historical(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 60, seed=2))
        provider.set_bars("NVDA", _bars("NVDA", 60, seed=3))

        response = client.post(
            "/api/v1/portfolio-theory/optimize/historical",
            json={
                "symbols": ["AAPL", "MSFT", "NVDA"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-15",
                "optimization_type": "risk_parity",
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        result = body["result"]
        assert len(result["weights"]) == 3
        assert sum(result["weights"]) == pytest.approx(1.0, abs=1e-3)
        assert all(w >= -1e-6 for w in result["weights"])
        assert result["risk_contributions"] is not None
        assert result["normalized_risk_contributions"] is not None
        assert sum(result["normalized_risk_contributions"]) == pytest.approx(1.0, abs=1e-3)
        for normalized_rc in result["normalized_risk_contributions"]:
            assert normalized_rc == pytest.approx(1 / 3, abs=0.1)

    def test_risk_parity_raw_array_endpoint(self, client):
        rng = np.random.default_rng(3)
        returns_matrix = np.column_stack([
            rng.normal(0.0006, 0.010, 100),
            rng.normal(0.0006, 0.020, 100),
            rng.normal(0.0006, 0.030, 100),
        ]).tolist()

        response = client.post(
            "/api/v1/portfolio-theory/optimize",
            json={"returns_matrix": returns_matrix, "optimization_type": "risk_parity"},
        )

        assert response.status_code == 200
        body = response.json()
        assert sum(body["weights"]) == pytest.approx(1.0, abs=1e-3)
        # lower-volatility asset must get more weight (genuine risk parity,
        # not equal-weight in disguise -- lihat critical rule #6).
        assert body["weights"][0] > body["weights"][1] > body["weights"][2]

    def test_min_variance_and_max_sharpe_responses_omit_risk_contributions(self, client):
        rng = np.random.default_rng(4)
        returns_matrix = [[float(rng.normal(0.001, 0.01)) for _ in range(2)] for _ in range(60)]

        response = client.post(
            "/api/v1/portfolio-theory/optimize",
            json={"returns_matrix": returns_matrix, "optimization_type": "min_variance"},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["risk_contributions"] is None
        assert body["normalized_risk_contributions"] is None

    def test_risk_parity_constant_asset_returns_400(self, client):
        constant_asset_returns = [[0.01, 0.0], [-0.005, 0.0], [0.02, 0.0]] * 5

        response = client.post(
            "/api/v1/portfolio-theory/optimize",
            json={"returns_matrix": constant_asset_returns, "optimization_type": "risk_parity"},
        )

        assert response.status_code == 400


class TestEfficientFrontierHistoricalEndpoint:
    def test_returns_available_with_sufficient_data(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 60, seed=2))
        provider.set_bars("NVDA", _bars("NVDA", 60, seed=3))

        response = client.post(
            "/api/v1/portfolio-theory/efficient-frontier/historical",
            json={
                "symbols": ["AAPL", "MSFT", "NVDA"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-15",
                "num_points": 5,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"] is not None
        assert len(body["result"]) > 0
        for point in body["result"]:
            assert len(point["weights"]) == 3

    def test_returns_unavailable_when_symbol_has_no_data(self, client, provider):
        provider.mark_unavailable("AAPL")

        response = client.post(
            "/api/v1/portfolio-theory/efficient-frontier/historical",
            json={
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-15",
            },
        )

        assert response.status_code == 200
        assert response.json()["status"] == "UNAVAILABLE"

    def test_existing_raw_array_endpoint_still_works_unchanged(self, client):
        rng = np.random.default_rng(1)
        returns_matrix = [[float(rng.normal(0.001, 0.01)) for _ in range(3)] for _ in range(60)]

        response = client.post(
            "/api/v1/portfolio-theory/efficient-frontier",
            json={"returns_matrix": returns_matrix, "num_points": 5},
        )

        assert response.status_code == 200


class TestPortfolioMetricsHistoricalEndpoint:
    def test_returns_available_with_sufficient_data(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 60, seed=2))

        response = client.post(
            "/api/v1/portfolio-theory/metrics/historical",
            json={
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-15",
                "weights": [0.5, 0.5],
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"] is not None
        assert len(body["result"]["covariance_matrix"]) == 2
        assert len(body["result"]["correlation_matrix"]) == 2

    def test_weights_length_mismatch_returns_unavailable(self, client, provider):
        provider.set_bars("AAPL", _bars("AAPL", 60, seed=1))
        provider.set_bars("MSFT", _bars("MSFT", 60, seed=2))
        provider.set_bars("NVDA", _bars("NVDA", 60, seed=3))

        response = client.post(
            "/api/v1/portfolio-theory/metrics/historical",
            json={
                "symbols": ["AAPL", "MSFT", "NVDA"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-15",
                "weights": [0.5, 0.5],  # only 2 weights for 3 symbols
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["result"] is None

    def test_returns_unavailable_when_symbol_has_no_data(self, client, provider):
        provider.mark_unavailable("AAPL")

        response = client.post(
            "/api/v1/portfolio-theory/metrics/historical",
            json={
                "symbols": ["AAPL", "MSFT"],
                "start_date": "2026-01-01",
                "end_date": "2026-03-15",
                "weights": [0.5, 0.5],
            },
        )

        assert response.status_code == 200
        assert response.json()["status"] == "UNAVAILABLE"

    def test_existing_raw_array_endpoint_still_works_unchanged(self, client):
        rng = np.random.default_rng(1)
        returns_matrix = [[float(rng.normal(0.001, 0.01)) for _ in range(2)] for _ in range(10)]

        response = client.post(
            "/api/v1/portfolio-theory/metrics",
            json={"returns_matrix": returns_matrix, "weights": [0.5, 0.5]},
        )

        assert response.status_code == 200
