"""
Integration Tests: Backtest Router -- POST /backtest/run

Endpoint ini public (tanpa autentikasi, tanpa dependency database) --
lihat backtest_router.py. Test payload-size guard ditambahkan setelah
production-hardening audit menemukan `prices` tidak dibatasi atas
(hanya min_length=60), berbeda dari POST /ml/train & POST /ml/signal
yang sudah dibatasi max_length=5000 sejak awal -- endpoint public tanpa
auth sama sekali lebih berisiko menerima payload besar yang mahal
diproses.
"""

import json

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.database.redis_client import get_redis_client
from app.main import app
from tests.fakes.fake_redis_client import FakeRedisClient


def _post_raw_json(client, url: str, payload: dict):
    body = json.dumps(payload, allow_nan=True)
    return client.post(url, content=body, headers={"Content-Type": "application/json"})


@pytest.fixture
def client():
    app.dependency_overrides[get_redis_client] = lambda: FakeRedisClient()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def test_run_backtest_accepts_valid_payload(client):
    prices = [100.0 + i * 0.5 for i in range(100)]

    response = client.post(
        "/api/v1/backtest/run",
        json={
            "prices": prices,
            "short_window": 5,
            "long_window": 20,
            "initial_capital": 10000.0,
            "transaction_cost_pct": 0.0,
        },
    )

    assert response.status_code == 200


def test_run_backtest_rejects_too_few_price_points(client):
    response = client.post(
        "/api/v1/backtest/run",
        json={"prices": [100.0, 101.0], "short_window": 5, "long_window": 20},
    )

    assert response.status_code == 422


def test_run_backtest_rejects_too_many_price_points(client):
    response = client.post(
        "/api/v1/backtest/run",
        json={"prices": [100.0 + (i % 5) for i in range(5001)], "short_window": 5, "long_window": 20},
    )

    assert response.status_code == 422


def test_run_backtest_default_slippage_matches_explicit_zero(client):
    prices = [100.0 + i * 0.5 for i in range(100)]

    omitted = client.post(
        "/api/v1/backtest/run",
        json={"prices": prices, "short_window": 5, "long_window": 20, "initial_capital": 10000.0},
    ).json()
    explicit_zero = client.post(
        "/api/v1/backtest/run",
        json={
            "prices": prices,
            "short_window": 5,
            "long_window": 20,
            "initial_capital": 10000.0,
            "slippage_pct": 0.0,
        },
    ).json()

    assert omitted == explicit_zero


def test_run_backtest_negative_slippage_rejected(client):
    prices = [100.0 + i * 0.5 for i in range(100)]

    response = client.post(
        "/api/v1/backtest/run",
        json={
            "prices": prices,
            "short_window": 5,
            "long_window": 20,
            "slippage_pct": -0.01,
        },
    )

    assert response.status_code == 422


def test_run_backtest_slippage_at_or_above_one_rejected(client):
    prices = [100.0 + i * 0.5 for i in range(100)]

    response = client.post(
        "/api/v1/backtest/run",
        json={
            "prices": prices,
            "short_window": 5,
            "long_window": 20,
            "slippage_pct": 1.0,
        },
    )

    assert response.status_code == 422


def test_run_backtest_slippage_reduces_return_when_strategy_trades(client):
    prices = [100 + 10 * ((-1) ** (i // 5)) + i * 0.1 for i in range(150)]

    no_slippage = client.post(
        "/api/v1/backtest/run",
        json={"prices": prices, "short_window": 5, "long_window": 20, "initial_capital": 10000.0},
    ).json()
    with_slippage = client.post(
        "/api/v1/backtest/run",
        json={
            "prices": prices,
            "short_window": 5,
            "long_window": 20,
            "initial_capital": 10000.0,
            "slippage_pct": 0.02,
        },
    ).json()

    if no_slippage["num_trades"] > 0:
        assert with_slippage["total_return"] <= no_slippage["total_return"]
    assert with_slippage["num_trades"] == no_slippage["num_trades"]


class TestIncludeTrades:
    """POST /backtest/run -- optional trade-level analytics (include_trades)."""

    _PRICES = [100 + 10 * ((-1) ** (i // 5)) + i * 0.1 for i in range(150)]

    def test_omitted_include_trades_matches_explicit_false(self, client):
        payload = {
            "prices": self._PRICES,
            "short_window": 5,
            "long_window": 20,
            "initial_capital": 10000.0,
        }

        omitted = client.post("/api/v1/backtest/run", json=payload).json()
        explicit_false = client.post(
            "/api/v1/backtest/run", json={**payload, "include_trades": False}
        ).json()

        assert omitted == explicit_false
        assert omitted["trades"] is None
        assert omitted["trade_stats"] is None

    def test_default_response_unaffected_by_new_feature(self, client):
        response = client.post(
            "/api/v1/backtest/run",
            json={
                "prices": self._PRICES,
                "short_window": 5,
                "long_window": 20,
                "initial_capital": 10000.0,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["trades"] is None
        assert body["trade_stats"] is None
        assert "num_trades" in body
        assert "win_rate" in body

    def test_include_trades_true_exposes_trades_and_stats_with_indices(self, client):
        response = client.post(
            "/api/v1/backtest/run",
            json={
                "prices": self._PRICES,
                "short_window": 5,
                "long_window": 20,
                "initial_capital": 10000.0,
                "include_trades": True,
            },
        )

        assert response.status_code == 200
        body = response.json()
        assert body["trades"] is not None
        assert body["trade_stats"] is not None
        if body["trades"]:
            trade = body["trades"][0]
            assert "entry_index" in trade
            assert "exit_index" in trade
            assert trade["entry_date"] is None
            assert trade["exit_date"] is None
            assert trade["direction"] == "long"
        stats = body["trade_stats"]
        assert set(stats.keys()) == {
            "total_trades",
            "winning_trades",
            "losing_trades",
            "trade_win_rate",
            "profit_factor",
            "expectancy",
            "average_win",
            "average_loss",
            "largest_win",
            "largest_loss",
            "winning_streak",
            "losing_streak",
        }

    def test_include_trades_does_not_alter_existing_metrics(self, client):
        payload = {
            "prices": self._PRICES,
            "short_window": 5,
            "long_window": 20,
            "initial_capital": 10000.0,
        }

        without_trades = client.post("/api/v1/backtest/run", json=payload).json()
        with_trades = client.post(
            "/api/v1/backtest/run", json={**payload, "include_trades": True}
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
            assert without_trades[key] == with_trades[key]


class TestMilestone19TransactionCosts:
    def test_default_response_exposes_gross_return_and_zero_cost(self, client):
        prices = [100.0 + i * 0.5 for i in range(100)]

        response = client.post(
            "/api/v1/backtest/run",
            json={"prices": prices, "short_window": 5, "long_window": 20},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["gross_return"] == pytest.approx(body["total_return"])
        assert body["total_transaction_cost"] == 0.0

    def test_spread_cost_pct_and_fixed_fee_reduce_net_return(self, client):
        prices = [100 + 10 * ((-1) ** (i // 5)) + i * 0.1 for i in range(150)]

        no_cost = client.post(
            "/api/v1/backtest/run",
            json={"prices": prices, "short_window": 5, "long_window": 20},
        ).json()
        with_cost = client.post(
            "/api/v1/backtest/run",
            json={
                "prices": prices,
                "short_window": 5,
                "long_window": 20,
                "spread_cost_pct": 0.002,
                "fixed_fee": 5.0,
            },
        ).json()

        if no_cost["num_trades"] > 0:
            assert with_cost["total_return"] < no_cost["total_return"]
            assert with_cost["total_transaction_cost"] > 0

    def test_negative_spread_cost_pct_rejected(self, client):
        prices = [100.0 + i * 0.5 for i in range(100)]

        response = client.post(
            "/api/v1/backtest/run",
            json={
                "prices": prices,
                "short_window": 5,
                "long_window": 20,
                "spread_cost_pct": -0.001,
            },
        )

        assert response.status_code == 422

    def test_negative_fixed_fee_rejected(self, client):
        prices = [100.0 + i * 0.5 for i in range(100)]

        response = client.post(
            "/api/v1/backtest/run",
            json={"prices": prices, "short_window": 5, "long_window": 20, "fixed_fee": -1.0},
        )

        assert response.status_code == 422

    def test_nan_fixed_fee_rejected(self, client):
        prices = [100.0 + i * 0.5 for i in range(100)]

        response = _post_raw_json(
            client,
            "/api/v1/backtest/run",
            {
                "prices": prices,
                "short_window": 5,
                "long_window": 20,
                "fixed_fee": float("nan"),
            },
        )

        assert response.status_code == 422

    def test_infinity_spread_cost_pct_rejected(self, client):
        prices = [100.0 + i * 0.5 for i in range(100)]

        response = _post_raw_json(
            client,
            "/api/v1/backtest/run",
            {
                "prices": prices,
                "short_window": 5,
                "long_window": 20,
                "spread_cost_pct": float("inf"),
            },
        )

        assert response.status_code == 422

    def test_spread_cost_pct_at_or_above_one_rejected(self, client):
        prices = [100.0 + i * 0.5 for i in range(100)]

        response = client.post(
            "/api/v1/backtest/run",
            json={
                "prices": prices,
                "short_window": 5,
                "long_window": 20,
                "spread_cost_pct": 1.0,
            },
        )

        assert response.status_code == 422
