"""
Domain Service: BlackLittermanService

Mengimplementasikan Black-Litterman (Black & Litterman, 1992) --
menggabungkan (1) return equilibrium yang DIIMPLIKASIKAN pasar (reverse
optimization dari bobot equilibrium yang SUDAH ADA, mis. bobot market-
cap ATAU bobot lain yang caller anggap "netral") dengan (2) pandangan
investor (investor views) via Bayesian updating, menghasilkan posterior
expected returns.

BUKAN optimizer baru -- service ini HANYA menghasilkan VEKTOR EXPECTED
RETURN (equilibrium + posterior). Bobot portfolio akhir TETAP dicari
lewat PortfolioOptimizationService yang SUDAH ADA (CVXPY, engine yang
SAMA dipakai minimum_variance_portfolio/maximum_sharpe_portfolio/
risk_parity_portfolio) via parameter `expected_returns_override` yang
ditambahkan Milestone 18 -- TIDAK ADA engine optimasi kedua.

TIDAK ADA sumber data market-cap riil di aplikasi ini (diaudit,
dikonfirmasi tidak ada) -- `equilibrium_weights` HARUS disuplai
eksplisit oleh caller (mis. bobot market-cap yang caller sudah punya,
atau bobot equal-weight sebagai netral default caller sendiri).
Aplikasi ini TIDAK PERNAH mengarang/mengambil kapitalisasi pasar dari
mana pun.

============================================================
KONVENSI MATEMATIS (didokumentasikan eksplisit, TIDAK diubah diam-diam)
============================================================

1. EQUILIBRIUM (IMPLIED) EXCESS RETURNS -- reverse optimization
   (He & Litterman, 1999):

       pi = delta * Sigma * w_mkt

   - delta (risk_aversion) > 0: koefisien risk-aversion pasar.
   - Sigma: covariance matrix TAHUNAN (SAMA PERSIS konvensi
     PortfolioMathService.covariance_matrix -- annualize=True, 252
     hari trading/tahun, TIDAK ADA konvensi kedua).
   - w_mkt (equilibrium_weights): bobot "netral" yang caller suplai
     (long-only, sum=1 -- divalidasi lewat
     PortfolioMathService.validate_weights yang SUDAH ADA, TIDAK
     diduplikasi).

2. INVESTOR VIEWS -- direpresentasikan sebagai daftar ABSOLUTE VIEW
   (symbol, view_return, confidence) -- BUKAN P/Q/Omega mentah (caller
   TIDAK dipaksa membangun matriks manual), diterjemahkan internal jadi:

   - P (k x n): satu baris per view, 1.0 di kolom symbol yang
     dipandang, 0 di kolom lain (absolute view -- generalisasi ke
     relative view TIDAK didukung Milestone ini, lihat batasan scope).
   - Q (k,): view_return per view (excess return tahunan yang
     diharapkan investor untuk symbol tsb).
   - Omega (k x k, DIAGONAL): ketidakpastian tiap view, DITURUNKAN dari
     confidence (BUKAN matriks bebas yang caller isi manual) lewat
     rumus (mengikuti konvensi Meucci/Walters TANPA faktor tau -- lihat
     catatan di bawah untuk alasan eksplisit TIDAK mengikutsertakan tau
     di rumus Omega):

         Omega_kk = ((1 - confidence_k) / confidence_k) * (P_k . Sigma . P_k^T)

     confidence in (0, 1]:
     - confidence -> 1  =>  Omega_kk -> 0   (view dianggap PASTI,
       posterior "dipaksa" mendekati view_return).
     - confidence -> 0  =>  Omega_kk -> infinity (view diabaikan,
       posterior kembali ke equilibrium pi).
     Pemetaan ini MONOTON dan proporsional terhadap variance view itu
     sendiri (P_k . Sigma . P_k^T = variance portfolio 1-aset dari view
     tsb) -- BUKAN sekadar mengalikan return dengan confidence tanpa
     dasar matematis (dilarang eksplisit oleh brief task ini).

     CATATAN PENTING -- Omega SENGAJA TIDAK diskalakan dengan tau (beda
     dari sebagian varian literatur, mis. Meucci, yang mengalikan Omega
     dengan tau juga): kalau Omega ikut diskalakan tau, tau SECARA
     ALJABAR HABIS DIBATALKAN dari rumus posterior di bawah (baik
     (tau*Sigma)^-1 maupun P^T.Omega^-1.P sama-sama berbanding terbalik
     dengan tau, sehingga rasio keduanya -- yang menentukan posterior --
     TIDAK PERNAH berubah oleh tau berapa pun). Supaya tau tetap
     menjadi parameter yang BENAR-BENAR memengaruhi hasil (sesuai
     spesifikasi milestone ini yang eksplisit meminta tau diuji
     variasinya), Omega di sini HANYA bergantung pada confidence &
     covariance view, TIDAK pada tau -- konvensi ini didokumentasikan
     eksplisit di sini, bukan diam-diam dipilih.

3. TAU (tau > 0): skalar yang mengontrol seberapa besar ketidakpastian
   estimasi pi (equilibrium) itu sendiri relatif terhadap Sigma --
   tau KECIL berarti caller SANGAT yakin pada estimasi equilibrium
   (posterior condong ke pi), tau BESAR berarti caller kurang yakin
   pada equilibrium (posterior condong ke views investor, karena bobot
   presisi (tau*Sigma)^-1 terhadap equilibrium mengecil relatif
   terhadap presisi Omega^-1 terhadap views). Konvensi umum di
   literatur (Idzorek 2005; Walters 2011): tau kecil (0.01-0.05) --
   default 0.05 dipakai di sini (didokumentasikan, DIUJI, BUKAN
   diam-diam diganti kalau caller tidak menyuplai).

4. POSTERIOR EXPECTED RETURNS -- rumus Black-Litterman standar:

       mu_BL = [(tau*Sigma)^-1 + P^T . Omega^-1 . P]^-1
               . [(tau*Sigma)^-1 . pi + P^T . Omega^-1 . Q]

   IMPLEMENTASI NUMERIK (linear solve, BUKAN inversi matriks gabungan):
   - Omega SELALU diagonal (dari konstruksi #2 di atas) -- Omega^-1
     HANYA reciprocal elemen-elemen diagonal (stabil, TIDAK PERNAH
     butuh matrix solve/invert untuk Omega).
   - (tau*Sigma)^-1 dihitung SATU KALI lewat np.linalg.inv (matriks
     kecil, num_assets x num_assets) -- dibungkus try/except
     LinAlgError -> InvalidPortfolioError eksplisit untuk covariance
     singular (TIDAK PERNAH crash tak tertangani).
   - Sistem AKHIR `A . mu_BL = b` (A = matriks gabungan besar di atas)
     diselesaikan lewat np.linalg.solve(A, b) -- BUKAN
     np.linalg.inv(A) @ b -- linear solve lebih stabil secara numerik
     daripada inversi eksplisit matriks gabungan (matriks yang paling
     berpotensi ill-conditioned di seluruh formula), sesuai instruksi
     eksplisit brief task ini.

5. NO-VIEW CASE: kalau `views` kosong, posterior_returns = pi
   (equilibrium returns) APA ADANYA -- TIDAK ADA blending yang
   dilakukan (secara matematis benar: tanpa view, tidak ada informasi
   baru untuk mem-blend, P/Q/Omega kosong membuat rumus di atas
   collapse ke pi).
"""

from dataclasses import dataclass

import numpy as np

from app.domain.exceptions.domain_exceptions import InvalidPortfolioError
from app.domain.services.portfolio_math_service import PortfolioMathService

# Default tau standar literatur (Idzorek 2005; Walters 2011) -- HANYA
# dipakai kalau caller TIDAK menyuplai tau eksplisit, didokumentasikan
# & diuji (lihat test_black_litterman_service.py).
DEFAULT_TAU = 0.05
# Default risk-aversion "moderat" yang umum dikutip literatur (He &
# Litterman 1999 memakai ~2.5 untuk portfolio pasar S&P 500-like) --
# HANYA dipakai kalau caller TIDAK menyuplai risk_aversion eksplisit.
DEFAULT_RISK_AVERSION = 2.5


@dataclass(frozen=True)
class BlackLittermanView:
    """Satu ABSOLUTE VIEW investor: "symbol diharapkan punya excess return sebesar view_return"."""

    symbol: str
    view_return: float
    confidence: float


@dataclass(frozen=True)
class BlackLittermanResult:
    """
    Hasil Black-Litterman: equilibrium returns (pi, langkah 1) DAN
    posterior returns (mu_BL, setelah blending views, langkah 4) --
    KEDUANYA diekspos (bukan hanya posterior) supaya caller bisa
    membandingkan seberapa besar views "menggeser" return dari
    equilibrium murni.
    """

    equilibrium_returns: list[float]
    posterior_returns: list[float]


class BlackLittermanService:
    """Domain service untuk menghitung equilibrium & posterior expected returns Black-Litterman."""

    @staticmethod
    def _validate_scalar_positive(value: float, name: str) -> None:
        if not np.isfinite(value) or value <= 0:
            raise InvalidPortfolioError(f"{name} harus berupa angka finite > 0 -- diberikan: {value!r}")

    @staticmethod
    def _validate_views(views: list[BlackLittermanView], symbols: list[str]) -> None:
        symbol_set = set(symbols)
        for view in views:
            if view.symbol not in symbol_set:
                raise InvalidPortfolioError(
                    f"View untuk symbol {view.symbol!r} tidak ada di daftar symbols "
                    f"portfolio ({symbols})."
                )
            if not np.isfinite(view.view_return):
                raise InvalidPortfolioError(
                    f"view_return untuk {view.symbol!r} harus finite -- diberikan: "
                    f"{view.view_return!r}"
                )
            if not (0 < view.confidence <= 1) or not np.isfinite(view.confidence):
                raise InvalidPortfolioError(
                    f"confidence untuk {view.symbol!r} harus berada di rentang (0, 1] -- "
                    f"diberikan: {view.confidence!r}"
                )

    @staticmethod
    def equilibrium_returns(
        cov_matrix: np.ndarray, equilibrium_weights: np.ndarray, risk_aversion: float
    ) -> np.ndarray:
        """pi = delta * Sigma * w_mkt (reverse optimization, He & Litterman 1999)."""
        return risk_aversion * (cov_matrix @ equilibrium_weights)

    @classmethod
    def _build_view_matrices(
        cls,
        views: list[BlackLittermanView],
        symbols: list[str],
        cov_matrix: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Membangun P (k x n), Q (k,), diag(Omega) (k,) dari daftar absolute view -- lihat docstring modul #2."""
        num_assets = len(symbols)
        symbol_index = {symbol: i for i, symbol in enumerate(symbols)}

        P = np.zeros((len(views), num_assets))
        Q = np.zeros(len(views))
        omega_diag = np.zeros(len(views))

        for k, view in enumerate(views):
            i = symbol_index[view.symbol]
            P[k, i] = 1.0
            Q[k] = view.view_return
            view_variance = float(P[k] @ cov_matrix @ P[k])
            # Omega SENGAJA TIDAK diskalakan dengan tau -- lihat
            # docstring modul #2 untuk alasan lengkap (tau akan habis
            # dibatalkan dari rumus posterior kalau Omega juga
            # diskalakan tau, membuat tau jadi parameter tak-berefek).
            omega_diag[k] = ((1 - view.confidence) / view.confidence) * view_variance
            # view_variance secara matematis TIDAK BISA negatif (Sigma
            # PSD), tapi BISA 0 kalau aset punya variance 0 (return
            # konstan) -- Omega_kk=0 dalam kasus itu berarti "view PASTI
            # BENAR dengan variance 0", yang membuat sistem A singular
            # (1/Omega_kk = infinity). Ditolak eksplisit, TIDAK PERNAH
            # dibiarkan menghasilkan NaN/Infinity diam-diam.
            if omega_diag[k] <= 0 and view.confidence < 1.0:
                raise InvalidPortfolioError(
                    f"View untuk {view.symbol!r}: aset ini punya variance 0 (return "
                    "konstan) -- Black-Litterman tidak bisa menghitung ketidakpastian "
                    "view (Omega) yang valid untuk aset semacam ini."
                )

        return P, Q, omega_diag

    @classmethod
    def posterior_returns(
        cls,
        cov_matrix: np.ndarray,
        equilibrium_returns_vector: np.ndarray,
        views: list[BlackLittermanView],
        symbols: list[str],
        tau: float,
    ) -> np.ndarray:
        """mu_BL -- lihat docstring modul #4 untuk rumus & justifikasi numerik lengkap."""
        if not views:
            # No-view case (docstring modul #5): posterior == equilibrium,
            # TIDAK ADA blending yang dilakukan.
            return equilibrium_returns_vector

        P, Q, omega_diag = cls._build_view_matrices(views, symbols, cov_matrix)

        tau_sigma = tau * cov_matrix
        try:
            tau_sigma_inv = np.linalg.inv(tau_sigma)
        except np.linalg.LinAlgError as exc:
            raise InvalidPortfolioError(
                "Black-Litterman: covariance matrix singular (tidak bisa di-invert) -- "
                "kemungkinan aset dengan return konstan atau perfectly correlated. "
                "Posterior returns TIDAK dikembalikan supaya tidak mengarang hasil."
            ) from exc

        omega_inv_diag = 1.0 / omega_diag
        # Omega SELALU diagonal by construction (lihat docstring modul
        # #4) -- P^T . Omega^-1 dihitung lewat broadcasting elemen
        # diagonal, TIDAK PERNAH membentuk/invert matriks Omega penuh
        # (k x k) yang sebetulnya juga stabil untuk diagonal, tapi
        # broadcasting lebih murah & eksplisit menunjukkan Omega
        # diagonal).
        P_t_omega_inv = P.T * omega_inv_diag

        A = tau_sigma_inv + P_t_omega_inv @ P
        b = tau_sigma_inv @ equilibrium_returns_vector + P_t_omega_inv @ Q

        try:
            posterior = np.linalg.solve(A, b)
        except np.linalg.LinAlgError as exc:
            raise InvalidPortfolioError(
                "Black-Litterman: sistem posterior returns singular -- kombinasi "
                "covariance/views yang diberikan tidak menghasilkan solusi unik. "
                "Posterior returns TIDAK dikembalikan supaya tidak mengarang hasil."
            ) from exc

        if not np.all(np.isfinite(posterior)):
            raise InvalidPortfolioError(
                "Black-Litterman: posterior returns mengandung NaN/Infinity -- "
                "TIDAK PERNAH dikembalikan sebagai hasil valid."
            )

        return posterior

    @classmethod
    def run(
        cls,
        returns_matrix: list[list[float]],
        symbols: list[str],
        equilibrium_weights: list[float],
        views: list[BlackLittermanView],
        risk_aversion: float = DEFAULT_RISK_AVERSION,
        tau: float = DEFAULT_TAU,
    ) -> BlackLittermanResult:
        """
        Orkestrasi lengkap: validasi input -> covariance (reuse
        PortfolioMathService, TIDAK diduplikasi) -> equilibrium returns
        -> posterior returns. TIDAK menjalankan optimizer apa pun --
        lihat use case aplikasi (RunBlackLittermanUseCase) untuk langkah
        selanjutnya (memanggil PortfolioOptimizationService dengan
        expected_returns_override=posterior_returns).
        """
        if len(symbols) != len(equilibrium_weights):
            raise InvalidPortfolioError(
                f"symbols berjumlah {len(symbols)}, tapi equilibrium_weights berjumlah "
                f"{len(equilibrium_weights)} -- keduanya harus sama."
            )
        if len(set(symbols)) != len(symbols):
            raise InvalidPortfolioError(f"symbols mengandung duplikat: {symbols}")

        cls._validate_scalar_positive(risk_aversion, "risk_aversion")
        cls._validate_scalar_positive(tau, "tau")
        cls._validate_views(views, symbols)

        # PortfolioMathService.covariance_matrix men-validasi
        # returns_matrix (finite, bentuk konsisten, minimal observasi)
        # SEKALIGUS meng-annualize -- SATU-SATUNYA sumber rumus
        # covariance, TIDAK diduplikasi di sini.
        cov_matrix = PortfolioMathService.covariance_matrix(returns_matrix)
        num_assets = cov_matrix.shape[0]

        if num_assets != len(symbols):
            raise InvalidPortfolioError(
                f"returns_matrix punya {num_assets} kolom (aset), tapi symbols berjumlah "
                f"{len(symbols)} -- keduanya harus sama."
            )

        # PortfolioMathService._validate_weights (SUDAH ADA, dipakai
        # AnalyzePortfolioMetricsUseCase) -- validasi panjang/finite/
        # sum=1/long-only YANG SAMA PERSIS dipakai di sini untuk
        # equilibrium_weights, TIDAK diduplikasi.
        equilibrium_weights_array = PortfolioMathService._validate_weights(
            equilibrium_weights, num_assets
        )

        pi = cls.equilibrium_returns(cov_matrix, equilibrium_weights_array, risk_aversion)
        posterior = cls.posterior_returns(cov_matrix, pi, views, symbols, tau)

        return BlackLittermanResult(
            equilibrium_returns=pi.tolist(),
            posterior_returns=posterior.tolist(),
        )
