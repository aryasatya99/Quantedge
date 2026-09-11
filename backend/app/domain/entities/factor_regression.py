"""
Domain Entity: FactorRegressionResult

Hasil regresi Generic Multi-Factor Model:

    R_t = alpha + beta_1*F_1,t + ... + beta_k*F_k,t + epsilon_t

TERPISAH dari FactorModelService/FactorExposure (yang menghitung
exposure PER-FACTOR secara univariate lewat CAPMService.calculate_beta,
whitelist factor tetap Market/Size/Value/dst) -- FactorRegressionResult
adalah hasil SATU regresi OLS SIMULTAN terhadap SELURUH factor
sekaligus (factor_names bebas ditentukan caller, TIDAK whitelist),
menghasilkan alpha (intercept) & vector factor_loadings (beta per
factor) yang SALING mengontrol satu sama lain (multicollinearity
antar factor sudah diperhitungkan, beda dari beta univariate yang
mengabaikan factor lain).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class FactorRegressionResult:
    """
    - alpha: intercept regresi (return yang tidak dijelaskan factor apa
      pun) -- SEMANTIK BERBEDA dari CAPMResult.alpha (yang dihitung
      sebagai selisih return AKTUAL rata-rata terhadap expected return
      CAPM, bukan intercept regresi) -- lihat FactorRegressionService
      untuk hubungan matematisnya di kasus 1-factor.
    - factor_loadings: beta per factor, urutan SAMA dengan urutan key
      di factor_returns yang diberikan caller (dict Python 3.7+
      mempertahankan urutan insersi).
    - residuals: epsilon_t untuk tiap observasi (R_t - prediksi model).
    - predicted_returns: R̂_t = alpha + F_t . beta untuk tiap observasi.
    - r_squared / adjusted_r_squared: proporsi variance R yang
      dijelaskan model (lihat FactorRegressionService untuk kasus
      constant target return -- didokumentasikan sebagai 0.0, bukan NaN).
    """

    alpha: float
    factor_loadings: dict[str, float]
    residuals: list[float]
    predicted_returns: list[float]
    r_squared: float
    adjusted_r_squared: float
