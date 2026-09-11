"""
Integration Tests: Strategy Router (Visual Strategy Builder)

Menguji endpoint HTTP end-to-end lewat FastAPI TestClient, dengan JWT
sungguhan (register + login) dan FakeStrategyRepository in-memory --
TANPA memerlukan PostgreSQL sungguhan.

Fokus khusus: membuktikan (bukan berasumsi) bahwa User A tidak pernah
bisa membaca/mengubah/menghapus/backtest strategy milik User B --
persis pola IDOR test yang sama dengan test_portfolio_router.py (P1-4).
"""

import json

import pytest
from fastapi.testclient import TestClient

from app.application.use_cases.backtest_strategy import BacktestStrategyUseCase
from app.application.use_cases.create_strategy import CreateStrategyUseCase
from app.application.use_cases.delete_strategy import DeleteStrategyUseCase
from app.application.use_cases.get_strategy import GetStrategyUseCase, ListStrategiesUseCase
from app.application.use_cases.login_user import LoginUseCase
from app.application.use_cases.register_user import RegisterUserUseCase
from app.application.use_cases.update_strategy import UpdateStrategyUseCase
from app.infrastructure.database.redis_client import get_redis_client
from app.infrastructure.security.jwt_handler import JWTHandler
from app.infrastructure.security.password_hasher import PasswordHasher
from app.main import app
from app.presentation.dependencies.auth_dependencies import get_login_use_case, get_register_use_case
from app.presentation.dependencies.strategy_dependencies import (
    get_backtest_strategy_use_case,
    get_create_strategy_use_case,
    get_delete_strategy_use_case,
    get_get_strategy_use_case,
    get_list_strategies_use_case,
    get_update_strategy_use_case,
)
from tests.fakes.fake_redis_client import FakeRedisClient
from tests.fakes.fake_refresh_token_repository import FakeRefreshTokenRepository
from tests.fakes.fake_strategy_repository import FakeStrategyRepository
from tests.fakes.fake_user_repository import FakeUserRepository

TTL_SECONDS = 604800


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
def client(strategy_repository):
    user_repository = FakeUserRepository()
    refresh_token_repository = FakeRefreshTokenRepository()
    password_hasher = PasswordHasher()
    jwt_handler = JWTHandler()
    redis_client = FakeRedisClient()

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
    app.dependency_overrides[get_update_strategy_use_case] = lambda: UpdateStrategyUseCase(
        strategy_repository
    )
    app.dependency_overrides[get_delete_strategy_use_case] = lambda: DeleteStrategyUseCase(
        strategy_repository
    )
    app.dependency_overrides[get_get_strategy_use_case] = lambda: GetStrategyUseCase(
        strategy_repository
    )
    app.dependency_overrides[get_list_strategies_use_case] = lambda: ListStrategiesUseCase(
        strategy_repository
    )
    app.dependency_overrides[get_backtest_strategy_use_case] = lambda: BacktestStrategyUseCase(
        strategy_repository
    )
    # P1-3: rate limiter di /auth/register & /auth/login membaca Redis
    # langsung lewat get_redis_client -- wajib di-override juga.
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


class TestCreateStrategy:
    def test_authenticated_user_can_create_strategy(self, client):
        token = _register_and_login(client, "user-a@example.com")

        response = client.post(
            "/api/v1/strategies", json=_valid_strategy_payload(), headers=_auth_headers(token)
        )

        assert response.status_code == 201
        body = response.json()
        assert body["name"] == "Golden Cross"
        assert body["condition_count"] == 2

    def test_unauthenticated_request_is_rejected(self, client):
        response = client.post("/api/v1/strategies", json=_valid_strategy_payload())

        assert response.status_code in (401, 403)

    def test_empty_name_returns_422(self, client):
        token = _register_and_login(client, "user-a@example.com")
        payload = _valid_strategy_payload()
        payload["name"] = ""

        response = client.post("/api/v1/strategies", json=payload, headers=_auth_headers(token))

        assert response.status_code == 422

    def test_unknown_indicator_returns_422(self, client):
        token = _register_and_login(client, "user-a@example.com")
        payload = _valid_strategy_payload()
        payload["entry_rule"]["conditions"][0]["left"]["indicator"] = "MACD_NOT_SUPPORTED"

        response = client.post("/api/v1/strategies", json=payload, headers=_auth_headers(token))

        assert response.status_code == 422

    def test_unknown_operator_returns_422(self, client):
        token = _register_and_login(client, "user-a@example.com")
        payload = _valid_strategy_payload()
        payload["entry_rule"]["conditions"][0]["operator"] = "MULTIPLIES_BY"

        response = client.post("/api/v1/strategies", json=payload, headers=_auth_headers(token))

        assert response.status_code == 422

    def test_negative_position_size_returns_422(self, client):
        token = _register_and_login(client, "user-a@example.com")
        payload = _valid_strategy_payload()
        payload["position_sizing"] = {"type": "PERCENT_OF_CAPITAL", "value": -10}

        response = client.post("/api/v1/strategies", json=payload, headers=_auth_headers(token))

        assert response.status_code == 422

    def test_zero_indicator_period_returns_400(self, client):
        token = _register_and_login(client, "user-a@example.com")
        payload = _valid_strategy_payload()
        payload["entry_rule"]["conditions"][0]["left"]["period"] = 0

        response = client.post("/api/v1/strategies", json=payload, headers=_auth_headers(token))

        assert response.status_code == 400

    def test_empty_entry_conditions_returns_400(self, client):
        token = _register_and_login(client, "user-a@example.com")
        payload = _valid_strategy_payload()
        payload["entry_rule"] = {"operator": "AND", "conditions": [], "groups": []}

        response = client.post("/api/v1/strategies", json=payload, headers=_auth_headers(token))

        assert response.status_code == 400

    def test_malformed_payload_returns_422(self, client):
        token = _register_and_login(client, "user-a@example.com")

        response = client.post(
            "/api/v1/strategies", json={"name": "X"}, headers=_auth_headers(token)
        )

        assert response.status_code == 422


class TestListAndGetStrategy:
    def test_list_returns_only_own_strategies(self, client):
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        _create_strategy(client, token_a, name="A1")
        _create_strategy(client, token_b, name="B1")

        response = client.get("/api/v1/strategies", headers=_auth_headers(token_a))

        assert response.status_code == 200
        names = [s["name"] for s in response.json()]
        assert names == ["A1"]

    def test_owner_can_get_own_strategy(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)

        response = client.get(f"/api/v1/strategies/{created['id']}", headers=_auth_headers(token))

        assert response.status_code == 200
        assert response.json()["id"] == created["id"]

    def test_non_owner_cannot_get_strategy(self, client):
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        created = _create_strategy(client, token_a)

        response = client.get(f"/api/v1/strategies/{created['id']}", headers=_auth_headers(token_b))

        assert response.status_code == 403

    def test_get_nonexistent_strategy_returns_404(self, client):
        token = _register_and_login(client, "user-a@example.com")

        response = client.get(
            "/api/v1/strategies/00000000-0000-0000-0000-000000000000",
            headers=_auth_headers(token),
        )

        assert response.status_code == 404


class TestUpdateStrategy:
    def test_owner_can_update_strategy(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        payload = _valid_strategy_payload(name="Updated")

        response = client.put(
            f"/api/v1/strategies/{created['id']}", json=payload, headers=_auth_headers(token)
        )

        assert response.status_code == 200
        assert response.json()["name"] == "Updated"

    def test_non_owner_cannot_update_strategy(self, client):
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        created = _create_strategy(client, token_a)

        response = client.put(
            f"/api/v1/strategies/{created['id']}",
            json=_valid_strategy_payload(name="Hacked"),
            headers=_auth_headers(token_b),
        )

        assert response.status_code == 403


class TestDeleteStrategy:
    def test_owner_can_delete_strategy(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)

        response = client.delete(f"/api/v1/strategies/{created['id']}", headers=_auth_headers(token))

        assert response.status_code == 200

    def test_non_owner_cannot_delete_strategy(self, client):
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        created = _create_strategy(client, token_a)

        response = client.delete(
            f"/api/v1/strategies/{created['id']}", headers=_auth_headers(token_b)
        )

        assert response.status_code == 403

    def test_delete_nonexistent_strategy_returns_404(self, client):
        token = _register_and_login(client, "user-a@example.com")

        response = client.delete(
            "/api/v1/strategies/00000000-0000-0000-0000-000000000000",
            headers=_auth_headers(token),
        )

        assert response.status_code == 404


class TestBacktestStrategy:
    def test_owner_can_backtest_strategy(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={"prices": prices, "initial_capital": 10000.0, "transaction_cost_pct": 0.0},
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        body = response.json()
        for key in (
            "total_return",
            "annualized_return",
            "annualized_volatility",
            "sharpe_ratio",
            "max_drawdown",
            "num_trades",
            "win_rate",
            "equity_curve",
        ):
            assert key in body
        assert len(body["equity_curve"]) == len(prices)

    def test_non_owner_cannot_backtest_strategy(self, client):
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        created = _create_strategy(client, token_a)
        prices = [100.0 + i for i in range(70)]

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={"prices": prices, "initial_capital": 10000.0, "transaction_cost_pct": 0.0},
            headers=_auth_headers(token_b),
        )

        assert response.status_code == 403

    def test_backtest_nonexistent_strategy_returns_404(self, client):
        token = _register_and_login(client, "user-a@example.com")
        prices = [100.0 + i for i in range(70)]

        response = client.post(
            "/api/v1/strategies/00000000-0000-0000-0000-000000000000/backtest",
            json={"prices": prices, "initial_capital": 10000.0, "transaction_cost_pct": 0.0},
            headers=_auth_headers(token),
        )

        assert response.status_code == 404

    def test_backtest_rejects_too_few_price_points(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={"prices": [100.0, 101.0], "initial_capital": 10000.0, "transaction_cost_pct": 0.0},
            headers=_auth_headers(token),
        )

        assert response.status_code == 422

    def test_backtest_rejects_too_many_price_points(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": [100.0 + (i % 5) for i in range(5001)],
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
            },
            headers=_auth_headers(token),
        )

        assert response.status_code == 422

    def test_backtest_response_reuses_existing_backtest_result_schema(self, client):
        """Response strategy backtest HARUS memakai schema/field yang sama dengan /backtest/run."""
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]

        strategy_backtest_response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={"prices": prices, "initial_capital": 10000.0, "transaction_cost_pct": 0.0},
            headers=_auth_headers(token),
        )
        direct_backtest_response = client.post(
            "/api/v1/backtest/run",
            json={
                "prices": prices,
                "short_window": 20,
                "long_window": 50,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
            },
        )

        assert set(strategy_backtest_response.json().keys()) == set(
            direct_backtest_response.json().keys()
        )


class TestBacktestStrategyIncludeTrades:
    """POST /strategies/{id}/backtest -- optional trade-level analytics (include_trades)."""

    def test_omitted_include_trades_matches_explicit_false(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]
        base_payload = {"prices": prices, "initial_capital": 10000.0, "transaction_cost_pct": 0.0}

        omitted = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json=base_payload,
            headers=_auth_headers(token),
        ).json()
        explicit_false = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={**base_payload, "include_trades": False},
            headers=_auth_headers(token),
        ).json()

        assert omitted == explicit_false
        assert omitted["trades"] is None
        assert omitted["trade_stats"] is None

    def test_include_trades_true_exposes_trades_with_indices_not_dates(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "include_trades": True,
            },
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        body = response.json()
        assert body["trades"] is not None
        assert body["trade_stats"] is not None
        if body["trades"]:
            trade = body["trades"][0]
            assert "entry_index" in trade
            assert trade["entry_date"] is None
            assert trade["exit_date"] is None

    def test_non_owner_cannot_backtest_with_include_trades(self, client):
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        created = _create_strategy(client, token_a)
        prices = [100.0 + i * 0.5 for i in range(100)]

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "include_trades": True,
            },
            headers=_auth_headers(token_b),
        )

        assert response.status_code == 403


class TestBacktestStrategyBenchmarkComparison:
    """
    POST /strategies/{id}/backtest -- optional benchmark_prices, reusing
    the SAME BacktestBenchmarkComparisonService/CAPMService already
    shipped for POST /backtest/run (commit 3f3042f). No new formula.
    """

    def test_no_benchmark_leaves_fields_none_and_behavior_unchanged(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={"prices": prices, "initial_capital": 10000.0, "transaction_cost_pct": 0.0},
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        body = response.json()
        assert body["benchmark_return"] is None
        assert body["alpha"] is None
        assert body["beta"] is None

    def test_benchmark_prices_supplied_populates_comparison(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]
        benchmark_prices = [50.0 + i * 0.2 for i in range(100)]

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "benchmark_prices": benchmark_prices,
                "risk_free_rate": 0.02,
            },
            headers=_auth_headers(token),
        )

        assert response.status_code == 200
        body = response.json()
        assert body["benchmark_return"] is not None
        assert body["alpha"] is not None
        assert body["beta"] is not None

    def test_benchmark_length_mismatch_rejected(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]
        mismatched_benchmark = [50.0 + i * 0.2 for i in range(80)]

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "benchmark_prices": mismatched_benchmark,
            },
            headers=_auth_headers(token),
        )

        assert response.status_code == 400

    def test_benchmark_too_few_points_rejected_at_schema_layer(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "benchmark_prices": [100.0, 101.0],
            },
            headers=_auth_headers(token),
        )

        assert response.status_code == 422

    def test_benchmark_too_many_points_rejected_at_schema_layer(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + (i % 5) for i in range(5001)]

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "benchmark_prices": prices,
            },
            headers=_auth_headers(token),
        )

        assert response.status_code == 422

    def test_benchmark_rejects_non_finite_values(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]
        benchmark_with_infinity = [100.0] * 99 + [float("inf")]
        raw_body = json.dumps(
            {
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "benchmark_prices": benchmark_with_infinity,
            },
            allow_nan=True,
        ).encode()

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            content=raw_body,
            headers={**_auth_headers(token), "Content-Type": "application/json"},
        )

        assert response.status_code == 422

    def test_benchmark_does_not_alter_existing_backtest_metrics(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]
        benchmark_prices = [50.0 + i * 0.2 for i in range(100)]

        without_benchmark = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={"prices": prices, "initial_capital": 10000.0, "transaction_cost_pct": 0.0},
            headers=_auth_headers(token),
        ).json()
        with_benchmark = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "benchmark_prices": benchmark_prices,
            },
            headers=_auth_headers(token),
        ).json()

        for key in (
            "total_return",
            "annualized_return",
            "annualized_volatility",
            "sharpe_ratio",
            "max_drawdown",
            "num_trades",
            "win_rate",
            "equity_curve",
        ):
            assert with_benchmark[key] == without_benchmark[key]

    def test_non_owner_cannot_backtest_with_benchmark(self, client):
        """Ownership enforcement unchanged when benchmark_prices is supplied."""
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        created = _create_strategy(client, token_a)
        prices = [100.0 + i * 0.5 for i in range(100)]
        benchmark_prices = [50.0 + i * 0.2 for i in range(100)]

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "benchmark_prices": benchmark_prices,
            },
            headers=_auth_headers(token_b),
        )

        assert response.status_code == 403

    def test_response_schema_matches_run_backtest_endpoint_with_benchmark(self, client):
        """Field parity with POST /backtest/run must hold with benchmark fields too."""
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]
        benchmark_prices = [50.0 + i * 0.2 for i in range(100)]

        strategy_backtest_response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "benchmark_prices": benchmark_prices,
            },
            headers=_auth_headers(token),
        )
        direct_backtest_response = client.post(
            "/api/v1/backtest/run",
            json={
                "prices": prices,
                "short_window": 20,
                "long_window": 50,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "benchmark_prices": benchmark_prices,
            },
        )

        assert set(strategy_backtest_response.json().keys()) == set(
            direct_backtest_response.json().keys()
        )
        assert strategy_backtest_response.json()["alpha"] is not None
        assert direct_backtest_response.json()["alpha"] is not None


class TestBacktestStrategySlippage:
    """POST /strategies/{id}/backtest -- optional slippage_pct, reusing BacktestingService."""

    def test_default_slippage_omitted_matches_explicit_zero(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]

        omitted = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={"prices": prices, "initial_capital": 10000.0, "transaction_cost_pct": 0.0},
            headers=_auth_headers(token),
        ).json()
        explicit_zero = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "slippage_pct": 0.0,
            },
            headers=_auth_headers(token),
        ).json()

        assert omitted == explicit_zero

    def test_slippage_reduces_return_for_a_trading_strategy(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        # Oscillating prices to force multiple SMA crossovers (trades).
        prices = [100 + 10 * ((-1) ** (i // 5)) + i * 0.1 for i in range(150)]

        no_slippage = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={"prices": prices, "initial_capital": 10000.0, "transaction_cost_pct": 0.0},
            headers=_auth_headers(token),
        ).json()
        with_slippage = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "slippage_pct": 0.01,
            },
            headers=_auth_headers(token),
        ).json()

        if no_slippage["num_trades"] > 0:
            assert with_slippage["total_return"] <= no_slippage["total_return"]
        assert with_slippage["num_trades"] == no_slippage["num_trades"]

    def test_negative_slippage_rejected(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "slippage_pct": -0.01,
            },
            headers=_auth_headers(token),
        )

        assert response.status_code == 422

    def test_slippage_of_one_or_more_rejected(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "slippage_pct": 1.0,
            },
            headers=_auth_headers(token),
        )

        assert response.status_code == 422

    def test_nan_slippage_rejected(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]
        raw_body = json.dumps(
            {
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "slippage_pct": float("nan"),
            },
            allow_nan=True,
        ).encode()

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            content=raw_body,
            headers={**_auth_headers(token), "Content-Type": "application/json"},
        )

        assert response.status_code == 422

    def test_infinite_slippage_rejected(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]
        raw_body = json.dumps(
            {
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "slippage_pct": float("inf"),
            },
            allow_nan=True,
        ).encode()

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            content=raw_body,
            headers={**_auth_headers(token), "Content-Type": "application/json"},
        )

        assert response.status_code == 422

    def test_non_owner_cannot_backtest_with_slippage(self, client):
        token_a = _register_and_login(client, "user-a@example.com")
        token_b = _register_and_login(client, "user-b@example.com")
        created = _create_strategy(client, token_a)
        prices = [100.0 + i * 0.5 for i in range(100)]

        response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "slippage_pct": 0.01,
            },
            headers=_auth_headers(token_b),
        )

        assert response.status_code == 403

    def test_slippage_response_matches_run_backtest_endpoint(self, client):
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100.0 + i * 0.5 for i in range(100)]

        strategy_response = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "slippage_pct": 0.01,
            },
            headers=_auth_headers(token),
        )
        direct_response = client.post(
            "/api/v1/backtest/run",
            json={
                "prices": prices,
                "short_window": 20,
                "long_window": 50,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "slippage_pct": 0.01,
            },
        )

        assert strategy_response.status_code == 200
        assert direct_response.status_code == 200
        assert set(strategy_response.json().keys()) == set(direct_response.json().keys())

    def test_slippage_does_not_change_benchmark_return_but_changes_alpha_beta(self, client):
        """
        benchmark_return is derived purely from benchmark_prices (unaffected
        by strategy slippage); alpha/beta derive from the strategy's
        slippage-adjusted equity curve, so they SHOULD change.
        """
        token = _register_and_login(client, "user-a@example.com")
        created = _create_strategy(client, token)
        prices = [100 + 10 * ((-1) ** (i // 5)) + i * 0.1 for i in range(150)]
        benchmark_prices = [50.0 + i * 0.2 for i in range(150)]

        no_slippage = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "benchmark_prices": benchmark_prices,
            },
            headers=_auth_headers(token),
        ).json()
        with_slippage = client.post(
            f"/api/v1/strategies/{created['id']}/backtest",
            json={
                "prices": prices,
                "initial_capital": 10000.0,
                "transaction_cost_pct": 0.0,
                "benchmark_prices": benchmark_prices,
                "slippage_pct": 0.02,
            },
            headers=_auth_headers(token),
        ).json()

        assert with_slippage["benchmark_return"] == pytest.approx(no_slippage["benchmark_return"])
        if no_slippage["num_trades"] > 0:
            assert with_slippage["alpha"] != pytest.approx(no_slippage["alpha"])
