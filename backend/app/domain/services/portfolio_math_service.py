"""
Domain Service: PortfolioMathService

Matematika Modern Portfolio Theory (Markowitz) dasar yang dipakai
BERSAMA oleh PortfolioOptimizationService (CVXPY-based optimizer, sudah
ada) dan AnalyzePortfolioMetricsUseCase (evaluasi portfolio dengan bobot
yang SUDAH ditentukan caller, baru) -- SATU-SATUNYA sumber rumus
covariance/correlation/expected return/variance/volatility/Sharpe untuk
Portfolio Theory, supaya tidak ada duplikasi rumus di dua tempat.

KONVENSI ANNUALIZATION: 252 trading days/tahun, SAMA PERSIS dengan
konvensi yang SUDAH ADA di PortfolioOptimizationService
(_TRADING_DAYS_PER_YEAR) dan BacktestingService (_TRADING_DAYS_PER_YEAR)
-- TIDAK ADA konvensi annualization kedua yang tidak konsisten.

STABILITAS NUMERIK:
- `covariance_matrix` SELALU mengembalikan matriks 2D (num_assets x
  num_assets), termasuk kasus 1 aset -- `np.cov(..., rowvar=False)`
  bawaan numpy mengembalikan SCALAR (0-d) untuk 1 kolom, yang
  menyebabkan CVXPY `quad_form` crash di PortfolioOptimizationService
  (bug nyata yang ditemukan saat audit task ini, sekarang diperbaiki
  di SATU tempat ini, otomatis ikut memperbaiki optimizer yang
  me-reuse fungsi ini).
- `correlation_matrix` TIDAK PERNAH mengembalikan NaN: aset dengan
  variance 0 (harga/return konstan) punya Cov(constant, X) = 0 secara
  matematis EXAK untuk semua X -- diagonal dipaksa 1.0 (didefinisikan
  by convention, bukan dihitung dari rasio 0/0), sel lain yang
  melibatkan aset tsb otomatis 0.0 (BUKAN fallback yang dikarang --
  itu memang nilai Cov/std sebenarnya, hanya dihindarkan dari
  pembagian 0/0 mentah yang menghasilkan NaN karena floating point).
- `portfolio_variance` bisa menghasilkan noise floating-point negatif
  sangat kecil (mis. -1e-14) untuk matriks covariance yang secara
  teoritis PSD tapi numerically borderline singular -- diklem ke 0.0
  dengan toleransi eksplisit (_VARIANCE_FLOOR_TOLERANCE), TIDAK PERNAH
  membiarkan variance/volatility negatif bocor ke caller.
"""

from dataclasses import dataclass

import numpy as np

from app.domain.exceptions.domain_exceptions import InvalidPortfolioError

_TRADING_DAYS_PER_YEAR = 252
_VARIANCE_FLOOR_TOLERANCE = 1e-10
_MIN_OBSERVATIONS = 2


@dataclass(frozen=True)
class PortfolioMetrics:
    """Hasil evaluasi satu portfolio (bobot tetap) -- lihat PortfolioMathService.evaluate."""

    expected_return: float
    variance: float
    volatility: float
    sharpe_ratio: float
    covariance_matrix: list[list[float]]
    correlation_matrix: list[list[float]]


class PortfolioMathService:
    """Domain service pure untuk matematika dasar Modern Portfolio Theory."""

    @staticmethod
    def _validate_returns_matrix(returns_matrix: list[list[float]]) -> np.ndarray:
        if not returns_matrix or not returns_matrix[0]:
            raise InvalidPortfolioError("returns_matrix tidak boleh kosong")

        row_length = len(returns_matrix[0])
        if any(len(row) != row_length for row in returns_matrix):
            raise InvalidPortfolioError(
                "Setiap baris returns_matrix harus memiliki jumlah kolom (aset) yang sama"
            )

        if len(returns_matrix) < _MIN_OBSERVATIONS:
            raise InvalidPortfolioError(
                f"returns_matrix butuh minimal {_MIN_OBSERVATIONS} baris (observasi) -- "
                f"hanya {len(returns_matrix)} yang diberikan"
            )

        array = np.array(returns_matrix, dtype=float)
        if not np.all(np.isfinite(array)):
            raise InvalidPortfolioError("returns_matrix tidak boleh mengandung NaN/Infinity")

        return array

    @staticmethod
    def _validate_weights(weights: list[float], num_assets: int) -> np.ndarray:
        if len(weights) != num_assets:
            raise InvalidPortfolioError(
                f"weights berjumlah {len(weights)}, tapi returns_matrix punya {num_assets} aset"
            )

        array = np.array(weights, dtype=float)
        if not np.all(np.isfinite(array)):
            raise InvalidPortfolioError("weights tidak boleh mengandung NaN/Infinity")

        if not np.isclose(np.sum(array), 1.0, atol=1e-4):
            raise InvalidPortfolioError(
                f"weights harus berjumlah 1.0 (Σw=1) -- jumlah saat ini: {float(np.sum(array))}"
            )

        # Long-only, konsisten dengan constraint yang SUDAH ADA di
        # PortfolioOptimizationService (weights >= 0, short-selling
        # belum didukung produk ini) -- lihat docstring service tsb.
        if np.any(array < -1e-9):
            raise InvalidPortfolioError(
                "weights tidak boleh negatif -- short-selling belum didukung (lihat "
                "PortfolioOptimizationService)"
            )

        return array

    @classmethod
    def covariance_matrix(cls, returns_matrix: list[list[float]], annualize: bool = True) -> np.ndarray:
        """
        Covariance matrix (num_assets x num_assets), SELALU 2D bahkan
        untuk 1 aset (lihat catatan stabilitas numerik di docstring
        modul). `annualize=True` (default) mengalikan dengan 252 --
        konvensi yang SAMA dipakai PortfolioOptimizationService.
        """
        array = cls._validate_returns_matrix(returns_matrix)
        num_assets = array.shape[1]

        if num_assets == 1:
            variance = float(np.var(array[:, 0], ddof=1))
            cov = np.array([[variance]])
        else:
            cov = np.cov(array, rowvar=False)

        return cov * _TRADING_DAYS_PER_YEAR if annualize else cov

    @staticmethod
    def correlation_matrix(cov_matrix: np.ndarray) -> np.ndarray:
        """
        Correlation matrix dari covariance matrix yang SUDAH dihitung
        (TIDAK menghitung ulang dari returns_matrix -- satu sumber
        angka). Diagonal SELALU 1.0. Aset dengan variance 0 (konstan)
        menghasilkan 0.0 di sel non-diagonal (Cov=0 eksak, BUKAN NaN
        dari pembagian 0/0) -- lihat docstring modul.
        """
        num_assets = cov_matrix.shape[0]
        std_devs = np.sqrt(np.diag(cov_matrix))

        correlation = np.zeros((num_assets, num_assets))
        for i in range(num_assets):
            for j in range(num_assets):
                if i == j:
                    correlation[i, j] = 1.0
                elif std_devs[i] > 0 and std_devs[j] > 0:
                    correlation[i, j] = cov_matrix[i, j] / (std_devs[i] * std_devs[j])
                else:
                    correlation[i, j] = 0.0

        return correlation

    @staticmethod
    def expected_returns(returns_matrix: np.ndarray, annualize: bool = True) -> np.ndarray:
        """Mean return per-aset (vector), annualized dengan konvensi yang sama."""
        means = np.mean(returns_matrix, axis=0)
        return means * _TRADING_DAYS_PER_YEAR if annualize else means

    @staticmethod
    def portfolio_expected_return(weights: np.ndarray, expected_returns: np.ndarray) -> float:
        """E[R_p] = Σ(w_i * E[R_i])."""
        return float(weights @ expected_returns)

    @staticmethod
    def portfolio_variance(weights: np.ndarray, cov_matrix: np.ndarray) -> float:
        """
        σ²_p = wᵀΣw. Noise floating-point negatif sangat kecil diklem
        ke 0.0 (lihat _VARIANCE_FLOOR_TOLERANCE) -- variance negatif
        yang signifikan (di luar toleransi ini) TETAP dibiarkan apa
        adanya (indikasi input tidak valid, bukan noise, tidak
        disembunyikan).
        """
        variance = float(weights @ cov_matrix @ weights)
        if -_VARIANCE_FLOOR_TOLERANCE < variance < 0:
            return 0.0
        return variance

    @staticmethod
    def portfolio_volatility(portfolio_variance: float) -> float:
        """σ_p = sqrt(σ²_p)."""
        return float(np.sqrt(portfolio_variance)) if portfolio_variance > 0 else 0.0

    @staticmethod
    def sharpe_ratio(portfolio_return: float, risk_free_rate: float, volatility: float) -> float:
        """Sharpe = (E[R_p] - R_f) / σ_p. 0.0 kalau volatility=0 (tidak pernah membagi nol)."""
        if volatility <= 0:
            return 0.0
        return (portfolio_return - risk_free_rate) / volatility

    @classmethod
    def evaluate(
        cls,
        returns_matrix: list[list[float]],
        weights: list[float],
        risk_free_rate: float,
    ) -> PortfolioMetrics:
        """
        Evaluasi lengkap SATU portfolio dengan bobot yang SUDAH
        ditentukan caller (BUKAN optimasi -- lihat
        PortfolioOptimizationService untuk mencari bobot optimal).
        """
        returns_array = cls._validate_returns_matrix(returns_matrix)
        weights_array = cls._validate_weights(weights, returns_array.shape[1])

        cov_matrix = cls.covariance_matrix(returns_matrix)
        correlation = cls.correlation_matrix(cov_matrix)
        expected_returns_vector = cls.expected_returns(returns_array)

        portfolio_return = cls.portfolio_expected_return(weights_array, expected_returns_vector)
        variance = cls.portfolio_variance(weights_array, cov_matrix)
        volatility = cls.portfolio_volatility(variance)
        sharpe = cls.sharpe_ratio(portfolio_return, risk_free_rate, volatility)

        return PortfolioMetrics(
            expected_return=portfolio_return,
            variance=variance,
            volatility=volatility,
            sharpe_ratio=sharpe,
            covariance_matrix=cov_matrix.tolist(),
            correlation_matrix=correlation.tolist(),
        )
