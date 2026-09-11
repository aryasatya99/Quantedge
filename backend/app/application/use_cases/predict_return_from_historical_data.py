"""
Use Case: PredictReturnFromHistoricalDataUseCase

Titik integrasi ML Return Prediction (regresi) <-> Historical Market
Data infra. TIDAK ADA model/algoritma ML baru di sini -- use case ini
HANYA: (1) mengambil harga historis lewat GetHistoricalMarketDataUseCase
yang SUDAH ADA (reuse penuh, infra yang sama dipakai CAPM/Fama-French/
Backtest/Research historical), (2) membangun fitur (X) lewat
SignalFeatureEngineeringService.build_features yang SUDAH ADA (dipakai
ML Signal Engine, backward-looking murni -- baris [i] HANYA memakai
data sampai index [i], TIDAK PERNAH data masa depan), (3) membangun
target (y) berupa CONTINUOUS future return, lalu (4) memanggil
PredictReturnUseCase/ReturnPredictionService yang SUDAH ADA APA ADANYA
-- SAMA PERSIS dengan alur raw-array POST /ml/return-prediction, hanya
sumber fitur/target-nya berbeda.

KENAPA TARGET DIBANGUN DI SINI (BUKAN REUSE
SignalFeatureEngineeringService.build_target): build_target yang sudah
ada menghasilkan LABEL BINER (1 kalau future_return > 0, else 0) --
cocok untuk ML Signal Engine (klasifikasi arah), TAPI TIDAK COCOK untuk
regresi return kontinu (tugas milestone ini secara eksplisit melarang
reuse target klasifikasi untuk regresi). Target di sini memakai rumus
continuous return YANG SAMA PERSIS yang didokumentasikan oleh
SignalFeatureEngineeringService.build_target SEBELUM di-threshold jadi
biner (`prices.pct_change(horizon).shift(-horizon)`) -- BUKAN
konvensi return baru, hanya melewati langkah thresholding yang tidak
relevan untuk regresi. Baris tanpa "masa depan" yang cukup (horizon
terakhir) tetap NaN dan di-drop eksplisit di sini -- SAMA PERSIS
prinsip anti-leakage yang sudah didokumentasikan services tersebut.

FITUR (X) di baris [i] TIDAK PERNAH memakai data > index [i] --
SignalFeatureEngineeringService.build_features murni rolling/backward
(pct_change/rolling/shift POSITIF, TIDAK ADA shift negatif di sisi
fitur). TARGET (y) di baris [i] memakai data future (index [i+horizon])
HANYA untuk label, TIDAK PERNAH bocor ke matriks fitur X -- X dan y
dibangun dari deret harga yang SAMA tapi lewat fungsi yang BERBEDA,
alignment index dilakukan lewat pandas index intersection setelah
dropna() masing-masing (lihat kode), bukan concat manual yang rawan
salah geser.

Kegagalan resolusi historis (mis. Massive rate limit/auth/network,
symbol tidak valid, observasi kurang setelah dropna) TIDAK melempar
exception -- dikembalikan sebagai status UNAVAILABLE + reason yang
jelas, konsisten dengan pola CAPM/Fama-French/Backtest/Research
historical-data use case yang sudah ada.
"""

import pandas as pd

from app.application.dto.historical_market_data_dto import GetHistoricalPricesInput
from app.application.dto.ml_dto import (
    PredictReturnFromHistoricalDataInput,
    PredictReturnFromHistoricalDataOutput,
    PredictReturnInput,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.application.use_cases.predict_return import PredictReturnUseCase
from app.domain.exceptions.domain_exceptions import DomainError, MLDatasetValidationError
from app.domain.services.ml.return_prediction_service import MIN_OBSERVATIONS
from app.domain.services.ml.signal_feature_engineering_service import (
    FEATURE_COLUMNS,
    SignalFeatureEngineeringService,
)
from app.domain.value_objects.analysis_availability import AnalysisAvailability

# rolling window terpanjang yang dipakai SignalFeatureEngineeringService
# (sma_50_ratio) + buffer supaya cukup baris NON-NaN tersisa setelah
# warm-up rolling window DAN horizon target -- sama filosofi buffer
# dengan _LOOKBACK_BUFFER pada BacktestStrategyFromHistoricalDataUseCase.
_FEATURE_WARMUP_BARS = 50
_MIN_RAW_OBSERVATIONS = _FEATURE_WARMUP_BARS + MIN_OBSERVATIONS + 20


class PredictReturnFromHistoricalDataUseCase:
    """Use case untuk melatih model regresi return dari symbol + rentang tanggal."""

    def __init__(
        self,
        get_historical_market_data_use_case: GetHistoricalMarketDataUseCase,
        predict_return_use_case: PredictReturnUseCase | None = None,
    ) -> None:
        self._get_historical_market_data_use_case = get_historical_market_data_use_case
        self._predict_return_use_case = predict_return_use_case or PredictReturnUseCase()

    async def execute(
        self, input_data: PredictReturnFromHistoricalDataInput
    ) -> PredictReturnFromHistoricalDataOutput:
        try:
            historical_result = await self._get_historical_market_data_use_case.execute(
                GetHistoricalPricesInput(
                    symbol=input_data.symbol,
                    start_date=input_data.start_date,
                    end_date=input_data.end_date,
                )
            )
        except DomainError as exc:
            return PredictReturnFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=0,
            )

        bars = historical_result.bars
        if len(bars) < _MIN_RAW_OBSERVATIONS:
            return PredictReturnFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=(
                    f"Only {len(bars)} historical observation(s) available for "
                    f"{input_data.symbol} in the requested range -- at least "
                    f"{_MIN_RAW_OBSERVATIONS} are required for return prediction "
                    "(feature warm-up + minimum training observations)."
                ),
                observations_used=len(bars),
            )

        prices = pd.Series([float(b.close) for b in bars])

        features_df = SignalFeatureEngineeringService.build_features(prices)[FEATURE_COLUMNS]
        # Target kontinu (BUKAN label biner build_target) -- lihat
        # docstring modul untuk penjelasan lengkap kenapa rumus ini
        # dipakai APA ADANYA alih-alih reuse build_target.
        target = prices.pct_change(input_data.prediction_horizon).shift(
            -input_data.prediction_horizon
        )

        # Baris valid HANYA yang fitur maupun target-nya non-NaN --
        # warm-up rolling window (awal) dan horizon target (akhir)
        # di-drop eksplisit, TIDAK PERNAH diisi/interpolasi.
        valid_index = features_df.dropna().index.intersection(target.dropna().index)
        aligned_features = features_df.loc[valid_index]
        aligned_target = target.loc[valid_index]

        if len(aligned_features) < MIN_OBSERVATIONS:
            return PredictReturnFromHistoricalDataOutput(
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
            result = self._predict_return_use_case.execute(
                PredictReturnInput(
                    features=aligned_features.to_numpy().tolist(),
                    target_returns=aligned_target.to_numpy().tolist(),
                    test_size_ratio=input_data.test_size_ratio,
                    feature_names=FEATURE_COLUMNS,
                    model_type=input_data.model_type,
                    tune_hyperparameters=input_data.tune_hyperparameters,
                )
            )
        except MLDatasetValidationError as exc:
            return PredictReturnFromHistoricalDataOutput(
                status=AnalysisAvailability.UNAVAILABLE,
                result=None,
                reason=str(exc),
                observations_used=len(bars),
            )

        return PredictReturnFromHistoricalDataOutput(
            status=AnalysisAvailability.AVAILABLE,
            result=result,
            reason=None,
            observations_used=len(bars),
        )
