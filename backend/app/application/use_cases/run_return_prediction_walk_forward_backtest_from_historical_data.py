"""
Use Case: RunReturnPredictionWalkForwardBacktestFromHistoricalDataUseCase

Titik integrasi ML Return Prediction Walk-Forward <-> Historical Market
Data infra. TIDAK ADA engine ML/backtesting baru di sini -- use case
ini HANYA: (1) meresolusi fitur & harga lewat
ResolveHistoricalMlFeaturesUseCase yang SUDAH ADA (reuse penuh, SAMA
dipakai CompareMlStrategyToBaselineFromHistoricalDataUseCase), lalu
(2) memanggil RunReturnPredictionWalkForwardBacktestUseCase yang SUDAH
ADA APA ADANYA (walk-forward training + BacktestingService, TIDAK
diubah) -- SAMA PERSIS alur raw-array POST
/ml/return-prediction/walk-forward, hanya sumber fitur/harga-nya
berbeda.

Kegagalan resolusi historis (mis. Massive rate limit/auth/network,
symbol tidak valid, observasi kurang setelah warm-up fitur) TIDAK
melempar exception -- dikembalikan sebagai status UNAVAILABLE + reason
yang jelas, konsisten dengan pola CAPM/Fama-French/Backtest/Research/
ML historical-data use case yang sudah ada.
"""

from app.application.dto.ml_return_prediction_walk_forward_dto import (
    RunReturnPredictionWalkForwardBacktestFromHistoricalDataInput,
    RunReturnPredictionWalkForwardBacktestFromHistoricalDataOutput,
    RunReturnPredictionWalkForwardBacktestInput,
)
from app.application.use_cases.resolve_historical_ml_features import (
    ResolveHistoricalMlFeaturesUseCase,
)
from app.application.use_cases.run_return_prediction_walk_forward_backtest import (
    RunReturnPredictionWalkForwardBacktestUseCase,
)
from app.domain.exceptions.domain_exceptions import MLDatasetValidationError
from app.domain.value_objects.analysis_availability import AnalysisAvailability


class RunReturnPredictionWalkForwardBacktestFromHistoricalDataUseCase:
    """Use case untuk menjalankan ML walk-forward + backtest dari symbol + rentang tanggal."""

    def __init__(
        self,
        resolve_historical_ml_features_use_case: ResolveHistoricalMlFeaturesUseCase,
        run_walk_forward_use_case: RunReturnPredictionWalkForwardBacktestUseCase | None = None,
    ) -> None:
        self._resolve_historical_ml_features_use_case = resolve_historical_ml_features_use_case
        self._run_walk_forward_use_case = (
            run_walk_forward_use_case or RunReturnPredictionWalkForwardBacktestUseCase()
        )

    async def execute(
        self, input_data: RunReturnPredictionWalkForwardBacktestFromHistoricalDataInput
    ) -> RunReturnPredictionWalkForwardBacktestFromHistoricalDataOutput:
        resolution = await self._resolve_historical_ml_features_use_case.execute(
            symbol=input_data.symbol,
            start_date=input_data.start_date,
            end_date=input_data.end_date,
        )
        if resolution.features is None or resolution.prices is None:
            return RunReturnPredictionWalkForwardBacktestFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=resolution.reason,
                observations_used=resolution.observations_used,
            )

        try:
            result = await self._run_walk_forward_use_case.execute(
                RunReturnPredictionWalkForwardBacktestInput(
                    features=resolution.features,
                    prices=resolution.prices,
                    training_window=input_data.training_window,
                    prediction_horizon=input_data.prediction_horizon,
                    retrain_every=input_data.retrain_every,
                    min_training_observations=input_data.min_training_observations,
                    window_mode=input_data.window_mode,
                    threshold=input_data.threshold,
                    initial_capital=input_data.initial_capital,
                    transaction_cost_pct=input_data.transaction_cost_pct,
                    slippage_pct=input_data.slippage_pct,
                    feature_names=resolution.feature_names,
                    include_trades=input_data.include_trades,
                )
            )
        except MLDatasetValidationError as exc:
            return RunReturnPredictionWalkForwardBacktestFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=resolution.observations_used,
            )

        return RunReturnPredictionWalkForwardBacktestFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=result,
            reason=None,
            observations_used=resolution.observations_used,
        )
