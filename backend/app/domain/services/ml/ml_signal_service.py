"""
Domain Service: MLSignalService

Memetakan probabilitas model (P(harga naik)) menjadi MLSignalType
(BUY/HOLD/SELL) lewat dua threshold -- fungsi PURE, tidak ada I/O,
tidak menyentuh model ML sama sekali. Probability SELALU diteruskan
apa adanya ke MLSignal -- TIDAK PERNAH dipresentasikan sebagai
kepastian (lihat brief task Step 6).
"""

from datetime import datetime, timezone

from app.domain.entities.ml_signal import MLSignal, MLSignalType
from app.domain.exceptions.domain_exceptions import MLDatasetValidationError

DEFAULT_BUY_THRESHOLD = 0.6
DEFAULT_SELL_THRESHOLD = 0.4


class MLSignalService:
    """Domain service pure untuk memetakan probabilitas model menjadi MLSignal."""

    @staticmethod
    def generate_signal(
        symbol: str,
        probability_up: float,
        model_name: str,
        model_version: str,
        buy_threshold: float = DEFAULT_BUY_THRESHOLD,
        sell_threshold: float = DEFAULT_SELL_THRESHOLD,
    ) -> MLSignal:
        if not 0.0 <= probability_up <= 1.0:
            raise MLDatasetValidationError(
                f"probability_up harus di rentang [0, 1], didapat: {probability_up}"
            )
        if not 0.0 <= sell_threshold < buy_threshold <= 1.0:
            raise MLDatasetValidationError(
                f"Threshold tidak valid: sell_threshold ({sell_threshold}) harus < "
                f"buy_threshold ({buy_threshold}), keduanya di rentang [0, 1]."
            )

        if probability_up >= buy_threshold:
            signal = MLSignalType.BUY
        elif probability_up <= sell_threshold:
            signal = MLSignalType.SELL
        else:
            signal = MLSignalType.HOLD

        return MLSignal(
            symbol=symbol,
            signal=signal,
            probability=probability_up,
            model_name=model_name,
            model_version=model_version,
            generated_at=datetime.now(timezone.utc),
        )
