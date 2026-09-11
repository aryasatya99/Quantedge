# Architecture

## System Overview

QuantEdge is a two-tier system: a Flutter client and a FastAPI backend, backed by PostgreSQL (persistent data) and Redis (caching, rate limiting, refresh tokens). Live market data is streamed from Finnhub via WebSocket and relayed to connected clients.

```mermaid
flowchart LR
    subgraph Client["Flutter App"]
        UI["Presentation (Riverpod)"]
        Repo["Data layer (Dio HTTP + WebSocket)"]
        UI --> Repo
    end

    subgraph Backend["FastAPI Backend"]
        API["Presentation: routers + schemas"]
        UC["Application: use cases"]
        Dom["Domain: entities, value objects, quant/ML services"]
        Infra["Infrastructure: Postgres, Redis, Finnhub, JWT"]
        API --> UC --> Dom
        UC --> Infra
        Infra --> Dom
    end

    subgraph Data["Data Stores"]
        PG[(PostgreSQL)]
        RD[(Redis)]
        FH["Finnhub WebSocket API"]
    end

    Repo -- "REST (JWT)" --> API
    Repo -- "WebSocket" --> API
    Infra --> PG
    Infra --> RD
    Infra --> FH
```

## Clean Architecture Layers (Backend)

The backend (`backend/app/`) is organized into four layers with dependencies pointing inward — `presentation` and `infrastructure` depend on `domain` and `application`; `domain` depends on nothing outside itself.

```
presentation/  →  application/  →  domain/
                                      ↑
                                infrastructure/
```

### `domain/`

The core of the system — no dependency on FastAPI, SQLAlchemy, or any web/persistence framework.

- **`entities/`** — plain data objects such as `Holding`, `Trade`, `StrategyDefinition`, `BacktestResult`, `MlWalkForwardRun`, `FactorModel`, `User`.
- **`value_objects/`** — immutable, self-validating types: `StockSymbol`, `Email`, `OptionContract`, `AnalysisAvailability`.
- **`repositories/`** — abstract interfaces (protocols) that `infrastructure/` implements, e.g. `NewsRepository`. This inversion lets domain/application code depend on an interface rather than a concrete database.
- **`services/`** — the quantitative and ML engine (see below). Pure computation over entities/value objects, independent of how data arrives or is persisted.
- **`exceptions/`** — domain-specific error types (`DomainError` and subclasses), caught at the presentation layer and mapped to HTTP responses.

### `application/`

One **use case** per application action (`backend/app/application/use_cases/`), e.g. `optimize_portfolio.py`, `run_backtest.py`, `train_ml_model.py`, `calculate_var.py`. Each use case orchestrates one or more domain services and repository interfaces to fulfill a single request — it contains no business logic itself, only coordination. DTOs in `application/dto/` shape data passed between layers.

Most quant/ML use cases have two variants: one that accepts data directly, and a `*_from_historical_data.py` variant that resolves historical price data first (via a repository) before delegating to the same underlying domain service.

### `infrastructure/`

Concrete implementations of domain repository interfaces and integration with external systems:

- **`database/`** — SQLAlchemy async engine/session setup, ORM models, Redis client.
- **`repositories/`** — Postgres-backed repository implementations (`postgres_holding_repository.py`, `postgres_strategy_repository.py`, etc.) and a Redis-backed refresh-token repository.
- **`security/`** — JWT issuing/verification (`jwt_handler.py`), Argon2 password hashing (`password_hasher.py`).
- **`rate_limiting/`** — Redis-backed sliding-window rate limiter, applied to auth and backtest endpoints.
- **`market_data/`** — Finnhub WebSocket client and broadcaster that fans out live quotes to connected app clients.
- **`historical_market_data/`, `economic_calendar/`, `news/`** — repository implementations for these data sources, with Redis caching where applicable.
- **`ml/`** — in-memory ML model repository (trained model storage/retrieval).
- **`email/`** — SMTP email repository for production, console (log-only) repository for development password-reset flows.

### `presentation/`

- **`api/v1/`** — one FastAPI router per capability area: `auth_router`, `portfolio_router`, `quant_router`, `risk_router`, `backtest_router`, `portfolio_theory_router`, `kelly_router`, `fama_french_router`, `factor_model_router`, `ml_router`, `strategy_router`, `research_router`, `watchlist_router`, `market_data_router`, `economic_calendar_router`, `news_router`, `reports_router`, `health_router`.
- **`schemas/`** — Pydantic request/response models, decoupled from domain entities.
- **`dependencies/`** — FastAPI dependency-injection wiring (current-user extraction, repository/use-case construction).

Routers are mounted in `backend/app/main.py` under the `/api/v1` prefix. `main.py` also defines global exception handlers: `DomainError` → 400, and a `RequestValidationError` override that sanitizes non-finite floats (`NaN`/`Infinity`) in validation error responses so malformed numeric input in quant endpoints (e.g. factor model, CAPM) returns a clean 422 instead of crashing with a 500 during JSON serialization.

## Quantitative Finance Services

Located in `backend/app/domain/services/`, each implemented as a stateless service operating on domain entities/value objects:

| Service | Responsibility |
|---|---|
| `portfolio_optimization_service.py` | Mean-variance optimization (maximum Sharpe portfolio) |
| `portfolio_optimization_service.py` (`risk_parity_portfolio()`) | Risk-parity weighting |
| `black_litterman_service.py` | Black-Litterman portfolio construction |
| `capm_service.py` | Capital Asset Pricing Model |
| `fama_french_service.py` / `fama_french_five_factor_service.py` | Fama-French 3-factor and 5-factor models |
| `factor_model_service.py` / `factor_regression_service.py` | Generic multi-factor regression |
| `risk_analytics_service.py` | Value at Risk (VaR) |
| `monte_carlo_service.py` | Monte Carlo return-path simulation |
| `stress_testing_service.py` | Scenario-based stress testing |
| `black_scholes_service.py` | European option pricing |
| `kelly_criterion_service.py` | Kelly-optimal position sizing |
| `backtesting_service.py` | Strategy backtesting with transaction-cost and execution-friction modeling |
| `backtest_benchmark_comparison_service.py` | Backtest-vs-benchmark comparison |
| `trade_reconstruction_service.py` | Reconstructing trade history from backtest runs |
| `portfolio_rebalancing_service.py` | Periodic and threshold-based rebalancing |
| `portfolio_valuation_service.py` / `portfolio_math_service.py` | Portfolio value/return calculations |
| `strategies/` | Strategy implementations (e.g. moving-average crossover) and adapters that let ML models act as strategies |
| `indicators/technical_indicators_service.py` | Technical indicator calculations |
| `research_insight_service.py` / `strategy_comparison_service.py` / `strategy_validation_service.py` | Research/strategy analysis and comparison |

## ML Pipeline

Located in `backend/app/domain/services/ml/`:

1. **Feature engineering** (`feature_engineering_service.py`, `signal_feature_engineering_service.py`) — derives model features from historical price/return series.
2. **Training** (`ml_model_training_service.py`) — fits scikit-learn/XGBoost estimators.
3. **Prediction**:
   - `return_prediction_service.py` — predicts asset returns.
   - `ml_signal_service.py` — generates directional trading signals.
4. **Validation** — walk-forward validation avoids lookahead bias by training only on data preceding each evaluation window:
   - `ml_walk_forward_service.py` / `ml_walk_forward_validation_service.py` — walk-forward backtesting for signal-based strategies.
   - `return_prediction_walk_forward_service.py` / `return_prediction_walk_forward_validation_service.py` — walk-forward evaluation for return-prediction models, including cross-model comparison.
5. **Persistence** — trained models are stored via `infrastructure/ml/in_memory_ml_model_repository.py`; walk-forward run results are persisted to PostgreSQL (`ml_walk_forward_runs` table) via `postgres_ml_walk_forward_run_repository.py` and exposed through `ml_router` (list/get/delete run history).
6. **Strategy integration** — `strategies/ml_signal_strategy_adapter.py` and `strategies/ml_walk_forward_strategy_adapter.py` let trained ML models be backtested through the same `backtesting_service.py` used for rule-based strategies.

## Database / Alembic

PostgreSQL, accessed via SQLAlchemy's async engine (`asyncpg` driver). Schema is versioned with Alembic migrations in `backend/alembic/versions/`:

- `create_users_table`
- `create_holdings_table`
- `create_strategies_table`
- `create_historical_price_bars_table`
- `create_ml_walk_forward_runs_table`
- `create_watchlist_items_table`
- `add_cascade_delete_and_unique_holding_...` (constraint hardening)

Redis is used for: refresh-token storage, rate-limit counters, and response caching (economic calendar, news) — not for primary persistence.

## Testing Architecture

`backend/tests/` mirrors the application's layered structure so each layer is tested in isolation:

- **`tests/domain/`** — unit tests for entities, value objects, and quant/ML services (largest suite — pure logic, no I/O).
- **`tests/application/`** — use case tests, typically against fake repositories (`tests/fakes/`).
- **`tests/infrastructure/`** — tests for concrete repository/security/rate-limiting implementations.
- **`tests/presentation/`** — API-level tests against routers and dependency wiring.
- **`tests/integration/`** — cross-layer flows exercising multiple components together.
- **`tests/core/`** — configuration/settings tests.

This structure keeps domain-logic tests fast and dependency-free, while infrastructure/integration tests validate real interactions with Postgres/Redis where needed.

The Flutter side has its own `test/` tree under `frontend/quantedge_app/test/`, organized by `core/` (shared widgets) and `features/` (per-feature widget/unit tests).

## Data Flow (Example: Portfolio Optimization Request)

1. Flutter `portfolio_theory` feature sends a `POST /api/v1/portfolio-theory/optimize` request via Dio, with a JWT access token attached.
2. `portfolio_theory_router` validates the request against a Pydantic schema and resolves the current user via a `presentation/dependencies` dependency.
3. The router invokes the `optimize_portfolio` (or `optimize_portfolio_from_historical_data`) use case in `application/use_cases/`.
4. The use case fetches required data (e.g. historical prices) through a repository interface, implemented by `infrastructure/repositories/postgres_historical_price_repository.py`.
5. The use case calls `domain/services/portfolio_optimization_service.py`, which performs the mean-variance optimization using NumPy/SciPy/CVXPY.
6. The result (a domain entity/value) flows back up, is serialized to a response schema, and returned as JSON.
7. The Flutter client deserializes the response and updates UI state via Riverpod providers.

## API Layer

All endpoints are versioned under `/api/v1`, grouped by router:

- `auth` — register, login, refresh, logout, password reset/change
- `portfolio` — holdings CRUD
- `watchlist` — watchlist CRUD
- `quant` — options pricing
- `risk` — VaR, Monte Carlo, stress testing
- `backtest` — strategy backtesting
- `portfolio-theory` — efficient frontier, mean-variance optimization, Black-Litterman
- `kelly` — Kelly Criterion position sizing
- `fama-french` — Fama-French 3/5-factor estimation
- `factor-model` — generic factor regression
- `ml` — model training, prediction, signal generation, walk-forward backtesting and run history
- `strategy` — user-defined strategy CRUD and backtesting
- `research` — research analysis generation
- `reports` — portfolio report generation
- `market-data` — live quote streaming (WebSocket) and snapshots
- `economic-calendar`, `news` — cached third-party data feeds
- `health` — liveness check

Interactive OpenAPI documentation is auto-generated by FastAPI and served at `/docs` when the backend is running.
