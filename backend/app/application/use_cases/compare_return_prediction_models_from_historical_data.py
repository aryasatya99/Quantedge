"""
Use Case: CompareReturnPredictionModelsFromHistoricalDataUseCase

Titik integrasi CompareReturnPredictionModelsUseCase (Milestone 13) <->
Historical Market Data infra -- SAMA PERSIS alur
PredictReturnFromHistoricalDataUseCase (resolusi harga historis lewat
GetHistoricalMarketDataUseCase yang SUDAH ADA, fitur lewat
SignalFeatureEngineeringService.build_features yang SUDAH ADA, target
continuous future return dibangun APA ADANYA persis formula yang sama),
HANYA beda di use case akhir yang dipanggil
(CompareReturnPredictionModelsUseCase, bukan PredictReturnUseCase) --
TIDAK ADA duplikasi logika resolusi/alignment historis, lihat docstring
modul PredictReturnFromHistoricalDataUseCase untuk penjelasan lengkap
anti-leakage alignment (X di baris [i] tidak pernah memakai data >
index [i]; y di baris [i] memakai index [i+horizon] hanya untuk label).
"""

import pandas as pd

from app.application.dto.historical_market_data_dto import GetHistoricalPricesInput
from app.application.dto.ml_dto import (
    CompareReturnPredictionModelsFromHistoricalDataInput,
    CompareReturnPredictionModelsFromHistoricalDataOutput,
    CompareReturnPredictionModelsInput,
)
from app.application.use_cases.compare_return_prediction_models import (
    CompareReturnPredictionModelsUseCase,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.domain.exceptions.domain_exceptions import DomainError, MLDatasetValidationError
from app.domain.services.ml.return_prediction_service import MIN_OBSERVATIONS
from app.domain.services.ml.signal_feature_engineering_service import (
    FEATURE_COLUMNS,
    SignalFeatureEngineeringService,
)
from app.domain.value_objects.analysis_availability import AnalysisAvailability

# SAMA PERSIS konstanta PredictReturnFromHistoricalDataUseCase.
_FEATURE_WARMUP_BARS = 50
_MIN_RAW_OBSERVATIONS = _FEATURE_WARMUP_BARS + MIN_OBSERVATIONS + 20


class CompareReturnPredictionModelsFromHistoricalDataUseCase:
    """Use case untuk membandingkan beberapa algoritma regresi return dari symbol + rentang tanggal."""

    def __init__(
        self,
        get_historical_market_data_use_case: GetHistoricalMarketDataUseCase,
        compare_return_prediction_models_use_case: CompareReturnPredictionModelsUseCase | None = None,
    ) -> None:
        self._get_historical_market_data_use_case = get_historical_market_data_use_case
        self._compare_use_case = (
            compare_return_prediction_models_use_case or CompareReturnPredictionModelsUseCase()
        )

    async def execute(
        self, input_data: CompareReturnPredictionModelsFromHistoricalDataInput
    ) -> CompareReturnPredictionModelsFromHistoricalDataOutput:
        try:
            historical_result = await self._get_historical_market_data_use_case.execute(
                GetHistoricalPricesInput(
                    symbol=input_data.symbol,
                    start_date=input_data.start_date,
                    end_date=input_data.end_date,
                )
            )
        except DomainError as exc:
            return CompareReturnPredictionModelsFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=0,
            )

        bars = historical_result.bars
        if len(bars) < _MIN_RAW_OBSERVATIONS:
            return CompareReturnPredictionModelsFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"Only {len(bars)} historical observation(s) available for "
                    f"{input_data.symbol} in the requested range -- at least "
                    f"{_MIN_RAW_OBSERVATIONS} are required for model comparison "
                    "(feature warm-up + minimum training observations)."
                ),
                observations_used=len(bars),
            )

        prices = pd.Series([float(b.close) for b in bars])

        features_df = SignalFeatureEngineeringService.build_features(prices)[FEATURE_COLUMNS]
        target = prices.pct_change(input_data.prediction_horizon).shift(
            -input_data.prediction_horizon
        )

        valid_index = features_df.dropna().index.intersection(target.dropna().index)
        aligned_features = features_df.loc[valid_index]
        aligned_target = target.loc[valid_index]

        if len(aligned_features) < MIN_OBSERVATIONS:
            return CompareReturnPredictionModelsFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"Only {len(aligned_features)} observation(s) remain for "
                    f"{input_data.symbol} after feature warm-up and target horizon -- "
                    f"at least {MIN_OBSERVATIONS} are required."
                ),
                observations_used=len(bars),
            )

        try:
            result = self._compare_use_case.execute(
                CompareReturnPredictionModelsInput(
                    features=aligned_features.to_numpy().tolist(),
                    target_returns=aligned_target.to_numpy().tolist(),
                    test_size_ratio=input_data.test_size_ratio,
                    feature_names=FEATURE_COLUMNS,
                    model_types=input_data.model_types,
                    tune_hyperparameters=input_data.tune_hyperparameters,
                )
            )
        except MLDatasetValidationError as exc:
            return CompareReturnPredictionModelsFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=len(bars),
            )

        return CompareReturnPredictionModelsFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=result,
            reason=None,
            observations_used=len(bars),
        )
