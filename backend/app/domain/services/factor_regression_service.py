"""
Domain Service: FactorRegressionService

Regresi linear Generic Multi-Factor Model via OLS:

    R_t = alpha + beta_1*F_1,t + ... + beta_k*F_k,t + epsilon_t

Estimasi lewat `numpy.linalg.lstsq` -- SAMA PERSIS pendekatan yang
SUDAH dipakai FamaFrenchService (solusi least-squares langsung lewat
matriks, BUKAN inversi matriks naif `(X^T X)^-1 X^T y` yang numerically
kurang stabil untuk desain matrix yang mendekati singular, dan BUKAN
library regresi black-box kedua -- konsisten dengan konvensi yang
sudah ada di project ini). `factor_names` BEBAS ditentukan caller
(TIDAK whitelist, beda dari FactorModelService.FactorId) -- factor
apa pun bisa diregresikan selama caller menyediakan deret return-nya
sendiri, TIDAK PERNAH data factor yang dikarang (persis prinsip CAPM/
Fama-French/PortfolioMathService yang sudah ada: seluruh return
disediakan caller).

KONVENSI RETURN: asset_returns & tiap deret di factor_returns dipakai
APA ADANYA seperti yang disediakan caller -- service ini TIDAK
mengonversi ke excess return maupun melakukan annualization apa pun
(beda dari FamaFrenchService yang MENGHARUSKAN caller sudah menyediakan
excess return, atau CAPMService yang menerima risk_free_rate terpisah).
Kalau caller ingin mereproduksi semantik excess-return (mis. Fama-French),
caller HARUS menyediakan deret yang sudah dikurangi risk-free rate
sendiri sebelum memanggil service ini -- TIDAK ADA konvensi return
kedua yang tidak konsisten diperkenalkan di sini.

HUBUNGAN DENGAN CAPM: untuk kasus SATU factor, alpha & beta hasil OLS
di sini secara matematis IDENTIK dengan slope regresi linear sederhana
= Cov(asset,factor)/Var(factor), rumus yang sama dipakai
CAPMService.calculate_beta -- lihat test reconciliation di
test_factor_regression_service.py. CAPMResult.alpha TETAP definisi
yang berbeda (selisih actual return vs expected return CAPM, bukan
intercept regresi) -- FactorRegressionResult.alpha adalah intercept
regresi OLS asli, dua konsep yang related tapi TIDAK identik secara
umum (hanya identik untuk kasus tertentu, lihat test).
"""

from dataclasses import dataclass

import numpy as np

from app.domain.entities.factor_regression import FactorRegressionResult
from app.domain.exceptions.domain_exceptions import InvalidFactorModelError

# n >= k + _MIN_DEGREES_OF_FREEDOM_BUFFER menjamin (n - k - 1) >= 1,
# supaya adjusted R^2 SELALU well-defined -- lihat §12 requirement
# "Handle insufficient degrees of freedom explicitly."
_MIN_DEGREES_OF_FREEDOM_BUFFER = 2


@dataclass(frozen=True)
class _DesignMatrix:
    matrix: np.ndarray
    y: np.ndarray
    factor_names: list[str]


class FactorRegressionService:
    """Domain service pure untuk estimasi Generic Multi-Factor Model via OLS."""

    @staticmethod
    def _validate_and_build(
        asset_returns: list[float], factor_returns: dict[str, list[float]]
    ) -> _DesignMatrix:
        if not asset_returns:
            raise InvalidFactorModelError("asset_returns tidak boleh kosong")
        if not factor_returns:
            raise InvalidFactorModelError("factor_returns butuh minimal 1 factor")

        factor_names = list(factor_returns.keys())
        num_factors = len(factor_names)
        n = len(asset_returns)

        for name, series in factor_returns.items():
            if len(series) != n:
                raise InvalidFactorModelError(
                    f"factor '{name}' memiliki {len(series)} observasi, tapi asset_returns "
                    f"memiliki {n} -- seluruh deret harus berjumlah observasi yang sama"
                )

        min_observations = num_factors + _MIN_DEGREES_OF_FREEDOM_BUFFER
        if n < min_observations:
            raise InvalidFactorModelError(
                f"Minimal {min_observations} observasi dibutuhkan untuk {num_factors} factor "
                f"(supaya adjusted R² well-defined) -- hanya {n} yang diberikan"
            )

        asset_array = np.array(asset_returns, dtype=float)
        if not np.all(np.isfinite(asset_array)):
            raise InvalidFactorModelError("asset_returns tidak boleh mengandung NaN/Infinity")

        factor_columns = []
        for name in factor_names:
            column = np.array(factor_returns[name], dtype=float)
            if not np.all(np.isfinite(column)):
                raise InvalidFactorModelError(
                    f"factor '{name}' tidak boleh mengandung NaN/Infinity"
                )
            factor_columns.append(column)

        design_matrix = np.column_stack([np.ones(n), *factor_columns])

        rank = np.linalg.matrix_rank(design_matrix)
        if rank < design_matrix.shape[1]:
            raise InvalidFactorModelError(
                "Design matrix rank-deficient (factor konstan atau kolinear sempurna satu "
                "sama lain) -- koefisien regresi tidak bisa diestimasi secara unik"
            )

        return _DesignMatrix(matrix=design_matrix, y=asset_array, factor_names=factor_names)

    @staticmethod
    def regress(
        asset_returns: list[float], factor_returns: dict[str, list[float]]
    ) -> FactorRegressionResult:
        """
        Mengestimasi Generic Multi-Factor Model lewat OLS. `factor_returns`
        adalah dict factor_name -> deret return (urutan insersi dict
        dipertahankan di `factor_loadings` hasil).
        """
        design = FactorRegressionService._validate_and_build(asset_returns, factor_returns)
        n, num_params = design.matrix.shape
        num_factors = num_params - 1

        coefficients, _, _, _ = np.linalg.lstsq(design.matrix, design.y, rcond=None)

        # `_validate_and_build` sudah menolak design matrix yang rank-deficient
        # secara EKSAK (lihat cek `np.linalg.matrix_rank` di sana). Guard ini
        # menangkap sisa kasus: design matrix yang lolos cek rank tapi cukup
        # ill-conditioned sehingga least-squares solve menghasilkan koefisien
        # non-finite. Tanpa guard ini NaN/Infinity akan lolos diam-diam ke
        # dalam FactorRegressionResult yang dianggap valid.
        if not np.all(np.isfinite(coefficients)):
            raise InvalidFactorModelError(
                "Estimasi OLS menghasilkan koefisien non-finite (NaN/Infinity) -- "
                "design matrix numerically singular/ill-conditioned meski tidak "
                "rank-deficient secara eksak; regresi tidak menghasilkan hasil valid"
            )

        alpha = float(coefficients[0])
        betas = coefficients[1:]

        # `np.einsum` (bukan operator `@`): keduanya menghitung hasil matrix-
        # vector yang identik, tapi jalur `@`/`np.matmul` memicu RuntimeWarning
        # spurious ("divide by zero / invalid value encountered in matmul") pada
        # NumPy 2.x + Apple Accelerate BLAS meski hasilnya finite dan benar.
        # `einsum` memakai kernel berbeda yang tidak terpengaruh -- ini BUKAN
        # menyembunyikan warning (tidak ada filterwarnings/seterr), melainkan
        # memakai komputasi yang setara secara numerik.
        predicted = np.einsum("ij,j->i", design.matrix, coefficients)
        residuals = design.y - predicted

        ss_residual = float(np.sum(residuals**2))
        ss_total = float(np.sum((design.y - np.mean(design.y)) ** 2))
        r_squared = 1.0 - (ss_residual / ss_total) if ss_total > 0 else 0.0

        degrees_of_freedom = n - num_factors - 1
        adjusted_r_squared = 1.0 - (1.0 - r_squared) * (n - 1) / degrees_of_freedom

        if not (np.isfinite(r_squared) and np.isfinite(adjusted_r_squared)):
            raise InvalidFactorModelError(
                "Statistik goodness-of-fit regresi non-finite (NaN/Infinity) -- "
                "regresi tidak menghasilkan hasil valid untuk input ini"
            )

        return FactorRegressionResult(
            alpha=alpha,
            factor_loadings=dict(zip(design.factor_names, (float(b) for b in betas))),
            residuals=residuals.tolist(),
            predicted_returns=predicted.tolist(),
            r_squared=r_squared,
            adjusted_r_squared=adjusted_r_squared,
        )
