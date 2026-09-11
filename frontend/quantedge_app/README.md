# quantedge_app

Flutter client for [QuantEdge](../../README.md), a quantitative trading platform. Consumes the FastAPI backend in `backend/` for authentication, portfolio management, quant analytics, ML predictions, and live market data.

## Structure

Feature-first organization under `lib/features/`, each with its own `data/`, `domain/`, and `presentation/` layers:

- `auth` — login/register, JWT session handling
- `dashboard` — portfolio overview
- `portfolio` — holdings management
- `portfolio_theory` — efficient frontier, mean-variance optimization, Black-Litterman
- `risk_analytics` — VaR, Monte Carlo, stress testing
- `factor_model` / `kelly_criterion` — CAPM/Fama-French factor analysis, Kelly position sizing
- `backtesting` — strategy backtest results
- `strategy_builder` — user-defined strategy creation
- `ml_prediction` — return prediction, ML signals, walk-forward runs
- `market_data` — live quotes via WebSocket
- `economic_calendar` / `news` — market context data
- `reports` / `research` — generated portfolio/research reports
- `settings`, `health_check`

Shared code lives in `lib/core/` (theme, router, network client, reusable widgets).

State management: Riverpod. Routing: GoRouter. HTTP: Dio. Secure token storage: `flutter_secure_storage`.

## Running

```bash
flutter pub get
flutter run -d macos   # or -d chrome, -d <device-id>
```

Requires the backend (see root [README](../../README.md)) running and reachable — check `lib/core/constants/app_constants.dart` for the configured API base URL.

## Testing

```bash
flutter test
flutter analyze
```
