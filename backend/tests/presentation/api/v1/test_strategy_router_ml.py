"""
Integration Tests: Strategy Router -- ML_SIGNAL/ML_PROBABILITY operand validation

Menguji endpoint HTTP end-to-end (POST /strategies) memakai payload
dengan operand ML -- fokus khusus pada validasi 400 untuk konfigurasi
ML yang tidak masuk akal (operator salah pasangan, model_name tidak
valid, threshold di luar [0,1]) DAN memastikan payload ML yang valid
tetap diterima (201), TANPA menyentuh ML Signal Engine sungguhan sama
sekali (endpoint create-strategy murni menyimpan struktur data).
"""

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


def _ml_signal_condition(model_name=None):
    return {
        "left": {"type": "ML_SIGNAL", "model_name": model_name},
        "operator": "EQUAL",
        "right": {"type": "ML_SIGNAL_LITERAL", "ml_signal_literal": "BUY"},
    }


def _ml_probability_condition(threshold=0.65, operator="GREATER_THAN"):
    return {
        "left": {"type": "ML_PROBABILITY"},
        "operator": operator,
        "right": {"type": "CONSTANT", "constant_value": threshold},
    }


def _payload_with_condition(condition, name="ML Strategy"):
    return {
        "name": name,
        "description": "",
        "symbol": "AAPL",
        "timeframe": "1D",
        "entry_rule": {"operator": "AND", "conditions": [condition], "groups": []},
        "exit_rule": {
            "operator": "AND",
            "conditions": [
                {
                    "left": {"type": "PRICE_FIELD", "price_field": "CLOSE"},
                    "operator": "LESS_THAN",
                    "right": {"type": "CONSTANT", "constant_value": 0.0},
                }
            ],
            "groups": [],
        },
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


class TestCreateStrategyRequiresAuthentication:
    def test_unauthenticated_request_rejected(self, client):
        response = client.post(
            "/api/v1/strategies", json=_payload_with_condition(_ml_probability_condition())
        )
        assert response.status_code in (401, 403)


class TestValidMLConditions:
    def test_ml_probability_condition_is_accepted(self, client):
        token = _register_and_login(client, "user-a@example.com")
        response = client.post(
            "/api/v1/strategies",
            json=_payload_with_condition(_ml_probability_condition(0.65)),
            headers=_auth_headers(token),
        )
        assert response.status_code == 201

    def test_ml_signal_condition_is_accepted(self, client):
        token = _register_and_login(client, "user-a@example.com")
        response = client.post(
            "/api/v1/strategies",
            json=_payload_with_condition(_ml_signal_condition()),
            headers=_auth_headers(token),
        )
        assert response.status_code == 201

    def test_ml_condition_with_explicit_model_name_is_accepted(self, client):
        token = _register_and_login(client, "user-a@example.com")
        response = client.post(
            "/api/v1/strategies",
            json=_payload_with_condition(_ml_probability_condition(0.65)) | {
                "entry_rule": {
                    "operator": "AND",
                    "conditions": [
                        {
                            "left": {"type": "ML_PROBABILITY", "model_name": "xgboost_signal_v1"},
                            "operator": "GREATER_THAN",
                            "right": {"type": "CONSTANT", "constant_value": 0.65},
                        }
                    ],
                    "groups": [],
                }
            },
            headers=_auth_headers(token),
        )
        assert response.status_code == 201

    def test_existing_non_ml_strategy_endpoints_unchanged(self, client):
        """Regression: the original non-ML strategy shape must still work exactly as before."""
        token = _register_and_login(client, "user-a@example.com")
        response = client.post(
            "/api/v1/strategies",
            json={
                "name": "Golden Cross",
                "description": "",
                "symbol": "AAPL",
                "timeframe": "1D",
                "entry_rule": {
                    "operator": "AND",
                    "conditions": [
                        {
                            "left": {"type": "INDICATOR", "indicator": "SMA", "period": 20},
                            "operator": "GREATER_THAN",
                            "right": {"type": "INDICATOR", "indicator": "SMA", "period": 50},
                        }
                    ],
                    "groups": [],
                },
                "exit_rule": {
                    "operator": "AND",
                    "conditions": [
                        {
                            "left": {"type": "INDICATOR", "indicator": "SMA", "period": 50},
                            "operator": "GREATER_THAN",
                            "right": {"type": "INDICATOR", "indicator": "SMA", "period": 20},
                        }
                    ],
                    "groups": [],
                },
                "position_sizing": {"type": "PERCENT_OF_CAPITAL", "value": 10},
            },
            headers=_auth_headers(token),
        )
        assert response.status_code == 201


class TestInvalidMLConditions:
    def test_ml_probability_threshold_above_one_rejected(self, client):
        token = _register_and_login(client, "user-a@example.com")
        response = client.post(
            "/api/v1/strategies",
            json=_payload_with_condition(_ml_probability_condition(1.5)),
            headers=_auth_headers(token),
        )
        assert response.status_code == 400

    def test_ml_probability_with_equal_operator_rejected(self, client):
        token = _register_and_login(client, "user-a@example.com")
        response = client.post(
            "/api/v1/strategies",
            json=_payload_with_condition(_ml_probability_condition(0.5, operator="EQUAL")),
            headers=_auth_headers(token),
        )
        assert response.status_code == 400

    def test_ml_signal_literal_missing_value_rejected_at_schema_layer(self, client):
        token = _register_and_login(client, "user-a@example.com")
        response = client.post(
            "/api/v1/strategies",
            json=_payload_with_condition(
                {
                    "left": {"type": "ML_SIGNAL"},
                    "operator": "EQUAL",
                    "right": {"type": "ML_SIGNAL_LITERAL"},
                }
            ),
            headers=_auth_headers(token),
        )
        assert response.status_code == 400

    def test_invalid_ml_signal_literal_value_rejected_at_schema_layer(self, client):
        """'MAYBE' is not a valid MLSignalType enum member -- must be rejected before reaching the domain."""
        token = _register_and_login(client, "user-a@example.com")
        response = client.post(
            "/api/v1/strategies",
            json=_payload_with_condition(
                {
                    "left": {"type": "ML_SIGNAL"},
                    "operator": "EQUAL",
                    "right": {"type": "ML_SIGNAL_LITERAL", "ml_signal_literal": "MAYBE"},
                }
            ),
            headers=_auth_headers(token),
        )
        assert response.status_code == 422

    def test_malformed_model_name_rejected(self, client):
        token = _register_and_login(client, "user-a@example.com")
        response = client.post(
            "/api/v1/strategies",
            json=_payload_with_condition(
                {
                    "left": {"type": "ML_SIGNAL", "model_name": "'; DROP TABLE strategies;--"},
                    "operator": "EQUAL",
                    "right": {"type": "ML_SIGNAL_LITERAL", "ml_signal_literal": "BUY"},
                }
            ),
            headers=_auth_headers(token),
        )
        assert response.status_code == 400

    def test_nan_probability_threshold_rejected_at_schema_layer(self, client):
        import json

        token = _register_and_login(client, "user-a@example.com")
        payload = _payload_with_condition(
            {
                "left": {"type": "ML_PROBABILITY"},
                "operator": "GREATER_THAN",
                "right": {"type": "CONSTANT", "constant_value": float("nan")},
            }
        )
        body = json.dumps(payload, allow_nan=True)
        response = client.post(
            "/api/v1/strategies",
            content=body,
            headers={**_auth_headers(token), "Content-Type": "application/json"},
        )
        assert response.status_code == 422

    def test_mismatched_model_names_across_entry_and_exit_rejected(self, client):
        token = _register_and_login(client, "user-a@example.com")
        payload = _payload_with_condition(_ml_probability_condition(0.65))
        payload["entry_rule"] = {
            "operator": "AND",
            "conditions": [
                {
                    "left": {"type": "ML_PROBABILITY", "model_name": "model_a"},
                    "operator": "GREATER_THAN",
                    "right": {"type": "CONSTANT", "constant_value": 0.65},
                }
            ],
            "groups": [],
        }
        payload["exit_rule"] = {
            "operator": "AND",
            "conditions": [
                {
                    "left": {"type": "ML_PROBABILITY", "model_name": "model_b"},
                    "operator": "LESS_THAN",
                    "right": {"type": "CONSTANT", "constant_value": 0.3},
                }
            ],
            "groups": [],
        }
        response = client.post(
            "/api/v1/strategies", json=payload, headers=_auth_headers(token)
        )
        assert response.status_code == 400
