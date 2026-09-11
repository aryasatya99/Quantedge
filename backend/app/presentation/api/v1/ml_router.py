"""
Presentation Layer: ML Router
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

from app.application.dto.ml_dto import (
    CompareReturnPredictionModelsFromHistoricalDataInput,
    CompareReturnPredictionModelsInput,
    PredictPriceDirectionInput,
    PredictReturnFromHistoricalDataInput,
    PredictReturnInput,
)
from app.application.dto.ml_return_prediction_walk_forward_dto import (
    RunReturnPredictionWalkForwardBacktestFromHistoricalDataInput,
    RunReturnPredictionWalkForwardBacktestInput,
)
from app.application.dto.ml_strategy_comparison_dto import (
    CompareMlStrategyToBaselineFromHistoricalDataInput,
    CompareMlStrategyToBaselineInput,
)
from app.application.dto.ml_signal_dto import GenerateMLSignalInput, TrainMLModelInput
from app.application.dto.ml_walk_forward_dto import RunMLWalkForwardBacktestInput
from app.application.dto.ml_walk_forward_run_dto import SaveMLWalkForwardRunInput
from app.application.use_cases.delete_ml_walk_forward_run import DeleteMLWalkForwardRunUseCase
from app.application.use_cases.generate_ml_signal import GenerateMLSignalUseCase
from app.application.use_cases.get_ml_model_detail import GetMLModelDetailUseCase
from app.application.use_cases.get_ml_walk_forward_run import (
    GetMLWalkForwardRunUseCase,
    ListMLWalkForwardRunsUseCase,
)
from app.application.use_cases.list_ml_models import ListMLModelsUseCase
from app.application.use_cases.predict_price_direction import PredictPriceDirectionUseCase
from app.application.use_cases.compare_ml_strategy_to_baseline_from_historical_data import (
    CompareMlStrategyToBaselineFromHistoricalDataUseCase,
)
from app.application.use_cases.compare_return_prediction_models import (
    CompareReturnPredictionModelsUseCase,
)
from app.application.use_cases.compare_return_prediction_models_from_historical_data import (
    CompareReturnPredictionModelsFromHistoricalDataUseCase,
)
from app.application.use_cases.predict_return import PredictReturnUseCase
from app.application.use_cases.predict_return_from_historical_data import (
    PredictReturnFromHistoricalDataUseCase,
)
from app.application.use_cases.run_return_prediction_walk_forward_backtest_from_historical_data import (
    RunReturnPredictionWalkForwardBacktestFromHistoricalDataUseCase,
)
from app.application.use_cases.compare_ml_strategy_to_baseline import (
    CompareMlStrategyToBaselineUseCase,
)
from app.application.use_cases.run_return_prediction_walk_forward_backtest import (
    RunReturnPredictionWalkForwardBacktestUseCase,
)
from app.application.use_cases.run_ml_walk_forward_backtest import (
    RunMLWalkForwardBacktestUseCase,
)
from app.application.use_cases.save_ml_walk_forward_run import SaveMLWalkForwardRunUseCase
from app.application.use_cases.train_ml_model import TrainMLModelUseCase
from app.domain.exceptions.domain_exceptions import (
    MLDatasetValidationError,
    MLWalkForwardRunNotFoundError,
    ModelNotTrainedError,
    UnauthorizedMLWalkForwardRunAccessError,
)
from app.presentation.dependencies.current_user_dependency import get_current_user_id
from app.presentation.dependencies.rate_limit_dependencies import (
    rate_limit_ml_model_info,
    rate_limit_ml_signal,
    rate_limit_ml_train,
    rate_limit_ml_walk_forward,
    rate_limit_ml_walk_forward_save,
)
from app.presentation.schemas.ml_return_prediction_walk_forward_schema import (
    RunReturnPredictionWalkForwardBacktestHistoricalRequestSchema,
    RunReturnPredictionWalkForwardBacktestHistoricalResponseSchema,
    RunReturnPredictionWalkForwardBacktestRequestSchema,
    RunReturnPredictionWalkForwardBacktestResponseSchema,
)
from app.presentation.schemas.ml_strategy_comparison_schema import (
    CompareMlStrategyToBaselineHistoricalRequestSchema,
    CompareMlStrategyToBaselineHistoricalResponseSchema,
    CompareMlStrategyToBaselineRequestSchema,
    CompareMlStrategyToBaselineResponseSchema,
)
from app.presentation.dependencies.ml_dependencies import (
    get_compare_ml_strategy_to_baseline_from_historical_data_use_case,
    get_compare_return_prediction_models_from_historical_data_use_case,
    get_generate_ml_signal_use_case,
    get_list_ml_models_use_case,
    get_ml_model_detail_use_case,
    get_predict_return_from_historical_data_use_case,
    get_run_return_prediction_walk_forward_backtest_from_historical_data_use_case,
    get_train_ml_model_use_case,
)
from app.presentation.dependencies.ml_walk_forward_dependencies import (
    get_run_ml_walk_forward_backtest_use_case,
)
from app.presentation.dependencies.ml_walk_forward_run_dependencies import (
    get_delete_ml_walk_forward_run_use_case,
    get_get_ml_walk_forward_run_use_case,
    get_list_ml_walk_forward_runs_use_case,
    get_save_ml_walk_forward_run_use_case,
)
from app.presentation.schemas.ml_schema import (
    CompareReturnPredictionModelsHistoricalRequestSchema,
    CompareReturnPredictionModelsHistoricalResponseSchema,
    CompareReturnPredictionModelsRequestSchema,
    CompareReturnPredictionModelsResponseSchema,
    PredictPriceDirectionRequestSchema,
    PredictPriceDirectionResponseSchema,
    PredictReturnHistoricalRequestSchema,
    PredictReturnHistoricalResponseSchema,
    PredictReturnRequestSchema,
    PredictReturnResponseSchema,
)
from app.presentation.schemas.ml_signal_schema import (
    GenerateMLSignalRequestSchema,
    GenerateMLSignalResponseSchema,
    MLModelDetailResponseSchema,
    MLModelMetricsSchema,
    MLModelParametersSchema,
    MLModelSummaryResponseSchema,
    TrainMLModelRequestSchema,
    TrainMLModelResponseSchema,
)
from app.presentation.schemas.ml_walk_forward_run_schema import (
    MessageResponseSchema,
    MLWalkForwardRunResponseSchema,
    SaveMLWalkForwardRunRequestSchema,
)
from app.presentation.schemas.ml_walk_forward_schema import (
    RunMLWalkForwardBacktestRequestSchema,
    RunMLWalkForwardBacktestResponseSchema,
)

router = APIRouter(prefix="/ml", tags=["Machine Learning"])


@router.post(
    "/predict-direction",
    response_model=PredictPriceDirectionResponseSchema,
    dependencies=[Depends(rate_limit_ml_train)],
)
def predict_price_direction(
    request: PredictPriceDirectionRequestSchema,
) -> PredictPriceDirectionResponseSchema:
    """Melatih model XGBoost untuk memprediksi arah harga hari berikutnya."""
    use_case = PredictPriceDirectionUseCase()
    result = use_case.execute(PredictPriceDirectionInput(
        prices=request.prices,
        test_size_ratio=request.test_size_ratio,
    ))
    return PredictPriceDirectionResponseSchema(**result.__dict__)


@router.post(
    "/return-prediction",
    response_model=PredictReturnResponseSchema,
    dependencies=[Depends(rate_limit_ml_train)],
)
def predict_return(request: PredictReturnRequestSchema) -> PredictReturnResponseSchema:
    """
    Melatih model regresi XGBoost (XGBRegressor) untuk memprediksi
    NILAI return kontinu (beda dari POST /ml/predict-direction & POST
    /ml/train yang memprediksi ARAH naik/turun) -- chronological
    train/test split (observasi awal untuk training, observasi akhir
    untuk evaluasi out-of-sample), TIDAK PERNAH random split. Fitur
    (X) & target return (y) disediakan LANGSUNG oleh caller -- TIDAK
    ADA feature engineering atau fetch data historis apa pun di sini.
    """
    try:
        use_case = PredictReturnUseCase()
        result = use_case.execute(PredictReturnInput(
            features=request.features,
            target_returns=request.target_returns,
            test_size_ratio=request.test_size_ratio,
            feature_names=request.feature_names,
            model_type=request.model_type,
            tune_hyperparameters=request.tune_hyperparameters,
        ))
    except MLDatasetValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return PredictReturnResponseSchema(**result.__dict__)


@router.post(
    "/return-prediction/historical",
    response_model=PredictReturnHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_ml_train)],
)
async def predict_return_from_historical_data(
    request: PredictReturnHistoricalRequestSchema,
    use_case: PredictReturnFromHistoricalDataUseCase = Depends(
        get_predict_return_from_historical_data_use_case
    ),
) -> PredictReturnHistoricalResponseSchema:
    """
    Melatih model regresi return dari symbol + rentang tanggal (bukan
    features/target_returns mentah) -- meresolusi harga historis lewat
    Historical Market Data infra yang sudah ada (SAMA PERSIS dipakai
    CAPM/Fama-French/Backtest/Research historical), membangun fitur
    lewat SignalFeatureEngineeringService yang SUDAH ADA (dipakai ML
    Signal Engine, backward-looking murni), dan target berupa
    continuous future return (BUKAN label biner klasifikasi) -- lihat
    PredictReturnFromHistoricalDataUseCase untuk detail lengkap
    pencegahan look-ahead bias. Publik (tanpa autentikasi), konsisten
    dengan endpoint raw-array yang sudah ada.

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    historis gagal diresolusi atau observasi tidak cukup (setelah
    warm-up fitur & horizon target).
    """
    output = await use_case.execute(
        PredictReturnFromHistoricalDataInput(
            symbol=request.symbol,
            start_date=request.start_date,
            end_date=request.end_date,
            prediction_horizon=request.prediction_horizon,
            test_size_ratio=request.test_size_ratio,
            model_type=request.model_type,
            tune_hyperparameters=request.tune_hyperparameters,
        )
    )
    return PredictReturnHistoricalResponseSchema(
        status=output.status,
        result=PredictReturnResponseSchema(**output.result.__dict__) if output.result else None,
        reason=output.reason,
        observations_used=output.observations_used,
    )


@router.post(
    "/return-prediction/walk-forward",
    response_model=RunReturnPredictionWalkForwardBacktestResponseSchema,
    dependencies=[Depends(rate_limit_ml_walk_forward)],
)
async def run_return_prediction_walk_forward_backtest(
    request: RunReturnPredictionWalkForwardBacktestRequestSchema,
) -> RunReturnPredictionWalkForwardBacktestResponseSchema:
    """
    Menjalankan ML return-prediction walk-forward (regresi XGBoost,
    chronological retraining periodik, TANPA look-ahead bias -- lihat
    ReturnPredictionWalkForwardService) lalu mengalirkan sinyal yang
    dihasilkan (predicted_return > threshold -> long) ke
    BacktestingService yang SUDAH ADA -- TIDAK ADA engine backtesting
    kedua. Raw-array (`features` + `prices` disuplai caller LANGSUNG,
    BUKAN dari Historical Market Data infra -- TIDAK ADA fitur/data
    yang dikarang).
    """
    try:
        use_case = RunReturnPredictionWalkForwardBacktestUseCase()
        result = await use_case.execute(
            RunReturnPredictionWalkForwardBacktestInput(
                features=request.features,
                prices=request.prices,
                training_window=request.training_window,
                prediction_horizon=request.prediction_horizon,
                retrain_every=request.retrain_every,
                min_training_observations=request.min_training_observations,
                window_mode=request.window_mode,
                threshold=request.threshold,
                initial_capital=request.initial_capital,
                transaction_cost_pct=request.transaction_cost_pct,
                slippage_pct=request.slippage_pct,
                feature_names=request.feature_names,
                include_trades=request.include_trades,
            )
        )
    except MLDatasetValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return RunReturnPredictionWalkForwardBacktestResponseSchema(**result.__dict__)


@router.post(
    "/return-prediction/walk-forward/historical",
    response_model=RunReturnPredictionWalkForwardBacktestHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_ml_walk_forward)],
)
async def run_return_prediction_walk_forward_backtest_from_historical_data(
    request: RunReturnPredictionWalkForwardBacktestHistoricalRequestSchema,
    use_case: RunReturnPredictionWalkForwardBacktestFromHistoricalDataUseCase = Depends(
        get_run_return_prediction_walk_forward_backtest_from_historical_data_use_case
    ),
) -> RunReturnPredictionWalkForwardBacktestHistoricalResponseSchema:
    """
    Menjalankan ML return-prediction walk-forward dari symbol +
    rentang tanggal (bukan features/prices mentah) -- meresolusi harga
    historis & fitur lewat ResolveHistoricalMlFeaturesUseCase (SAMA
    infra dipakai POST /ml/return-prediction/historical), lalu
    memanggil RunReturnPredictionWalkForwardBacktestUseCase yang SAMA
    PERSIS dengan POST /ml/return-prediction/walk-forward. Publik
    (tanpa autentikasi), konsisten dengan endpoint raw-array yang
    sudah ada.

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    historis gagal diresolusi atau observasi tidak cukup.
    """
    output = await use_case.execute(
        RunReturnPredictionWalkForwardBacktestFromHistoricalDataInput(
            symbol=request.symbol,
            start_date=request.start_date,
            end_date=request.end_date,
            training_window=request.training_window,
            prediction_horizon=request.prediction_horizon,
            retrain_every=request.retrain_every,
            min_training_observations=request.min_training_observations,
            window_mode=request.window_mode,
            threshold=request.threshold,
            initial_capital=request.initial_capital,
            transaction_cost_pct=request.transaction_cost_pct,
            slippage_pct=request.slippage_pct,
            include_trades=request.include_trades,
        )
    )
    return RunReturnPredictionWalkForwardBacktestHistoricalResponseSchema(
        status=output.status,
        result=RunReturnPredictionWalkForwardBacktestResponseSchema(**output.result.__dict__)
        if output.result
        else None,
        reason=output.reason,
        observations_used=output.observations_used,
    )


@router.post(
    "/return-prediction/compare",
    response_model=CompareMlStrategyToBaselineResponseSchema,
    dependencies=[Depends(rate_limit_ml_walk_forward)],
)
async def compare_ml_strategy_to_baseline(
    request: CompareMlStrategyToBaselineRequestSchema,
) -> CompareMlStrategyToBaselineResponseSchema:
    """
    Membandingkan performa ML return-prediction walk-forward strategy
    (lihat POST /ml/return-prediction/walk-forward, dipanggil APA
    ADANYA -- SATU kali walk-forward + SATU kali backtest, TIDAK
    diulang) terhadap baseline Buy & Hold pada PERIODE OUT-OF-SAMPLE,
    initial_capital, transaction_cost_pct, & slippage_pct YANG SAMA
    PERSIS -- KEDUANYA dievaluasi lewat BacktestingService yang SUDAH
    ADA (TIDAK ADA engine backtesting kedua). Raw-array (`features` +
    `prices` disuplai caller LANGSUNG, TIDAK ADA data yang dikarang).
    """
    try:
        use_case = CompareMlStrategyToBaselineUseCase()
        result = await use_case.execute(
            CompareMlStrategyToBaselineInput(
                features=request.features,
                prices=request.prices,
                training_window=request.training_window,
                prediction_horizon=request.prediction_horizon,
                retrain_every=request.retrain_every,
                min_training_observations=request.min_training_observations,
                window_mode=request.window_mode,
                threshold=request.threshold,
                initial_capital=request.initial_capital,
                transaction_cost_pct=request.transaction_cost_pct,
                slippage_pct=request.slippage_pct,
                feature_names=request.feature_names,
                include_trades=request.include_trades,
            )
        )
    except MLDatasetValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return CompareMlStrategyToBaselineResponseSchema(**result.__dict__)


@router.post(
    "/return-prediction/compare/historical",
    response_model=CompareMlStrategyToBaselineHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_ml_walk_forward)],
)
async def compare_ml_strategy_to_baseline_from_historical_data(
    request: CompareMlStrategyToBaselineHistoricalRequestSchema,
    use_case: CompareMlStrategyToBaselineFromHistoricalDataUseCase = Depends(
        get_compare_ml_strategy_to_baseline_from_historical_data_use_case
    ),
) -> CompareMlStrategyToBaselineHistoricalResponseSchema:
    """
    Membandingkan ML return-prediction walk-forward strategy vs
    baseline Buy & Hold dari symbol + rentang tanggal (bukan
    features/prices mentah) -- meresolusi harga historis & fitur SATU
    KALI lewat ResolveHistoricalMlFeaturesUseCase (SAMA persis dipakai
    POST /ml/return-prediction/walk-forward/historical), lalu
    memanggil CompareMlStrategyToBaselineUseCase yang SAMA PERSIS
    dengan POST /ml/return-prediction/compare -- SATU konfigurasi
    (symbol/periode/cost/slippage) dipakai KEDUA sisi (ML & Buy &
    Hold), menjamin perbandingan yang adil. Publik (tanpa
    autentikasi), konsisten dengan endpoint raw-array yang sudah ada.

    Mengembalikan status UNAVAILABLE (bukan error 5xx) kalau data
    historis gagal diresolusi atau observasi tidak cukup.
    """
    output = await use_case.execute(
        CompareMlStrategyToBaselineFromHistoricalDataInput(
            symbol=request.symbol,
            start_date=request.start_date,
            end_date=request.end_date,
            training_window=request.training_window,
            prediction_horizon=request.prediction_horizon,
            retrain_every=request.retrain_every,
            min_training_observations=request.min_training_observations,
            window_mode=request.window_mode,
            threshold=request.threshold,
            initial_capital=request.initial_capital,
            transaction_cost_pct=request.transaction_cost_pct,
            slippage_pct=request.slippage_pct,
            include_trades=request.include_trades,
        )
    )
    return CompareMlStrategyToBaselineHistoricalResponseSchema(
        status=output.status,
        result=CompareMlStrategyToBaselineResponseSchema(**output.result.__dict__)
        if output.result
        else None,
        reason=output.reason,
        observations_used=output.observations_used,
    )


@router.post(
    "/return-prediction/model-comparison",
    response_model=CompareReturnPredictionModelsResponseSchema,
    dependencies=[Depends(rate_limit_ml_train)],
)
def compare_return_prediction_models(
    request: CompareReturnPredictionModelsRequestSchema,
) -> CompareReturnPredictionModelsResponseSchema:
    """
    Milestone 13 -- membandingkan BEBERAPA algoritma regresi return
    (mis. xgboost vs random_forest) pada features (X)/target_returns
    (y)/test_size_ratio/chronological split yang IDENTIK -- BEDA dari
    POST /ml/return-prediction/compare (yang membandingkan strategy
    backtest P&L ML vs Buy & Hold, bukan metrik prediktif algoritma).
    Setiap model dilatih & dievaluasi lewat ReturnPredictionService
    yang SUDAH ADA (APA ADANYA), TIDAK ADA engine ML kedua.
    """
    try:
        use_case = CompareReturnPredictionModelsUseCase()
        result = use_case.execute(
            CompareReturnPredictionModelsInput(
                features=request.features,
                target_returns=request.target_returns,
                test_size_ratio=request.test_size_ratio,
                feature_names=request.feature_names,
                model_types=tuple(request.model_types),
                tune_hyperparameters=request.tune_hyperparameters,
            )
        )
    except MLDatasetValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return CompareReturnPredictionModelsResponseSchema(
        results=[PredictReturnResponseSchema(**r.__dict__) for r in result.results]
    )


@router.post(
    "/return-prediction/model-comparison/historical",
    response_model=CompareReturnPredictionModelsHistoricalResponseSchema,
    dependencies=[Depends(rate_limit_ml_train)],
)
async def compare_return_prediction_models_from_historical_data(
    request: CompareReturnPredictionModelsHistoricalRequestSchema,
    use_case: CompareReturnPredictionModelsFromHistoricalDataUseCase = Depends(
        get_compare_return_prediction_models_from_historical_data_use_case
    ),
) -> CompareReturnPredictionModelsHistoricalResponseSchema:
    """
    SAMA PERSIS POST /ml/return-prediction/model-comparison, kecuali
    symbol + rentang tanggal (bukan features/target_returns mentah) --
    meresolusi harga historis & fitur SAMA PERSIS alur POST
    /ml/return-prediction/historical. Publik (tanpa autentikasi),
    konsisten dengan endpoint raw-array yang sudah ada. Mengembalikan
    status UNAVAILABLE (bukan error 5xx) kalau data historis gagal
    diresolusi atau observasi tidak cukup.
    """
    output = await use_case.execute(
        CompareReturnPredictionModelsFromHistoricalDataInput(
            symbol=request.symbol,
            start_date=request.start_date,
            end_date=request.end_date,
            prediction_horizon=request.prediction_horizon,
            test_size_ratio=request.test_size_ratio,
            model_types=tuple(request.model_types),
            tune_hyperparameters=request.tune_hyperparameters,
        )
    )
    return CompareReturnPredictionModelsHistoricalResponseSchema(
        status=output.status,
        result=CompareReturnPredictionModelsResponseSchema(
            results=[PredictReturnResponseSchema(**r.__dict__) for r in output.result.results]
        )
        if output.result
        else None,
        reason=output.reason,
        observations_used=output.observations_used,
    )


@router.post(
    "/train", response_model=TrainMLModelResponseSchema, dependencies=[Depends(rate_limit_ml_train)]
)
async def train_ml_model(
    request: TrainMLModelRequestSchema,
    use_case: TrainMLModelUseCase = Depends(get_train_ml_model_use_case),
) -> TrainMLModelResponseSchema:
    """
    Melatih & mengevaluasi model ML Signal Engine (XGBoost, chronological
    split) untuk satu symbol, lalu menyimpannya untuk dipakai POST
    /ml/signal. Data harga dikirim langsung oleh caller (bukan dari
    Historical Market Data infra -- pola input yang sama sejak awal,
    tidak bergantung pada vendor historical data mana yang aktif).
    """
    try:
        result = await use_case.execute(
            TrainMLModelInput(
                symbol=request.symbol,
                prices=request.prices,
                model_name=request.model_name,
                model_version=request.model_version,
                test_size_ratio=request.test_size_ratio,
                horizon=request.horizon,
                buy_threshold=request.buy_threshold,
                sell_threshold=request.sell_threshold,
            )
        )
    except MLDatasetValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return TrainMLModelResponseSchema(**result.__dict__)


@router.post(
    "/signal",
    response_model=GenerateMLSignalResponseSchema,
    dependencies=[Depends(rate_limit_ml_signal)],
)
async def generate_ml_signal(
    request: GenerateMLSignalRequestSchema,
    use_case: GenerateMLSignalUseCase = Depends(get_generate_ml_signal_use_case),
) -> GenerateMLSignalResponseSchema:
    """
    Menghasilkan MLSignal (BUY/HOLD/SELL + probability) untuk satu
    symbol memakai model yang SUDAH dilatih lewat POST /ml/train --
    TIDAK melatih ulang. Mengembalikan 404 jika belum ada model
    tersimpan untuk symbol tersebut.
    """
    try:
        result = await use_case.execute(
            GenerateMLSignalInput(
                symbol=request.symbol,
                prices=request.prices,
                model_name=request.model_name,
            )
        )
    except ModelNotTrainedError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except MLDatasetValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return GenerateMLSignalResponseSchema(**result.__dict__)


@router.get(
    "/models",
    response_model=list[MLModelSummaryResponseSchema],
    dependencies=[Depends(rate_limit_ml_model_info)],
)
async def list_ml_models(
    symbol: str | None = Query(None, max_length=20),
    use_case: ListMLModelsUseCase = Depends(get_list_ml_models_use_case),
) -> list[MLModelSummaryResponseSchema]:
    """
    Model discovery -- mendaftar metadata AMAN (symbol/model_name/
    model_version/trained_at, TIDAK PERNAH objek model) dari model ML
    yang sudah dilatih lewat POST /ml/train. Model bersifat GLOBAL
    (bukan milik user tertentu, lihat MLModelRecord) -- SENGAJA tidak
    memerlukan JWT, konsisten dengan POST /ml/train & POST /ml/signal.
    Dipakai Strategy Builder untuk mengisi picker model_name pada
    operand ML_SIGNAL/ML_PROBABILITY alih-alih mengetik manual.
    `symbol` opsional untuk memfilter hasil ke satu symbol.
    """
    results = await use_case.execute(symbol)
    return [MLModelSummaryResponseSchema(**r.__dict__) for r in results]


@router.get(
    "/models/{symbol}/{model_name}",
    response_model=MLModelDetailResponseSchema,
    dependencies=[Depends(rate_limit_ml_model_info)],
)
async def get_ml_model_detail(
    symbol: str = Path(..., max_length=20, pattern=r"^[A-Za-z0-9:_-]+$"),
    model_name: str = Path(..., max_length=64, pattern=r"^[A-Za-z0-9_-]+$"),
    use_case: GetMLModelDetailUseCase = Depends(get_ml_model_detail_use_case),
) -> MLModelDetailResponseSchema:
    """
    Model detail -- metadata + metrik evaluasi AMAN (accuracy/precision/
    recall/f1/roc_auc, buy/sell threshold) untuk satu model yang sudah
    dilatih lewat POST /ml/train. Model bersifat GLOBAL (bukan milik
    user tertentu) -- SENGAJA tidak memerlukan JWT, konsisten dengan
    GET /ml/models yang sudah ada. `symbol`/`model_name` divalidasi
    lewat whitelist charset (bukan sekadar bounded length) -- menolak
    path-traversal-like/control-character input di lapisan schema
    SEBELUM mencapai domain layer, mengembalikan 422 (bukan 500) untuk
    input yang tidak sesuai whitelist.

    Mengembalikan 404 (bukan detail internal repository apa pun) kalau
    belum ada model yang dilatih untuk (symbol, model_name) tersebut.
    """
    try:
        result = await use_case.execute(symbol, model_name)
    except ModelNotTrainedError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return MLModelDetailResponseSchema(
        symbol=result.symbol,
        model_name=result.model_name,
        model_version=result.model_version,
        trained_at=result.trained_at,
        metrics=MLModelMetricsSchema(
            accuracy=result.accuracy,
            precision=result.precision,
            recall=result.recall,
            f1=result.f1_score,
            roc_auc=result.roc_auc,
        ),
        parameters=MLModelParametersSchema(
            buy_threshold=result.buy_threshold,
            sell_threshold=result.sell_threshold,
        ),
    )


@router.post(
    "/backtest/walk-forward",
    response_model=RunMLWalkForwardBacktestResponseSchema,
    dependencies=[Depends(rate_limit_ml_walk_forward)],
)
async def run_ml_walk_forward_backtest(
    request: RunMLWalkForwardBacktestRequestSchema,
    use_case: RunMLWalkForwardBacktestUseCase = Depends(get_run_ml_walk_forward_backtest_use_case),
) -> RunMLWalkForwardBacktestResponseSchema:
    """
    Menjalankan ML walk-forward backtesting untuk satu symbol + rentang
    tanggal -- melatih ulang model secara periodik HANYA memakai
    observasi yang secara kronologis sudah terjadi, memprediksi
    observasi berikutnya (out-of-sample), lalu menjalankan sinyal yang
    dihasilkan lewat BacktestingService yang sudah ada. Historical
    Market Data infra mengambil harganya (MassiveHistoricalMarketDataProvider
    di production).

    Mengembalikan HTTP 200 dengan status UNAVAILABLE (bukan error 5xx)
    kalau data historis gagal diresolusi (mis. Massive rate limit/auth/
    network), observasi historis tidak cukup, atau konfigurasi
    walk-forward tidak valid untuk data yang tersedia.
    """
    result = await use_case.execute(
        RunMLWalkForwardBacktestInput(
            symbol=request.symbol,
            start_date=request.start_date,
            end_date=request.end_date,
            training_window=request.training_window,
            prediction_horizon=request.prediction_horizon,
            retrain_every=request.retrain_every,
            min_training_observations=request.min_training_observations,
            window_mode=request.window_mode,
            buy_threshold=request.buy_threshold,
            sell_threshold=request.sell_threshold,
            initial_capital=request.initial_capital,
            transaction_cost_pct=request.transaction_cost_pct,
            model_name=request.model_name,
            model_version=request.model_version,
        )
    )
    return RunMLWalkForwardBacktestResponseSchema(**result.__dict__)


@router.post(
    "/backtest/walk-forward/runs",
    response_model=MLWalkForwardRunResponseSchema,
    status_code=status.HTTP_201_CREATED,
)
async def save_ml_walk_forward_run(
    request: SaveMLWalkForwardRunRequestSchema,
    user_id: uuid.UUID = Depends(rate_limit_ml_walk_forward_save),
    use_case: SaveMLWalkForwardRunUseCase = Depends(get_save_ml_walk_forward_run_use_case),
) -> MLWalkForwardRunResponseSchema:
    """
    Menjalankan ML walk-forward backtesting (via RunMLWalkForwardBacktestUseCase
    yang sudah ada -- TIDAK ADA komputasi baru di sini) lalu MENYIMPAN
    hasilnya atas nama user yang sedang login. WAJIB JWT -- berbeda
    dari POST /ml/backtest/walk-forward (stateless, publik), endpoint
    ini menyimpan riwayat run milik user sehingga butuh identitas user
    yang jelas. Run tetap disimpan meskipun status == UNAVAILABLE.
    Rate-limited per user_id (bukan cuma per IP) lewat
    rate_limit_ml_walk_forward_save, kategori limit sama dengan versi
    stateless-nya (RATE_LIMIT_ML_WALK_FORWARD_*) -- endpoint ini
    memanggil komputasi walk-forward yang identik.
    """
    result = await use_case.execute(
        SaveMLWalkForwardRunInput(
            user_id=user_id,
            symbol=request.symbol,
            start_date=request.start_date,
            end_date=request.end_date,
            training_window=request.training_window,
            prediction_horizon=request.prediction_horizon,
            retrain_every=request.retrain_every,
            min_training_observations=request.min_training_observations,
            window_mode=request.window_mode,
            buy_threshold=request.buy_threshold,
            sell_threshold=request.sell_threshold,
            initial_capital=request.initial_capital,
            transaction_cost_pct=request.transaction_cost_pct,
            model_name=request.model_name,
            model_version=request.model_version,
        )
    )
    return MLWalkForwardRunResponseSchema(**result.__dict__)


@router.get("/backtest/walk-forward/runs", response_model=list[MLWalkForwardRunResponseSchema])
async def list_ml_walk_forward_runs(
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: ListMLWalkForwardRunsUseCase = Depends(get_list_ml_walk_forward_runs_use_case),
) -> list[MLWalkForwardRunResponseSchema]:
    """Mengambil seluruh walk-forward run milik user yang sedang login. WAJIB JWT."""
    results = await use_case.execute(user_id)
    return [MLWalkForwardRunResponseSchema(**r.__dict__) for r in results]


@router.get(
    "/backtest/walk-forward/runs/{run_id}", response_model=MLWalkForwardRunResponseSchema
)
async def get_ml_walk_forward_run(
    run_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: GetMLWalkForwardRunUseCase = Depends(get_get_ml_walk_forward_run_use_case),
) -> MLWalkForwardRunResponseSchema:
    """
    Mengambil satu walk-forward run milik user yang sedang login. WAJIB
    JWT + ownership diverifikasi (404/403) sebelum data run apa pun
    dikembalikan -- pola yang SAMA dengan
    BacktestStrategyFromHistoricalDataUseCase (404 kalau run tidak
    ditemukan sama sekali, 403 kalau run ada tapi milik user lain).
    """
    try:
        result = await use_case.execute(run_id, user_id)
    except MLWalkForwardRunNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedMLWalkForwardRunAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    return MLWalkForwardRunResponseSchema(**result.__dict__)


@router.delete("/backtest/walk-forward/runs/{run_id}", response_model=MessageResponseSchema)
async def delete_ml_walk_forward_run(
    run_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    use_case: DeleteMLWalkForwardRunUseCase = Depends(get_delete_ml_walk_forward_run_use_case),
) -> MessageResponseSchema:
    """
    Menghapus satu walk-forward run milik user yang sedang login. WAJIB
    JWT + ownership diverifikasi (404/403) SEBELUM penghapusan apa pun
    terjadi -- pola yang SAMA dengan DeleteStrategyUseCase.
    """
    try:
        await use_case.execute(run_id, user_id)
    except MLWalkForwardRunNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedMLWalkForwardRunAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc

    return MessageResponseSchema(message="Walk-forward run berhasil dihapus")
