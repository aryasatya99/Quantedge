"""
Domain Service: FactorModelService

Engine analisis Generic Factor Model -- REUSE CAPMService.calculate_beta
untuk exposure (Cov(asset,factor)/Var(factor), rumus Beta yang identik
secara matematis untuk factor apapun, bukan cuma "market") alih-alih
mengimplementasikan ulang kalkulasi kovarian. TIDAK ADA engine
kalkulasi finansial baru di sini -- murni orkestrasi + whitelist +
deteksi ketersediaan data.

Kontribusi dihitung dengan pendekatan atribusi factor standar:
contribution_i = exposure_i * mean(factor_returns_i) -- estimasi
seberapa besar factor i "menyumbang" ke return rata-rata portfolio,
berdasarkan sensitivitas (beta) portfolio terhadap factor tersebut.

Deterministic & stateless -- tidak menyentuh FastAPI/database/Flutter
sama sekali, sesuai instruksi arsitektur.
"""

from statistics import mean

import numpy as np

from app.domain.entities.factor_model import (
    FACTOR_CATALOG,
    FACTOR_CATALOG_BY_ID,
    FactorExposure,
    FactorId,
    FactorStatus,
)
from app.domain.exceptions.domain_exceptions import FactorValidationError
from app.domain.services.capm_service import CAPMService

_MIN_DATA_POINTS = 2

_UNAVAILABLE_NO_ASSET_RETURNS = (
    "Portfolio historical return series was not provided -- this application does not "
    "store historical portfolio value snapshots."
)
_UNAVAILABLE_NO_FACTOR_RETURNS = (
    "Required historical return series for this factor was not provided/is not stored "
    "by the application."
)
_UNAVAILABLE_LENGTH_MISMATCH = (
    "Asset return series and factor return series must have the same length."
)
_UNAVAILABLE_INSUFFICIENT_DATA = (
    f"At least {_MIN_DATA_POINTS} data points are required to calculate factor exposure."
)


class FactorModelService:
    """Domain service untuk menganalisis Generic Factor Model terhadap deret return portfolio."""

    @staticmethod
    def list_available_factors():
        return list(FACTOR_CATALOG)

    @staticmethod
    def validate_requested_factors(factor_ids: list[FactorId]) -> None:
        if not factor_ids:
            raise FactorValidationError("At least one factor must be requested")
        if len(factor_ids) > len(FACTOR_CATALOG):
            raise FactorValidationError(
                f"Too many factors requested (max {len(FACTOR_CATALOG)})"
            )
        unknown = [f for f in factor_ids if f not in FACTOR_CATALOG_BY_ID]
        if unknown:
            raise FactorValidationError(f"Unknown factor id(s): {unknown}")

    @staticmethod
    def analyze(
        factor_ids: list[FactorId],
        asset_returns: list[float] | None,
        factor_returns: dict[FactorId, list[float]] | None,
    ) -> list[FactorExposure]:
        """
        Menganalisis satu atau lebih factor. Untuk setiap factor:
        - jika asset_returns/factor_returns tidak tersedia atau tidak
          cukup panjang -> status UNAVAILABLE + reason (bukan angka palsu)
        - jika tersedia -> exposure = CAPMService.calculate_beta(...),
          contribution = exposure * mean(factor return)
        """
        FactorModelService.validate_requested_factors(factor_ids)
        factor_returns = factor_returns or {}

        results = []
        for factor_id in factor_ids:
            definition = FACTOR_CATALOG_BY_ID[factor_id]
            reason = FactorModelService._unavailability_reason(
                factor_id, asset_returns, factor_returns
            )

            if reason is not None:
                results.append(
                    FactorExposure(
                        factor_id=factor_id,
                        name=definition.name,
                        status=FactorStatus.UNAVAILABLE,
                        exposure=None,
                        contribution=None,
                        reason=reason,
                    )
                )
                continue

            this_factor_returns = factor_returns[factor_id]
            exposure = CAPMService.calculate_beta(asset_returns, this_factor_returns)
            contribution = exposure * mean(this_factor_returns)

            if not np.isfinite(exposure) or not np.isfinite(contribution):
                results.append(
                    FactorExposure(
                        factor_id=factor_id,
                        name=definition.name,
                        status=FactorStatus.UNAVAILABLE,
                        exposure=None,
                        contribution=None,
                        reason="Factor exposure could not be calculated reliably from the "
                        "provided data (e.g. zero-variance factor returns).",
                    )
                )
                continue

            results.append(
                FactorExposure(
                    factor_id=factor_id,
                    name=definition.name,
                    status=FactorStatus.AVAILABLE,
                    exposure=exposure,
                    contribution=contribution,
                    reason=None,
                )
            )

        return results

    @staticmethod
    def _unavailability_reason(
        factor_id: FactorId,
        asset_returns: list[float] | None,
        factor_returns: dict[FactorId, list[float]],
    ) -> str | None:
        if not asset_returns:
            return _UNAVAILABLE_NO_ASSET_RETURNS
        if factor_id not in factor_returns or not factor_returns[factor_id]:
            return _UNAVAILABLE_NO_FACTOR_RETURNS
        if len(asset_returns) != len(factor_returns[factor_id]):
            return _UNAVAILABLE_LENGTH_MISMATCH
        if len(asset_returns) < _MIN_DATA_POINTS:
            return _UNAVAILABLE_INSUFFICIENT_DATA
        return None
