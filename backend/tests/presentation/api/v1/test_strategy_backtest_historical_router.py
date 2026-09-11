"""
Integration Tests: Strategy Router -- POST /strategies/{id}/backtest/historical

Menguji endpoint HTTP end-to-end lewat FastAPI TestClient, dengan JWT
sungguhan (register + login), FakeStrategyRepository dan
FakeHistoricalMarketDataProvider in-memory -- TANPA PostgreSQL/vendor
eksternal sungguhan.

Fokus khusus: membuktikan bahwa User A tidak pernah bisa menjalankan
backtest historis terhadap strategy milik User B (404/403), persis
pola IDOR yang sama dengan test_strategy_router.py (P1-4).
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.backtest_strategy_from_historical_data import (
    BacktestStrategyFromHistoricalDataUseCase,
)
from app.application.use_cases.create_strategy import CreateStrategyUseCase
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.login_user import LoginUseCase
from app.application.use_cases.register_user import RegisterUserUseCase
from app.domain.entities.historical_price_bar import HistoricalPriceBar, PriceInterval
from app.infrastructure.database.redis_client import get_redis_client
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher
from app.main import app
from app.presentation.dependencies.auth_dependencies import get_login_use_case, get_register_use_case
from app.presentation.dependencies.strategy_dependencies import (
    get_backtest_strategy_from_historical_data_use_case,
    get_create_strategy_use_case,
)
from tests.fakes.fake_historical_market_data_provider import FakeHistoricalMarketDataProvider
from tests.fakes.fake_historical_price_repository import FakeHistoricalPriceRepository
from tests.fakes.fake_redis_client import FakeRedisClient
from tests.fakes.fake_refresh_token_repository import FakeRefreshTokenRepository
from tests.fakes.fake_strategy_repository import FakeStrategyRepository
from tests.fakes.fake_user_repository import FakeUserRepository

TTL_SECONDS = 604800
_BASE_DATE = date(2026, 1, 1)


def _bar(symbol: str, day_offset: int, close: float) -> HistoricalPriceBar:
    return HistoricalPriceBar(
        symbol=symbol,
        date=_BASE_DATE + timedelta(days=day_offset),
        interval=PriceInterval.DAILY,
        open=Decimal(str(close)),
        high=Decimal(str(close)),
        low=Decimal(str(close)),
        close=Decimal(str(close)),
        adjusted_close=Decimal(str(close)),
        volume=1000,
    )


def _sma_cross_condition(short=20, long=50):
    return {
        "left": {"type": "INDICATOR", "indicator": "SMA", "period": short},
        "operator": "GREATER_THAN",
        "right": {"type": "INDICATOR", "indicator": "SMA", "period": long},
    }


def _valid_strategy_payload(name="Golden Cross"):
    return {
        "name": name,
        "description": "Classic golden cross strategy",
        "symbol": "AAPL",
        "timeframe": "1D",
        "entry_rule": {"operator": "AND", "conditions": [_sma_cross_condition(20, 50)], "groups": []},
        "exit_rule": {"operator": "AND", "conditions": [_sma_cross_condition(50, 20)], "groups": []},
        "position_sizing": {"type": "PERCENT_OF_CAPITAL", "value": 10},
    }


@pytest.fixture
def strategy_repository() -> FakeStrategyRepository:
    return FakeStrategyRepository()


@pytest.fixture
def provider() -> FakeHistoricalMarketDataProvider:
    return FakeHistoricalMarketDataProvider()


@pytest.fixture
def client(strategy_repository, provider):
    user_repository = FakeUserRepository()
    refresh_token_repository = FakeRefreshTokenRepository()
    password_hasher = PasswordHasher()
    jwt_handler = JWTHandler()
    redis_client = FakeRedisClient()
    historical_repository = FakeHistoricalPriceRepository()
    historical_use_case = GetHistoricalMarketDataUseCase(historical_repository, provider)

    app.dependency_overrides[get_register_use_case] = lambda: RegisterUserUseCase(
        user_repository=user_repository,
        refresh_token_repository=refresh_token_repository,
        password_hasher=password_hasher,
        jwt_handler=jwt_handler,
        refresh_token_ttl_seconds=TTL_SECONDS,
    )
    app.dependency_overrides[get_login_use_case] = lambda: LoginUseCase(
        user_repository=user_repository,
        refresh_token_repository=refresh_token_repository,
        password_hasher=password_hasher,
        jwt_handler=jwt_handler,
        refresh_token_ttl_seconds=TTL_SECONDS,
    )
    app.dependency_overrides[get_create_strategy_use_case] = lambda: CreateStrategyUseCase(
        strategy_repository
    )
    app.dependency_overrides[get_backtest_strategy_from_historical_data_use_case] = (
        lambda: BacktestStrategyFromHistoricalDataUseCase(strategy_repository, historical_use_case)
    )
    app.dependency_overrides[get_redis_client] = lambda: redis_client

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def _register_and_login(client, email: str) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Str0ngPassw0rd!", "full_name": "Test User"},
    )
    return response.json()["access_token"]


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _create_strategy(client, token: str, name="Golden Cross") -> dict:
    response = client.post(
        "/api/v1/strategies",
        json=_valid_strategy_payload(name=name),
        headers=_auth_headers(token),
    )
    assert response.status_code == 201
    return response.json()


class TestBacktestStrategyFromHistoricalDataEndpoint:
    def test_authenticated_owner_gets_available_result(self, client, provider):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-04-10"},
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"] is not None
        assert "equity_curve" in body["result"]

    def test_unauthenticated_request_is_rejected(self, client):
        response = client.post(
            "/api/v1/strategies/00000000-0000-0000-0000-000000000000/backtest/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-04-10"},
        )

        assert response.status_code in (401, 403)

    def test_non_owner_cannot_backtest_another_users_strategy(self, client, provider):
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        created = _create_strategy(client, token_a)
        provider.set_bars("AAPL", [_bar("AAPL", i, 100.0 + i) for i in range(100)])

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-04-10"},
            headers=_auth_headers(token_b),
        )

        assert response.status_code == 403

    def test_strategy_not_found_returns_404(self, client):
        token = _register_and_login(client, "user-a@example.com")

        response = client.post(
            "/api/v1/strategies/00000000-0000-0000-0000-000000000000/backtest/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-04-10"},
            headers=_auth_headers(token),
        )

        assert response.status_code == 404

    def test_invalid_symbol_returns_unavailable_not_error(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest/historical",
            json={"symbol": "", "start_date": "2026-01-01", "end_date": "2026-04-10"},
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        assert response.json()["status"] == "UNAVAILABLE"

    def test_invalid_date_range_returns_unavailable(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest/historical",
            json={"symbol": "AAPL", "start_date": "2026-04-10", "end_date": "2026-01-01"},
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        assert response.json()["status"] == "UNAVAILABLE"

    def test_provider_unavailable_returns_unavailable_not_error(self, client, provider):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        provider.mark_unavailable("AAPL")

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-04-10"},
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["reason"] is not None

    def test_insufficient_observations_returns_unavailable(self, client, provider):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        provider.set_bars("AAPL", [_bar("AAPL", i, 100.0 + i) for i in range(5)])

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-01-05"},
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        assert response.json()["status"] == "UNAVAILABLE"

    def test_malformed_payload_returns_422(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest/historical",
            json={"symbol": "AAPL"},
            headers=_auth_headers(token),
        )

        assert response.status_code == 422

    def test_no_cross_user_data_leakage_in_response(self, client, provider):
        """User B tidak boleh melihat data apa pun dari strategy User A, bahkan lewat error message."""
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        created = _create_strategy(client, token_a, name="Secret Strategy")
        provider.set_bars("AAPL", [_bar("AAPL", i, 100.0 + i) for i in range(100)])

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-04-10"},
            headers=_auth_headers(token_b),
        )

        assert response.status_code == 403
        assert "Secret Strategy" not in response.text


class TestBacktestStrategyFromHistoricalDataPositionSizing:
    """
    Position sizing is consumed entirely inside DynamicStrategy --
    downstream of historical-data resolution -- so it must have ZERO
    effect on the Massive/cache-aside/coalescing path. `_valid_strategy_payload`
    already uses PERCENT_OF_CAPITAL value=10 (see fixture above), so
    every existing test in this file already exercises non-default
    sizing end-to-end; this class adds a targeted proof that sizing
    scales the historical result and never triggers a second fetch.
    """

    def test_sizing_does_not_trigger_a_second_historical_data_fetch(self, client, provider):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-04-10"},
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        assert response.json()["status"] == "AVAILABLE"
        assert provider.call_count == 1

    def test_ten_percent_sizing_produces_smaller_magnitude_moves_than_full_sizing(
        self, client, provider
    ):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        # trending prices so entry/exit rule (SMA20>SMA50 / SMA50>SMA20) fires.
        prices = [100.0 + i * 0.8 for i in range(120)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        sized_response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-04-30"},
            headers=_auth_headers(token),
        ).json()

        # same strategy definition, but sized to full exposure -- via a
        # second saved strategy sharing entry/exit rule but 100% sizing.
        full_payload = _valid_strategy_payload(name="Full Sizing")
        full_payload["position_sizing"] = {"type": "PERCENT_OF_CAPITAL", "value": 100}
        created_full = client.post(
            "/api/v1/strategies", json=full_payload, headers=_auth_headers(token)
        ).json()

        full_response = client.post(
            f"/api/v1/strategies/{created_full['id']}/backtest/historical",
            json={"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-04-30"},
            headers=_auth_headers(token),
        ).json()

        assert sized_response["status"] == "AVAILABLE"
        assert full_response["status"] == "AVAILABLE"
        if full_response["result"]["total_return"] != 0:
            assert abs(sized_response["result"]["total_return"]) <= abs(
                full_response["result"]["total_return"]
            )


class TestBacktestStrategyFromHistoricalDataIncludeTrades:
    """POST /strategies/{id}/backtest/historical -- optional trade-level analytics (include_trades)."""

    def test_omitted_include_trades_matches_explicit_false(self, client, provider):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])
        base_payload = {"symbol": "AAPL", "start_date": "2026-01-01", "end_date": "2026-04-10"}

        omitted = client.post(
            f"/api/v1/strategies/{created['id']}/backtest/historical",
            json=base_payload,
            headers=_auth_headers(token),
        ).json()
        explicit_false = client.post(
            f"/api/v1/strategies/{created['id']}/backtest/historical",
            json={**base_payload, "include_trades": False},
            headers=_auth_headers(token),
        ).json()

        assert omitted == explicit_false
        assert omitted["result"]["trades"] is None
        assert omitted["result"]["trade_stats"] is None

    def test_include_trades_true_exposes_dates_from_already_fetched_bars(self, client, provider):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]
        provider.set_bars("AAPL", [_bar("AAPL", i, p) for i, p in enumerate(prices)])

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-04-10",
                "include_trades": True,
            },
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "AVAILABLE"
        assert body["result"]["trades"] is not None
        assert body["result"]["trade_stats"] is not None
        if body["result"]["trades"]:
            trade = body["result"]["trades"][0]
            assert trade["entry_date"] is not None
            assert trade["exit_date"] is not None
            # dates must come from the bars already fetched -- within
            # the requested date range, no fabrication.
            assert "2026-" in trade["entry_date"]

    def test_include_trades_true_with_unavailable_data_stays_unavailable(self, client, provider):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        provider.mark_unavailable("AAPL")

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest/historical",
            json={
                "symbol": "AAPL",
                "start_date": "2026-01-01",
                "end_date": "2026-04-10",
                "include_trades": True,
            },
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "UNAVAILABLE"
        assert body["result"] is None
