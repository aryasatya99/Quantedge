"""
Dependency Injection: ML Signal Engine Use Cases
"""

from fastapi import Depends

from app.application.use_cases.compare_ml_strategy_to_baseline_from_historical_data import (
    CompareMlStrategyToBaselineFromHistoricalDataUseCase,
)
from app.application.use_cases.compare_return_prediction_models import (
    CompareReturnPredictionModelsUseCase,
)
from app.application.use_cases.compare_return_prediction_models_from_historical_data import (
    CompareReturnPredictionModelsFromHistoricalDataUseCase,
)
from app.application.use_cases.generate_ml_signal import GenerateMLSignalUseCase
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.get_ml_model_detail import GetMLModelDetailUseCase
from app.application.use_cases.list_ml_models import ListMLModelsUseCase
from app.application.use_cases.predict_return_from_historical_data import (
    PredictReturnFromHistoricalDataUseCase,
)
from app.application.use_cases.resolve_historical_ml_features import (
    ResolveHistoricalMlFeaturesUseCase,
)
from app.application.use_cases.run_return_prediction_walk_forward_backtest_from_historical_data import (
    RunReturnPredictionWalkForwardBacktestFromHistoricalDataUseCase,
)
from app.application.use_cases.train_ml_model import TrainMLModelUseCase
from app.infrastructure.ml.in_memory_ml_model_repository import InMemoryMLModelRepository
from app.presentation.dependencies.historical_market_data_dependencies import (
    get_historical_market_data_use_case,
)

# Repository tunggal (in-process, lihat InMemoryMLModelRepository untuk
# batasan lengkapnya) -- singleton per proses supaya model yang
# dilatih lewat POST /ml/train bisa dipakai POST /ml/signal tanpa
# retraining, sama pola singleton-nya dengan
# _historical_market_data_provider di historical_market_data_dependencies.py.
_ml_model_repository = InMemoryMLModelRepository()


async def get_train_ml_model_use_case() -> TrainMLModelUseCase:
    return TrainMLModelUseCase(_ml_model_repository)


async def get_generate_ml_signal_use_case() -> GenerateMLSignalUseCase:
    return GenerateMLSignalUseCase(_ml_model_repository)


async def get_list_ml_models_use_case() -> ListMLModelsUseCase:
    return ListMLModelsUseCase(_ml_model_repository)


async def get_ml_model_detail_use_case() -> GetMLModelDetailUseCase:
    return GetMLModelDetailUseCase(_ml_model_repository)


async def get_predict_return_from_historical_data_use_case(
    historical_market_data_use_case: GetHistoricalMarketDataUseCase = Depends(
        get_historical_market_data_use_case
    ),
) -> PredictReturnFromHistoricalDataUseCase:
    return PredictReturnFromHistoricalDataUseCase(historical_market_data_use_case)


async def get_resolve_historical_ml_features_use_case(
    historical_market_data_use_case: GetHistoricalMarketDataUseCase = Depends(
        get_historical_market_data_use_case
    ),
) -> ResolveHistoricalMlFeaturesUseCase:
    return ResolveHistoricalMlFeaturesUseCase(historical_market_data_use_case)


async def get_run_return_prediction_walk_forward_backtest_from_historical_data_use_case(
    resolve_historical_ml_features_use_case: ResolveHistoricalMlFeaturesUseCase = Depends(
        get_resolve_historical_ml_features_use_case
    ),
) -> RunReturnPredictionWalkForwardBacktestFromHistoricalDataUseCase:
    return RunReturnPredictionWalkForwardBacktestFromHistoricalDataUseCase(
        resolve_historical_ml_features_use_case
    )


async def get_compare_ml_strategy_to_baseline_from_historical_data_use_case(
    resolve_historical_ml_features_use_case: ResolveHistoricalMlFeaturesUseCase = Depends(
        get_resolve_historical_ml_features_use_case
    ),
) -> CompareMlStrategyToBaselineFromHistoricalDataUseCase:
    return CompareMlStrategyToBaselineFromHistoricalDataUseCase(
        resolve_historical_ml_features_use_case
    )


async def get_compare_return_prediction_models_use_case() -> CompareReturnPredictionModelsUseCase:
    return CompareReturnPredictionModelsUseCase()


async def get_compare_return_prediction_models_from_historical_data_use_case(
    historical_market_data_use_case: GetHistoricalMarketDataUseCase = Depends(
        get_historical_market_data_use_case
    ),
) -> CompareReturnPredictionModelsFromHistoricalDataUseCase:
    return CompareReturnPredictionModelsFromHistoricalDataUseCase(historical_market_data_use_case)
