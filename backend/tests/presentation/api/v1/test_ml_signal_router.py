"""
Integration Tests: ML Signal Engine Router -- POST /ml/train, POST /ml/signal

Menguji endpoint HTTP end-to-end lewat FastAPI TestClient. Endpoint ini
SENGAJA tidak memerlukan JWT -- pola yang SAMA dengan endpoint quant
stateless lain yang sudah ada (POST /backtest/run, POST /ml/predict-direction,
POST /portfolio-theory/optimize, dst): tidak menyimpan/mengakses data
milik user manapun, hanya menerima array harga + symbol dan
mengembalikan hasil komputasi murni. Model disimpan per-symbol (bukan
per-user) di InMemoryMLModelRepository, jadi "no cross-user access" di
sini diverifikasi sebagai "no cross-SYMBOL leakage" (lihat
test_signal_for_one_symbol_does_not_use_another_symbols_model).
"""

import json

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.infrastructure.database.redis_client import get_redis_client
from app.infrastructure.ml.in_memory_ml_model_repository import InMemoryMLModelRepository
from app.main import app
from app.presentation.dependencies.ml_dependencies import (
    get_generate_ml_signal_use_case,
    get_list_ml_models_use_case,
    get_ml_model_detail_use_case,
    get_train_ml_model_use_case,
)
from app.application.use_cases.generate_ml_signal import GenerateMLSignalUseCase
from app.application.use_cases.get_ml_model_detail import GetMLModelDetailUseCase
from app.application.use_cases.list_ml_models import ListMLModelsUseCase
from app.application.use_cases.train_ml_model import TrainMLModelUseCase
from tests.fakes.fake_redis_client import FakeRedisClient


def _post_raw_json(client, url: str, payload: dict):
    """
    Sends a payload containing non-standard JSON tokens (NaN/Infinity)
    that httpx's own `json=` encoder refuses to serialize client-side
    (`allow_nan=False` by default) -- bypasses that client-side guard
    with a hand-built body so the test actually exercises the SERVER's
    defense (pydantic `allow_inf_nan=False`), not httpx's.
    """
    body = json.dumps(payload, allow_nan=True)
    return client.post(url, content=body, headers={"Content-Type": "application/json"})


def _deterministic_prices(n=250, seed=3) -> list[float]:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(max(prices[-1] + rng.normal(0.05, 1.5), 1.0))
    return prices


@pytest.fixture
def repository() -> InMemoryMLModelRepository:
    return InMemoryMLModelRepository()


@pytest.fixture
def client(repository):
    app.dependency_overrides[get_train_ml_model_use_case] = lambda: TrainMLModelUseCase(repository)
    app.dependency_overrides[get_generate_ml_signal_use_case] = lambda: GenerateMLSignalUseCase(
        repository
    )
    app.dependency_overrides[get_list_ml_models_use_case] = lambda: ListMLModelsUseCase(
        repository
    )
    app.dependency_overrides[get_ml_model_detail_use_case] = lambda: GetMLModelDetailUseCase(
        repository
    )
    app.dependency_overrides[get_redis_client] = lambda: FakeRedisClient()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


class TestTrainEndpoint:
    def test_train_with_valid_dataset_returns_metrics(self, client):
        response = client.post(
            "/api/v1/ml/train",
            json={"symbol": "AAPL", "prices": _deterministic_prices()},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["symbol"] == "AAPL"
        assert 0.0 <= body["accuracy"] <= 1.0
        assert body["model_name"] == "xgboost_signal_v1"

    def test_train_requires_no_authentication(self, client):
        """Stateless quant endpoint (like /backtest/run) -- accessible without a JWT header."""
        response = client.post(
            "/api/v1/ml/train",
            json={"symbol": "AAPL", "prices": _deterministic_prices()},
        )
        assert response.status_code != 401
        assert response.status_code != 403

    def test_train_rejects_dataset_below_minimum_length(self, client):
        response = client.post(
            "/api/v1/ml/train",
            json={"symbol": "AAPL", "prices": [100.0] * 50},
        )
        assert response.status_code == 422

    def test_train_rejects_constant_price_series(self, client):
        response = client.post(
            "/api/v1/ml/train",
            json={"symbol": "AAPL", "prices": [100.0] * 200},
        )
        assert response.status_code == 422

    def test_train_rejects_malformed_payload(self, client):
        response = client.post("/api/v1/ml/train", json={"symbol": "AAPL"})
        assert response.status_code == 422

    def test_train_rejects_nan_in_prices_at_schema_layer(self, client):
        """json.loads() accepts the non-standard `NaN` token by default -- must not bypass validation."""
        prices = _deterministic_prices()
        prices[10] = float("nan")
        response = _post_raw_json(client, "/api/v1/ml/train", {"symbol": "AAPL", "prices": prices})
        assert response.status_code == 422

    def test_train_rejects_infinity_in_prices_at_schema_layer(self, client):
        prices = _deterministic_prices()
        prices[10] = float("inf")
        response = _post_raw_json(client, "/api/v1/ml/train", {"symbol": "AAPL", "prices": prices})
        assert response.status_code == 422

    def test_train_rejects_oversized_price_array(self, client):
        response = client.post(
            "/api/v1/ml/train", json={"symbol": "AAPL", "prices": [100.0] * 5001}
        )
        assert response.status_code == 422


class TestSignalEndpoint:
    def test_signal_without_prior_training_returns_404(self, client):
        response = client.post(
            "/api/v1/ml/signal",
            json={"symbol": "NEVER_TRAINED", "prices": _deterministic_prices()},
        )
        assert response.status_code == 404

    def test_signal_after_training_returns_valid_signal(self, client):
        prices = _deterministic_prices()
        client.post("/api/v1/ml/train", json={"symbol": "AAPL", "prices": prices})

        response = client.post("/api/v1/ml/signal", json={"symbol": "AAPL", "prices": prices})

        assert response.status_code == 200
        body = response.json()
        assert body["signal"] in ("BUY", "HOLD", "SELL")
        assert 0.0 <= body["probability"] <= 1.0
        assert body["symbol"] == "AAPL"
        assert body["model_name"] == "xgboost_signal_v1"

    def test_signal_for_one_symbol_does_not_use_another_symbols_model(self, client):
        prices = _deterministic_prices()
        client.post("/api/v1/ml/train", json={"symbol": "AAPL", "prices": prices})

        response = client.post("/api/v1/ml/signal", json={"symbol": "MSFT", "prices": prices})

        assert response.status_code == 404

    def test_signal_rejects_dataset_below_minimum_length(self, client):
        response = client.post(
            "/api/v1/ml/signal", json={"symbol": "AAPL", "prices": [100.0] * 10}
        )
        assert response.status_code == 422

    def test_signal_rejects_nan_in_prices_at_schema_layer(self, client):
        prices = _deterministic_prices()
        prices[10] = float("nan")
        response = _post_raw_json(client, "/api/v1/ml/signal", {"symbol": "AAPL", "prices": prices})
        assert response.status_code == 422

    def test_signal_rejects_infinity_in_prices_at_schema_layer(self, client):
        prices = _deterministic_prices()
        prices[10] = float("-inf")
        response = _post_raw_json(client, "/api/v1/ml/signal", {"symbol": "AAPL", "prices": prices})
        assert response.status_code == 422

    def test_no_arbitrary_code_execution_via_symbol_field(self, client):
        """Symbol is a plain string field -- never interpreted/evaluated, just stored/echoed."""
        suspicious_symbol = "eval('1+1')"
        response = client.post(
            "/api/v1/ml/train",
            json={"symbol": suspicious_symbol, "prices": _deterministic_prices()},
        )
        assert response.status_code == 200
        assert response.json()["symbol"] == suspicious_symbol


class TestListModelsEndpoint:
    def test_returns_empty_list_when_no_models_trained(self, client):
        response = client.get("/api/v1/ml/models")
        assert response.status_code == 200
        assert response.json() == []

    def test_returns_trained_model_after_training(self, client):
        client.post(
            "/api/v1/ml/train",
            json={"symbol": "AAPL", "prices": _deterministic_prices()},
        )

        response = client.get("/api/v1/ml/models")

        assert response.status_code == 200
        body = response.json()
        assert len(body) == 1
        assert body[0]["symbol"] == "AAPL"
        assert body[0]["model_name"] == "xgboost_signal_v1"
        assert "trained_at" in body[0]

    def test_requires_no_authentication(self, client):
        """Model registry is global/shared, not user-owned -- matches /ml/train, /ml/signal."""
        response = client.get("/api/v1/ml/models")
        assert response.status_code != 401
        assert response.status_code != 403

    def test_filters_by_symbol_query_param(self, client):
        client.post(
            "/api/v1/ml/train", json={"symbol": "AAPL", "prices": _deterministic_prices(seed=1)}
        )
        client.post(
            "/api/v1/ml/train", json={"symbol": "MSFT", "prices": _deterministic_prices(seed=2)}
        )

        response = client.get("/api/v1/ml/models", params={"symbol": "AAPL"})

        assert response.status_code == 200
        body = response.json()
        assert len(body) == 1
        assert body[0]["symbol"] == "AAPL"

    def test_symbol_filter_with_no_matches_returns_empty_list(self, client):
        client.post(
            "/api/v1/ml/train", json={"symbol": "AAPL", "prices": _deterministic_prices()}
        )

        response = client.get("/api/v1/ml/models", params={"symbol": "UNKNOWN"})

        assert response.status_code == 200
        assert response.json() == []

    def test_response_never_exposes_model_internals(self, client):
        """Only safe metadata fields -- no fitted_model/feature_columns/pickled data of any kind."""
        client.post(
            "/api/v1/ml/train", json={"symbol": "AAPL", "prices": _deterministic_prices()}
        )

        response = client.get("/api/v1/ml/models")

        body = response.json()[0]
        assert set(body.keys()) == {"symbol", "model_name", "model_version", "trained_at"}

    def test_overlong_symbol_query_param_rejected(self, client):
        response = client.get("/api/v1/ml/models", params={"symbol": "X" * 21})
        assert response.status_code == 422


class TestModelDetailEndpoint:
    def test_returns_200_for_existing_model(self, client):
        client.post("/api/v1/ml/train", json={"symbol": "AAPL", "prices": _deterministic_prices()})

        response = client.get("/api/v1/ml/models/AAPL/xgboost_signal_v1")

        assert response.status_code == 200

    def test_returns_correct_symbol_and_model_name(self, client):
        client.post("/api/v1/ml/train", json={"symbol": "AAPL", "prices": _deterministic_prices()})

        body = client.get("/api/v1/ml/models/AAPL/xgboost_signal_v1").json()

        assert body["symbol"] == "AAPL"
        assert body["model_name"] == "xgboost_signal_v1"
        assert body["model_version"] == "1.0"
        assert "trained_at" in body

    def test_returns_metrics(self, client):
        train_body = client.post(
            "/api/v1/ml/train", json={"symbol": "AAPL", "prices": _deterministic_prices()}
        ).json()

        detail_body = client.get("/api/v1/ml/models/AAPL/xgboost_signal_v1").json()

        assert detail_body["metrics"]["accuracy"] == train_body["accuracy"]
        assert detail_body["metrics"]["precision"] == train_body["precision"]
        assert detail_body["metrics"]["recall"] == train_body["recall"]
        assert detail_body["metrics"]["f1"] == train_body["f1_score"]
        assert detail_body["metrics"]["roc_auc"] == train_body["roc_auc"]

    def test_returns_buy_sell_thresholds(self, client):
        client.post(
            "/api/v1/ml/train",
            json={
                "symbol": "AAPL",
                "prices": _deterministic_prices(),
                "buy_threshold": 0.7,
                "sell_threshold": 0.3,
            },
        )

        body = client.get("/api/v1/ml/models/AAPL/xgboost_signal_v1").json()

        assert body["parameters"]["buy_threshold"] == 0.7
        assert body["parameters"]["sell_threshold"] == 0.3

    def test_unknown_model_returns_404(self, client):
        response = client.get("/api/v1/ml/models/AAPL/never_trained")
        assert response.status_code == 404

    def test_wrong_symbol_returns_404(self, client):
        client.post("/api/v1/ml/train", json={"symbol": "AAPL", "prices": _deterministic_prices()})

        response = client.get("/api/v1/ml/models/MSFT/xgboost_signal_v1")

        assert response.status_code == 404

    def test_404_message_does_not_leak_internal_repository_details(self, client):
        response = client.get("/api/v1/ml/models/AAPL/never_trained")

        detail = response.json()["detail"]
        assert "InMemoryMLModelRepository" not in detail
        assert "dict" not in detail.lower()

    def test_malformed_model_name_rejected_with_422(self, client):
        response = client.get("/api/v1/ml/models/AAPL/../../etc/passwd")
        # Path traversal-shaped segments either fail to match this route (404,
        # since it becomes a different/longer path) or are rejected by the
        # charset pattern (422) -- either way, must NEVER reach the use case as 200.
        assert response.status_code in (404, 422)

    def test_model_name_with_special_characters_rejected(self, client):
        response = client.get("/api/v1/ml/models/AAPL/model%3BDROP")
        assert response.status_code == 422

    def test_model_name_with_control_characters_rejected(self, client):
        response = client.get("/api/v1/ml/models/AAPL/model%00name")
        assert response.status_code in (404, 422)

    def test_response_contains_only_documented_safe_fields(self, client):
        client.post("/api/v1/ml/train", json={"symbol": "AAPL", "prices": _deterministic_prices()})

        body = client.get("/api/v1/ml/models/AAPL/xgboost_signal_v1").json()

        assert set(body.keys()) == {
            "symbol",
            "model_name",
            "model_version",
            "trained_at",
            "metrics",
            "parameters",
        }
        assert set(body["metrics"].keys()) == {"accuracy", "precision", "recall", "f1", "roc_auc"}
        assert set(body["parameters"].keys()) == {"buy_threshold", "sell_threshold"}

    def test_response_never_exposes_fitted_model_or_feature_columns(self, client):
        client.post("/api/v1/ml/train", json={"symbol": "AAPL", "prices": _deterministic_prices()})

        text = client.get("/api/v1/ml/models/AAPL/xgboost_signal_v1").text

        assert "fitted_model" not in text
        assert "feature_columns" not in text
        assert "XGBClassifier" not in text

    def test_requires_no_authentication(self, client):
        client.post("/api/v1/ml/train", json={"symbol": "AAPL", "prices": _deterministic_prices()})

        response = client.get("/api/v1/ml/models/AAPL/xgboost_signal_v1")

        assert response.status_code != 401
        assert response.status_code != 403

    def test_existing_list_models_endpoint_still_works(self, client):
        client.post("/api/v1/ml/train", json={"symbol": "AAPL", "prices": _deterministic_prices()})
        response = client.get("/api/v1/ml/models")
        assert response.status_code == 200
        assert len(response.json()) == 1

    def test_existing_train_endpoint_contract_unchanged(self, client):
        response = client.post(
            "/api/v1/ml/train", json={"symbol": "AAPL", "prices": _deterministic_prices()}
        )
        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == {
            "symbol",
            "model_name",
            "model_version",
            "accuracy",
            "precision",
            "recall",
            "f1_score",
            "roc_auc",
            "baseline_accuracy",
            "train_size",
            "test_size",
            "trained_at",
        }

    def test_existing_signal_endpoint_contract_unchanged(self, client):
        prices = _deterministic_prices()
        client.post("/api/v1/ml/train", json={"symbol": "AAPL", "prices": prices})

        response = client.post("/api/v1/ml/signal", json={"symbol": "AAPL", "prices": prices})

        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == {
            "symbol",
            "signal",
            "probability",
            "model_name",
            "model_version",
            "generated_at",
        }
