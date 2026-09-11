"""
Use Case: CompareMlStrategyToBaselineFromHistoricalDataUseCase

Titik integrasi ML vs Buy & Hold Comparison <-> Historical Market Data
infra. TIDAK ADA engine ML/backtesting/comparison baru di sini -- use
case ini HANYA: (1) meresolusi fitur & harga SATU KALI lewat
ResolveHistoricalMlFeaturesUseCase yang SUDAH ADA (reuse penuh, SAMA
persis dipakai RunReturnPredictionWalkForwardBacktestFromHistoricalDataUseCase),
lalu (2) memanggil CompareMlStrategyToBaselineUseCase yang SUDAH ADA
APA ADANYA (yang SENDIRI sudah menjamin SATU walk-forward run + SATU
baseline backtest, lihat use case tersebut) -- SAMA PERSIS alur
raw-array POST /ml/return-prediction/compare, hanya sumber fitur/
harga-nya berbeda.

KESETARAAN PERBANDINGAN: `features`/`prices` diresolusi SATU KALI dari
symbol+rentang tanggal yang SAMA, lalu diteruskan APA ADANYA ke KEDUA
sisi (ML & Buy & Hold) oleh CompareMlStrategyToBaselineUseCase yang
sudah ada -- symbol/periode/initial_capital/transaction_cost_pct/
slippage_pct identik untuk kedua sisi (SATU konfigurasi input, TIDAK
ADA field terpisah untuk baseline).

Kegagalan resolusi historis TIDAK melempar exception -- dikembalikan
sebagai status UNAVAILABLE + reason yang jelas, konsisten dengan pola
historical-data use case lain yang sudah ada.
"""

from app.application.dto.ml_strategy_comparison_dto import (
    CompareMlStrategyToBaselineFromHistoricalDataInput,
    CompareMlStrategyToBaselineFromHistoricalDataOutput,
    CompareMlStrategyToBaselineInput,
)
from app.application.use_cases.compare_ml_strategy_to_baseline import (
    CompareMlStrategyToBaselineUseCase,
)
from app.application.use_cases.resolve_historical_ml_features import (
    ResolveHistoricalMlFeaturesUseCase,
)
from app.domain.exceptions.domain_exceptions import MLDatasetValidationError
from app.domain.value_objects.analysis_availability import AnalysisAvailability


class CompareMlStrategyToBaselineFromHistoricalDataUseCase:
    """Use case untuk membandingkan ML walk-forward vs Buy & Hold dari symbol + rentang tanggal."""

    def __init__(
        self,
        resolve_historical_ml_features_use_case: ResolveHistoricalMlFeaturesUseCase,
        compare_use_case: CompareMlStrategyToBaselineUseCase | None = None,
    ) -> None:
        self._resolve_historical_ml_features_use_case = resolve_historical_ml_features_use_case
        self._compare_use_case = compare_use_case or CompareMlStrategyToBaselineUseCase()

    async def execute(
        self, input_data: CompareMlStrategyToBaselineFromHistoricalDataInput
    ) -> CompareMlStrategyToBaselineFromHistoricalDataOutput:
        resolution = await self._resolve_historical_ml_features_use_case.execute(
            symbol=input_data.symbol,
            start_date=input_data.start_date,
            end_date=input_data.end_date,
        )
        if resolution.features is None or resolution.prices is None:
            return CompareMlStrategyToBaselineFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=resolution.reason,
                observations_used=resolution.observations_used,
            )

        try:
            result = await self._compare_use_case.execute(
                CompareMlStrategyToBaselineInput(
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
            return CompareMlStrategyToBaselineFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=resolution.observations_used,
            )

        return CompareMlStrategyToBaselineFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=result,
            reason=None,
            observations_used=resolution.observations_used,
        )
