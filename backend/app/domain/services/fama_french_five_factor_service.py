"""
Domain Service: FamaFrenchFiveFactorService

Mengimplementasikan Fama-French 5-Factor Model (Fama & French, 2015),
perluasan dari FF3 (lihat fama_french_service.py, TIDAK diubah sama
sekali di sini) yang menambahkan dua faktor risiko sistematis: RMW
(profitability) dan CMA (investment).

Regresi: (R_i - Rf) = alpha
                     + beta_mkt*(Rm-Rf)
                     + beta_smb*SMB
                     + beta_hml*HML
                     + beta_rmw*RMW
                     + beta_cma*CMA
                     + epsilon

TIDAK ADA implementasi OLS kedua di sini -- SELURUH matematika
regresi didelegasikan ke FactorRegressionService (Generic Multi-Factor
Model, sudah ada, sudah punya validasi lengkap: panjang tidak sama,
NaN/Infinity, observasi tidak cukup, rank-deficient/kolinear). Service
ini HANYA: (1) menegakkan urutan/nama 5 factor KANONIK lewat parameter
bernama eksplisit (BUKAN dict, supaya urutan tidak pernah bergantung
pada iterasi dict), (2) memanggil FactorRegressionService.regress(),
(3) memetakan hasil generik (factor_loadings dict) ke field bernama
FamaFrenchFiveFactorResult yang konsisten dengan gaya penamaan
FamaFrenchResult (FF3) yang sudah ada (beta_market, beta_smb, dst).

KONVENSI RETURN: SAMA PERSIS dengan FamaFrenchService (FF3) yang sudah
ada -- asset_excess_returns & market_excess_returns HARUS SUDAH dalam
bentuk excess return (dikurangi risk-free rate) sebelum dipanggil ke
service ini; SMB/HML/RMW/CMA sudah berupa return faktor (bukan excess
return), sesuai definisi asli Fama-French. TIDAK ADA konversi
excess-return atau annualization di service ini.

DATA FAKTOR: RMW & CMA (seperti SMB & HML di FF3) TIDAK PERNAH
diresolusi otomatis dari data manapun -- aplikasi ini TIDAK punya
integrasi ke Ken French Data Library atau dataset cross-sectional
factor apa pun. RMW/CMA (dan seluruh factor lain) HARUS disuplai
caller secara langsung, TIDAK PERNAH dikarang/didekati dari data
market/harga yang tersedia.
"""

from dataclasses import dataclass

from app.domain.services.factor_regression_service import FactorRegressionService

_FACTOR_MARKET = "MKT-RF"
_FACTOR_SMB = "SMB"
_FACTOR_HML = "HML"
_FACTOR_RMW = "RMW"
_FACTOR_CMA = "CMA"


@dataclass(frozen=True)
class FamaFrenchFiveFactorResult:
    """Hasil estimasi regresi Fama-French 5-Factor Model."""

    alpha: float
    beta_market: float
    beta_smb: float
    beta_hml: float
    beta_rmw: float
    beta_cma: float
    residuals: list[float]
    predicted_returns: list[float]
    r_squared: float
    adjusted_r_squared: float


class FamaFrenchFiveFactorService:
    """Domain service untuk estimasi Fama-French 5-Factor Model via FactorRegressionService."""

    @staticmethod
    def estimate(
        asset_excess_returns: list[float],
        market_excess_returns: list[float],
        smb_returns: list[float],
        hml_returns: list[float],
        rmw_returns: list[float],
        cma_returns: list[float],
    ) -> FamaFrenchFiveFactorResult:
        """
        Mengestimasi koefisien Fama-French 5-Factor Model. Urutan
        kanonik (MKT-RF, SMB, HML, RMW, CMA) ditegakkan lewat parameter
        BERNAMA di signature ini (bukan dict) -- tidak ada jalur untuk
        factor tertukar urutan secara diam-diam.
        """
        regression = FactorRegressionService.regress(
            asset_returns=asset_excess_returns,
            factor_returns={
                _FACTOR_MARKET: market_excess_returns,
                _FACTOR_SMB: smb_returns,
                _FACTOR_HML: hml_returns,
                _FACTOR_RMW: rmw_returns,
                _FACTOR_CMA: cma_returns,
            },
        )

        return FamaFrenchFiveFactorResult(
            alpha=regression.alpha,
            beta_market=regression.factor_loadings[_FACTOR_MARKET],
            beta_smb=regression.factor_loadings[_FACTOR_SMB],
            beta_hml=regression.factor_loadings[_FACTOR_HML],
            beta_rmw=regression.factor_loadings[_FACTOR_RMW],
            beta_cma=regression.factor_loadings[_FACTOR_CMA],
            residuals=regression.residuals,
            predicted_returns=regression.predicted_returns,
            r_squared=regression.r_squared,
            adjusted_r_squared=regression.adjusted_r_squared,
        )
