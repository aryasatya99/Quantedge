"""
Use Case: RunMLWalkForwardBacktestUseCase

Titik integrasi ML Walk-Forward Backtesting <-> Historical Market Data
infra. TIDAK ADA engine backtesting/training baru di sini -- use case
ini HANYA:

1. Mengambil harga historis lewat GetHistoricalMarketDataUseCase yang
   SUDAH ADA (reuse penuh, infra yang sama dipakai CAPM/Fama-French/
   Factor Model/Historical Strategy Backtesting).
2. Mengonversi bar historis menjadi pd.Series harga close.
3. Menjalankan MLWalkForwardService.run() yang SUDAH ADA (retraining
   periodik + prediksi out-of-sample, TANPA look-ahead bias).
4. Membangun MLWalkForwardStrategyAdapter dari position_series hasil
   walk-forward.
5. Memanggil BacktestingService.run() yang SUDAH ADA -- persis fungsi
   yang sama dipakai setiap strategi lain di aplikasi ini.
6. Menghitung metrik ML (accuracy/precision/recall/F1/ROC-AUC) dari
   prediksi yang actual_direction-nya sudah diketahui -- TIDAK
   menghitung ulang metrik trading (itu semua dari BacktestingService).

Kegagalan resolusi historis (vendor belum ada, symbol tidak valid,
observasi kurang) TIDAK melempar exception -- dikembalikan sebagai
status UNAVAILABLE + reason yang jelas, konsisten dengan pola
CAPM/Fama-French/Factor Model/Historical Strategy Backtesting historical-data
use case. Kegagalan VALIDASI PARAMETER walk-forward (training_window
tidak valid, dst) JUGA dikembalikan sebagai UNAVAILABLE + reason --
BUKAN 500, supaya caller bisa membedakan "konfigurasi salah" dari
error server tanpa perlu menangani exception generik.

PENTING -- DATA SINTETIS VS DATA RIIL:
MassiveHistoricalMarketDataProvider adalah vendor historical data riil
yang terpasang di production (lihat
app/presentation/dependencies/historical_market_data_dependencies.py)
-- status AVAILABLE di production berarti prediksi & metrik di bawah
ini dihitung dari harga OHLCV riil yang diambil dari Massive, BUKAN
data sintetis. Status tetap jatuh ke UNAVAILABLE untuk kegagalan
transien (auth/rate-limit/timeout/network Massive, observasi historis
tidak cukup, atau konfigurasi walk-forward tidak valid untuk data yang
tersedia) -- lihat _unavailable() di bawah. Test/dev boleh memakai
FakeHistoricalMarketDataProvider dengan data sintetis deterministik
demi determinisme CI, TIDAK PERNAH mempresentasikan hasil semacam itu
sebagai performa pasar riil.
"""

import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score

from app.application.dto.historical_market_data_dto import GetHistoricalPricesInput
from app.application.dto.ml_walk_forward_dto import (
    RunMLWalkForwardBacktestInput,
    RunMLWalkForwardBacktestOutput,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.domain.exceptions.domain_exceptions import DomainError
from app.domain.services.backtesting_service import BacktestingService
from app.domain.services.ml.ml_walk_forward_service import MLWalkForwardService
from app.domain.services.strategies.ml_walk_forward_strategy_adapter import (
    MLWalkForwardStrategyAdapter,
)
from app.domain.value_objects.analysis_availability import AnalysisAvailability


class RunMLWalkForwardBacktestUseCase:
    """Use case untuk menjalankan ML walk-forward backtesting dari symbol + rentang tanggal."""

    def __init__(self, get_historical_market_data_use_case: GetHistoricalMarketDataUseCase) -> None:
        self._get_historical_market_data_use_case = get_historical_market_data_use_case

    async def execute(
        self, input_data: RunMLWalkForwardBacktestInput
    ) -> RunMLWalkForwardBacktestOutput:
        try:
            historical_result = await self._get_historical_market_data_use_case.execute(
                GetHistoricalPricesInput(
                    symbol=input_data.symbol,
                    start_date=input_data.start_date,
                    end_date=input_data.end_date,
                )
            )
        except DomainError as exc:
            return self._unavailable(input_data, reason=str(exc), observations_used=0)

        bars = historical_result.bars
        prices = pd.Series([b.close for b in bars])

        try:
            walk_forward_result = await MLWalkForwardService.run(
                prices,
                symbol=input_data.symbol,
                training_window=input_data.training_window,
                prediction_horizon=input_data.prediction_horizon,
                retrain_every=input_data.retrain_every,
                min_training_observations=input_data.min_training_observations,
                window_mode=input_data.window_mode,
                buy_threshold=input_data.buy_threshold,
                sell_threshold=input_data.sell_threshold,
                model_name=input_data.model_name,
                model_version=input_data.model_version,
            )
        except DomainError as exc:
            return self._unavailable(input_data, reason=str(exc), observations_used=len(bars))

        adapter = MLWalkForwardStrategyAdapter(walk_forward_result.position_series)
        backtest_result = BacktestingService.run(
            prices=prices,
            strategy=adapter,
            initial_capital=input_data.initial_capital,
            transaction_cost_pct=input_data.transaction_cost_pct,
        )

        ml_metrics = self._compute_ml_metrics(walk_forward_result.predictions)

        return RunMLWalkForwardBacktestOutput(
            status=AnalysisAvailability.AVAILABLE,
            reason=None,
            symbol=input_data.symbol,
            window_mode=input_data.window_mode,
            training_window=input_data.training_window,
            prediction_horizon=input_data.prediction_horizon,
            retrain_every=input_data.retrain_every,
            observations_used=len(bars),
            num_predictions=len(walk_forward_result.predictions),
            num_evaluable_predictions=ml_metrics["num_evaluable_predictions"],
            ml_accuracy=ml_metrics["accuracy"],
            ml_precision=ml_metrics["precision"],
            ml_recall=ml_metrics["recall"],
            ml_f1_score=ml_metrics["f1_score"],
            ml_roc_auc=ml_metrics["roc_auc"],
            total_return=backtest_result.total_return,
            annualized_return=backtest_result.annualized_return,
            annualized_volatility=backtest_result.annualized_volatility,
            sharpe_ratio=backtest_result.sharpe_ratio,
            max_drawdown=backtest_result.max_drawdown,
            num_trades=backtest_result.num_trades,
            win_rate=backtest_result.win_rate,
            equity_curve=backtest_result.equity_curve,
        )

    @staticmethod
    def _compute_ml_metrics(predictions: list) -> dict:
        """
        Menghitung metrik ML HANYA dari prediksi yang actual_direction-nya
        sudah diketahui (lihat MLWalkForwardPrediction) -- prediksi tanpa
        outcome (titik-titik terakhir dataset) dikecualikan, TIDAK PERNAH
        diberi label palsu supaya bisa ikut dihitung.
        """
        evaluable = [p for p in predictions if p.actual_direction is not None]
        if not evaluable:
            return {
                "num_evaluable_predictions": 0,
                "accuracy": None,
                "precision": None,
                "recall": None,
                "f1_score": None,
                "roc_auc": None,
            }

        y_true = [p.actual_direction for p in evaluable]
        y_pred = [1 if p.predicted_probability >= 0.5 else 0 for p in evaluable]
        y_proba = [p.predicted_probability for p in evaluable]

        roc_auc = None
        if len(set(y_true)) > 1:
            roc_auc = float(roc_auc_score(y_true, y_proba))

        return {
            "num_evaluable_predictions": len(evaluable),
            "accuracy": float(accuracy_score(y_true, y_pred)),
            "precision": float(precision_score(y_true, y_pred, zero_division=0)),
            "recall": float(recall_score(y_true, y_pred, zero_division=0)),
            "f1_score": float(f1_score(y_true, y_pred, zero_division=0)),
            "roc_auc": roc_auc,
        }

    @staticmethod
    def _unavailable(
        input_data: RunMLWalkForwardBacktestInput, reason: str, observations_used: int
    ) -> RunMLWalkForwardBacktestOutput:
        return RunMLWalkForwardBacktestOutput(
            status=AnalysisAvailability.UNAVAILABLE,
            reason=reason,
            symbol=input_data.symbol,
            window_mode=input_data.window_mode,
            training_window=input_data.training_window,
            prediction_horizon=input_data.prediction_horizon,
            retrain_every=input_data.retrain_every,
            observations_used=observations_used,
            num_predictions=0,
            num_evaluable_predictions=0,
            ml_accuracy=None,
            ml_precision=None,
            ml_recall=None,
            ml_f1_score=None,
            ml_roc_auc=None,
            total_return=None,
            annualized_return=None,
            annualized_volatility=None,
            sharpe_ratio=None,
            max_drawdown=None,
            num_trades=None,
            win_rate=None,
            equity_curve=None,
        )
