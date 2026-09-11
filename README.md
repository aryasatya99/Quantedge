# QuantEdge

A quantitative trading platform built with Clean Architecture: a FastAPI backend implementing portfolio theory, risk analytics, factor models, and ML-driven signal generation, paired with a Flutter client.

This is a personal/portfolio project developed incrementally (milestones M1–M20+) to apply clean software architecture and quantitative finance methods to a working full-stack system.

## Contents

- [Capabilities](#capabilities)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Setup](#setup)
- [Security & Environment Variables](#security--environment-variables)
- [Testing](#testing)
- [Project Status](#project-status)
- [Known Limitations](#known-limitations)
- [Version & License](#version--license)

## Capabilities

### Quantitative Finance

Implemented as domain services in `backend/app/domain/services/`:

- **Portfolio optimization** — mean-variance (maximum Sharpe), efficient frontier, risk parity, Black-Litterman
- **Risk analytics** — Value at Risk (VaR), Monte Carlo simulation, stress testing
- **Factor models** — CAPM, Fama-French 3-factor and 5-factor, generic factor regression
- **Options pricing** — Black-Scholes
- **Position sizing** — Kelly Criterion
- **Backtesting (standard)** — vectorized strategy backtesting engine with transaction-cost and execution-friction modeling (fees, slippage, spread), benchmark comparison, and trade reconstruction
- **Backtesting (event-driven)** — a separate bar-by-bar engine with an execution simulator, position/cash accounting, portfolio snapshots, and built-in strategies (SMA/EMA crossover, RSI mean reversion)
- **Portfolio rebalancing** — periodic and threshold-based rebalancing engine
- **Technical indicators** — moving averages, crossover-based strategies

### Machine Learning

Implemented in `backend/app/domain/services/ml/`:

- **Feature engineering** — price/return-based feature construction for both signal and return-prediction pipelines
- **Return prediction** — model training and prediction for asset returns, with model comparison across estimators
- **Price-direction / signal generation** — classification-based trading signal generation
- **Walk-forward validation** — walk-forward backtesting for both trading strategies and return-prediction models, avoiding lookahead bias
- **Model persistence** — trained models and walk-forward run results are stored and retrievable via the API (`ml_router`)

Models used: scikit-learn estimators and XGBoost (see `backend/requirements.txt`).

### Platform Features

- JWT-based authentication (access + refresh tokens, Argon2 password hashing) with Redis-backed rate limiting on auth and backtest endpoints
- Portfolio and watchlist management backed by PostgreSQL
- Live market data via Finnhub WebSocket streaming
- News and economic calendar endpoints (Redis-cached) — **currently served from bundled static demo datasets**, not live news / economic-calendar providers. QuantEdge does not yet subscribe to an external news or calendar vendor; responses carry a `source` field identifying the dataset, and each provider can be swapped for a real one without touching the use case or router.
- Strategy builder: user-defined strategies persisted and backtestable via the API
- Portfolio report generation

**Market-data coverage.** Historical and live market data currently cover **US
equities** and **crypto** (Binance symbols, e.g. `BINANCE:BTCUSDT`). Other
exchanges — including UK, Australia, Netherlands, and Indonesia (IDX) — do not
have an active data provider in this version: IDX symbols are recognized and
rejected explicitly rather than served with substitute data, and support for
additional markets is planned but not currently enabled.

## Architecture

QuantEdge follows **Clean Architecture** on the backend: dependencies point inward, and business rules have no knowledge of frameworks or infrastructure.

```
presentation  →  application  →  domain
                                    ↑
                              infrastructure
```

- **`domain/`** — entities, value objects, repository interfaces, and all quantitative/ML services. No dependency on FastAPI, SQLAlchemy, or any external library beyond numerical computing.
- **`application/`** — use cases that orchestrate domain services and repositories to fulfill a single application action (e.g. `optimize_portfolio.py`, `run_backtest.py`).
- **`infrastructure/`** — concrete implementations: PostgreSQL repositories (SQLAlchemy async), Redis caching/rate-limiting, Finnhub market data client, JWT/Argon2 security, SMTP/console email.
- **`presentation/`** — FastAPI routers, Pydantic request/response schemas, dependency wiring.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for a full breakdown, including a system diagram and data flow.

The Flutter frontend mirrors this with a **feature-first** structure — each feature (`portfolio`, `risk_analytics`, `ml_prediction`, `strategy_builder`, etc.) has its own `data/`, `domain/`, and `presentation/` layers, using Riverpod for state management.

## Tech Stack

**Backend**
- FastAPI, Pydantic v2
- PostgreSQL + SQLAlchemy (async) + Alembic migrations
- Redis (caching, rate limiting, refresh tokens)
- JWT (PyJWT) + Argon2 password hashing
- NumPy, Pandas, SciPy, CVXPY (factor/regression models implemented directly on SciPy/NumPy, no statsmodels dependency)
- scikit-learn, XGBoost
- pytest, pytest-asyncio, pytest-cov

**Frontend**
- Flutter, Riverpod, GoRouter
- Dio (HTTP), `flutter_secure_storage` (token storage)
- `web_socket_channel` (live market data streaming)
- `fl_chart` (charting)

**Infrastructure**
- Docker Compose (PostgreSQL + Redis + backend + Alembic migration runner)

## Project Structure

```
quantedge/
├── backend/
│   ├── app/
│   │   ├── domain/            # entities, value objects, services (quant + ML), repository interfaces
│   │   ├── application/       # use cases (one per application action)
│   │   ├── infrastructure/    # Postgres/Redis/Finnhub/JWT implementations
│   │   ├── presentation/      # FastAPI routers, schemas, dependencies
│   │   ├── core/               # settings/config
│   │   └── main.py            # app entry point, router wiring, exception handlers
│   ├── alembic/                # database migrations
│   ├── tests/                  # unit + integration tests, mirrors app/ structure
│   ├── scripts/                 # smoke-test scripts against live data providers
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   └── quantedge_app/
│       ├── lib/
│       │   ├── core/            # theme, router, network client, shared widgets
│       │   └── features/        # one folder per feature (data/domain/presentation)
│       └── test/
├── docs/
│   └── ARCHITECTURE.md
├── docker-compose.yml
└── README.md
```

## Setup

### Prerequisites
- Python 3.12+
- Flutter SDK (3.5+ compatible)
- Docker (for PostgreSQL + Redis) — or local installs of both

Local development needs **no credentials from the repository author**. You supply
your own local database, Redis, JWT secret, and — where a feature requires one —
external API keys. See [Security & Environment Variables](#security--environment-variables).

First-time setup, in order: clone the repository → create your local `.env` files
from the `.env.example` templates → start PostgreSQL and Redis → set up the
backend (virtualenv, dependencies, migrations) → start FastAPI → set up Flutter →
run the frontend → run the tests.

### 1. Infrastructure (PostgreSQL + Redis)

```bash
cp .env.example .env   # set your own POSTGRES_PASSWORD / REDIS_PASSWORD
docker compose up -d postgres redis
```

### 2. Backend

```bash
cd backend
cp .env.example .env
# Edit .env with your own local values:
#   DATABASE_URL / REDIS_URL  → your local PostgreSQL / Redis instances
#   JWT_SECRET_KEY            → generate your own, e.g. `openssl rand -hex 32`
#   external API keys         → use keys from your own provider accounts
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

API docs available at `http://localhost:8000/docs` once running.

### 3. Frontend

```bash
cd frontend/quantedge_app
flutter pub get
flutter run -d macos   # or -d chrome, -d <device-id>
```

## Security & Environment Variables

QuantEdge does not require any credentials belonging to the repository author.

- Create your own local configuration by copying each `.env.example` to `.env`
  (repository root for infrastructure, `backend/` for the API).
- The repository ships **example configuration only** — never production
  credentials — so fill each `.env` with values you control.
- Secrets (JWT secret, database password, Redis password, external API keys) are
  read from environment variables. Do not hardcode them.
- `.env` files are git-ignored and must never be committed.
- Where a feature depends on an external provider (for example, Finnhub for live
  market data), that feature needs an API key from **your own** account. Features
  that call such a provider will not return live data without it.
- For local development, use local or test credentials that you generate
  yourself. Never use or request the author's credentials.

## Testing

### Backend

```bash
cd backend
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pytest
```

Test suite mirrors the architecture layers: `tests/domain/`, `tests/application/`, `tests/infrastructure/`, `tests/presentation/`, plus `tests/integration/` for cross-layer flows.

### Frontend

```bash
cd frontend/quantedge_app
flutter test
flutter analyze
```

As of v0.1.0, the suite runs green locally with PostgreSQL and Redis available:
backend **1,762 tests passing** (159 files; 0 failed / skipped / errors), frontend
**332 tests passing** (51 files), and `flutter analyze` reporting 0 errors and
0 warnings (14 informational lints). Test data for provider-dependent paths uses
fakes and fixtures; a few concurrency tests under `tests/integration/` require a
running PostgreSQL.

## Project Status

QuantEdge is actively developed through incremental milestones (M1–M20+), each
adding a self-contained capability (e.g. M19: transaction-cost modeling,
M20: portfolio rebalancing engine).

### Current Status

- **Backend** — the most mature part of the system: clean-architecture skeleton,
  JWT authentication, portfolio/risk/factor/ML domain services, and their
  accompanying test coverage.
- **Frontend** — the Flutter client is functional and under active UI/UX
  iteration.

### Roadmap

- CI/CD pipeline
- Production deployment configuration
- Live news and economic-calendar providers
- Additional market coverage (currently US equities + crypto)

CI/CD and production deployment configuration are not yet implemented.

## Known Limitations

These are intentional boundaries of the current version, documented so the
project is not mistaken for more than it is:

- **Market data** covers **US equities and crypto** only. UK, Australia,
  Netherlands, and Indonesia (IDX) have no active provider; IDX symbols are
  recognized and explicitly rejected rather than served with substitute data.
- **News and economic calendar** are served from **bundled static demo datasets**
  (`StaticNewsProvider`, `StaticEconomicCalendarProvider`), not live vendors.
  Responses carry a `source` field identifying the dataset.
- **Dashboard Daily P&L / Max Drawdown** are not shown as time series — the
  backend does not yet persist daily portfolio-value snapshots, and the UI states
  this instead of estimating.
- **Synthetic price data** exists only as a clearly labelled demo helper for
  trying the backtester without supplying real history; it is never presented as
  real market performance.
- **No CI/CD and no production deployment.** The macOS build is
  development-signed for local use, not notarized for distribution.
- The platform is for research and education. It does not connect to a broker
  and performs no real trading.

## Version & License

Current version: **0.1.0** (`pubspec.yaml`, `AppConstants.appVersion`, backend
`APP_VERSION`).

Licensed under the [MIT License](LICENSE).
