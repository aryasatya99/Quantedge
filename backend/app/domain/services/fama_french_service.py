"""
Domain Service: FamaFrenchService

Mengimplementasikan Fama-French 3-Factor Model (Fama & French, 1993),
perluasan dari CAPM yang menambahkan dua faktor risiko sistematis
tambahan: SMB (size) dan HML (value).

Regresi: (R_i - Rf) = alpha + beta_mkt*(Rm-Rf) + beta_smb*SMB + beta_hml*HML + epsilon

TIDAK ADA implementasi OLS kedua di sini -- SELURUH matematika regresi
didelegasikan ke FactorRegressionService (Generic Multi-Factor Model,
sudah ada, sudah punya validasi lengkap: panjang tidak sama, NaN/
Infinity, observasi tidak cukup, rank-deficient/kolinear) -- SAMA
PERSIS pola yang sudah dipakai FamaFrenchFiveFactorService (FF5).
Sebelumnya service ini punya implementasi np.linalg.lstsq sendiri yang
terpisah dan TIDAK punya validasi/diagnostik yang sama (residuals/
predicted_returns/adjusted_r_squared) dengan FF5 -- refactor ini
HANYA menghilangkan duplikasi & menyamakan diagnostik, TIDAK mengubah
angka alpha/beta/r_squared yang dihasilkan (SAMA PERSIS design matrix
[intercept, market, SMB, HML] & algoritma least-squares, dibuktikan
oleh test regression baseline yang sudah ada).

Service ini HANYA: (1) menegakkan urutan/nama 3 factor KANONIK lewat
parameter bernama eksplisit (BUKAN dict), (2) memanggil
FactorRegressionService.regress(), (3) memetakan hasil generik
(factor_loadings dict) ke field bernama FamaFrenchResult yang
konsisten dengan gaya penamaan FamaFrenchFiveFactorResult (FF5).

KONVENSI RETURN: asset_excess_returns & market_excess_returns HARUS
SUDAH dalam bentuk excess return (dikurangi risk-free rate) sebelum
dipanggil ke service ini; SMB/HML sudah berupa return faktor (bukan
excess return), sesuai definisi asli Fama-French. TIDAK ADA konversi
excess-return atau annualization di service ini.

DATA FAKTOR: SMB & HML TIDAK PERNAH diresolusi otomatis dari data
manapun -- aplikasi ini TIDAK punya integrasi ke Ken French Data
Library atau dataset cross-sectional factor apa pun. SMB/HML HARUS
disuplai caller secara langsung, TIDAK PERNAH dikarang/didekati dari
data market/harga yang tersedia.
"""

from dataclasses import dataclass

from app.domain.services.factor_regression_service import FactorRegressionService

_FACTOR_MARKET = "MKT-RF"
_FACTOR_SMB = "SMB"
_FACTOR_HML = "HML"


@dataclass(frozen=True)
class FamaFrenchResult:
    """Hasil estimasi regresi Fama-French 3-Factor Model."""

    alpha: float
    beta_market: float
    beta_smb: float
    beta_hml: float
    residuals: list[float]
    predicted_returns: list[float]
    r_squared: float
    adjusted_r_squared: float


class FamaFrenchService:
    """Domain service untuk estimasi Fama-French 3-Factor Model via FactorRegressionService."""

    @staticmethod
    def estimate(
        asset_excess_returns: list[float],
        market_excess_returns: list[float],
        smb_returns: list[float],
        hml_returns: list[float],
    ) -> FamaFrenchResult:
        """
        Mengestimasi koefisien Fama-French 3-Factor Model. Urutan
        kanonik (MKT-RF, SMB, HML) ditegakkan lewat parameter BERNAMA
        di signature ini (bukan dict) -- tidak ada jalur untuk factor
        tertukar urutan secara diam-diam.
        """
        regression = FactorRegressionService.regress(
            asset_returns=asset_excess_returns,
            factor_returns={
                _FACTOR_MARKET: market_excess_returns,
                _FACTOR_SMB: smb_returns,
                _FACTOR_HML: hml_returns,
            },
        )

        return FamaFrenchResult(
            alpha=regression.alpha,
            beta_market=regression.factor_loadings[_FACTOR_MARKET],
            beta_smb=regression.factor_loadings[_FACTOR_SMB],
            beta_hml=regression.factor_loadings[_FACTOR_HML],
            residuals=regression.residuals,
            predicted_returns=regression.predicted_returns,
            r_squared=regression.r_squared,
            adjusted_r_squared=regression.adjusted_r_squared,
        )
