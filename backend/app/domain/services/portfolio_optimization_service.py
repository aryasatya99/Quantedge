"""
Domain Service: PortfolioOptimizationService

Mengimplementasikan Modern Portfolio Theory (Markowitz, 1952) untuk
mencari alokasi bobot aset optimal. Menggunakan CVXPY untuk constrained
quadratic optimization -- meminimalkan variance portfolio (risiko)
dengan berbagai constraint (bobot menjumlah 1, tidak ada short-selling).

Semua optimasi bersifat LONG-ONLY (bobot >= 0) untuk kesederhanaan dan
relevansi dengan kebanyakan investor ritel -- short-selling bisa
ditambahkan sebagai ekstensi di masa depan dengan mengubah constraint.
"""

from dataclasses import dataclass

import cvxpy as cp
import numpy as np

from app.domain.exceptions.domain_exceptions import InvalidPortfolioError
from app.domain.services.portfolio_math_service import PortfolioMathService

_TRADING_DAYS_PER_YEAR = 252

# Status CVXPY di mana .value variable DIJAMIN terisi (bukan None) --
# SATU-SATUNYA status di mana boleh membaca weights.value/y.value/
# kappa.value. optimal_inaccurate TETAP diterima (solusi ada, hanya
# toleransi solver tidak tercapai sepenuhnya) -- SEMUA status lain
# (infeasible, infeasible_inaccurate, unbounded, unbounded_inaccurate,
# solver_error) TIDAK PERNAH punya .value terisi, mengaksesnya
# menghasilkan None -> TypeError kalau dipakai aritmetika (bug asli
# Milestone 11 -- lihat maximum_sharpe_portfolio).
_SOLVED_STATUSES = frozenset({cp.OPTIMAL, cp.OPTIMAL_INACCURATE})

# Risk Parity (Equal Risk Contribution) butuh setiap aset punya variance
# > 0 supaya risk contribution-nya well-defined (aset dengan return
# konstan punya risk contribution 0 SELAMANYA -- tidak bisa disamakan
# dengan aset lain, secara matematis tidak ada solusi ERC). Toleransi
# kecil (bukan strict >0) untuk noise floating-point.
_MIN_ASSET_VARIANCE_FOR_RISK_PARITY = 1e-12


@dataclass(frozen=True)
class OptimizedPortfolio:
    """
    Hasil optimasi portfolio: bobot alokasi tiap aset dan metriknya.

    `risk_contributions`/`normalized_risk_contributions` (Milestone 17)
    HANYA terisi untuk `risk_parity_portfolio()` -- None untuk
    min-variance/max-Sharpe (field tidak relevan/tidak dihitung untuk
    optimization_type tersebut, TIDAK PERNAH dikarang jadi 0 atau
    duplikat weights). Lihat risk_parity_portfolio() untuk definisi
    matematis lengkap.
    """

    weights: list[float]
    expected_return: float
    volatility: float
    sharpe_ratio: float
    risk_contributions: list[float] | None = None
    normalized_risk_contributions: list[float] | None = None


@dataclass(frozen=True)
class EfficientFrontierPoint:
    """Satu titik pada kurva Efficient Frontier."""

    target_return: float
    volatility: float
    weights: list[float]


class PortfolioOptimizationService:
    """Domain service untuk optimasi portfolio berbasis Markowitz Mean-Variance."""

    @staticmethod
    def _annualize_inputs(returns_matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """
        Menghitung expected returns (mean) dan covariance matrix dari
        data return historis, lalu disetahunkan (annualized) mengikuti
        konvensi standar quant finance (252 hari trading per tahun) --
        DIDELEGASIKAN ke PortfolioMathService (SATU-SATUNYA sumber
        rumus covariance/expected-return, dipakai bersama
        AnalyzePortfolioMetricsUseCase) supaya tidak ada rumus ganda.
        PortfolioMathService.covariance_matrix juga memperbaiki bug
        lama di sini: `np.cov(..., rowvar=False)` mengembalikan
        SCALAR (bukan matriks 2D) untuk 1 aset, yang bikin CVXPY
        quad_form crash -- sekarang selalu matriks 2D.
        """
        expected_returns = PortfolioMathService.expected_returns(returns_matrix)
        covariance_matrix = PortfolioMathService.covariance_matrix(returns_matrix.tolist())
        return expected_returns, covariance_matrix

    @staticmethod
    def _require_solved(problem: cp.Problem, context: str) -> None:
        """
        Menjamin problem CVXPY benar-benar terselesaikan (status
        optimal/optimal_inaccurate) SEBELUM caller mengakses
        `.value` variable manapun -- TIDAK PERNAH membiarkan `.value`
        yang None (infeasible/unbounded/error) bocor ke aritmetika,
        yang menghasilkan TypeError (bug asli Milestone 11:
        `y.value / kappa.value` saat KEDUANYA None karena problem
        infeasible -- lihat maximum_sharpe_portfolio). Status
        infeasible/infeasible_inaccurate/unbounded/unbounded_inaccurate
        DILEMPAR sebagai InvalidPortfolioError yang jelas -- konsisten
        dengan konvensi error existing (DomainError -> 400 lewat
        domain_error_fallback_handler), TIDAK PERNAH dikarang jadi
        hasil optimasi palsu.
        """
        if problem.status in _SOLVED_STATUSES:
            return
        raise InvalidPortfolioError(
            f"{context}: solver CVXPY tidak menemukan solusi (status={problem.status!r}) -- "
            "kemungkinan problem infeasible (mis. semua expected return di bawah "
            "risk_free_rate untuk maximum Sharpe) atau unbounded. Bobot portfolio "
            "TIDAK dikembalikan supaya tidak mengarang hasil optimasi."
        )

    @classmethod
    def minimum_variance_portfolio(
        cls,
        returns_matrix: list[list[float]],
        expected_returns_override: list[float] | None = None,
    ) -> OptimizedPortfolio:
        """
        Mencari bobot portfolio yang meminimalkan variance (risiko) TANPA
        target return tertentu -- ini adalah titik paling kiri di
        Efficient Frontier.

        `expected_returns_override` (Milestone 18) -- kalau disuplai,
        dipakai MENGGANTIKAN sample-mean expected returns yang biasanya
        diturunkan dari returns_matrix, HANYA untuk pelaporan
        expected_return/sharpe_ratio di hasil akhir (TIDAK memengaruhi
        weights -- min-variance tidak pernah memakai expected returns
        dalam optimasinya, murni meminimalkan variance). Dipakai
        BlackLittermanService untuk melaporkan return portfolio
        berdasarkan posterior returns Black-Litterman, BUKAN sample
        mean historis -- covariance matrix TETAP dari returns_matrix
        yang sama (TIDAK ADA engine optimasi kedua, murni substitusi
        vektor return yang dipakai di langkah pelaporan akhir).
        """
        returns_array = np.array(returns_matrix)
        expected_returns, cov_matrix = cls._annualize_inputs(returns_array)
        if expected_returns_override is not None:
            expected_returns = np.array(expected_returns_override, dtype=float)
        num_assets = len(expected_returns)

        weights = cp.Variable(num_assets)
        portfolio_variance = cp.quad_form(weights, cov_matrix)

        constraints = [cp.sum(weights) == 1, weights >= 0]
        problem = cp.Problem(cp.Minimize(portfolio_variance), constraints)
        problem.solve()
        cls._require_solved(problem, "minimum_variance_portfolio")

        return cls._build_result(weights.value, expected_returns, cov_matrix)

    @classmethod
    def maximum_sharpe_portfolio(
        cls,
        returns_matrix: list[list[float]],
        risk_free_rate: float = 0.02,
        expected_returns_override: list[float] | None = None,
    ) -> OptimizedPortfolio:
        """
        Mencari bobot portfolio yang MEMAKSIMALKAN Sharpe Ratio.

        Maksimalkan Sharpe Ratio bukan masalah convex secara langsung,
        jadi kita gunakan transformasi standar (Cornuejols & Tutuncu):
        mengubahnya menjadi masalah minimisasi variance dengan constraint
        excess return = 1, lalu menormalkan hasilnya kembali. Teknik ini
        umum dipakai untuk membuat Max Sharpe solvable sebagai QP oleh CVXPY.

        `expected_returns_override` (Milestone 18) -- kalau disuplai,
        MENGGANTIKAN sample-mean expected returns dalam OPTIMASI itu
        sendiri (beda dari minimum_variance_portfolio di atas -- di sini
        expected_returns memang dipakai langsung dalam constraint QP,
        jadi override-nya benar-benar MENGUBAH weights, bukan cuma
        pelaporan). Ini PERSIS mekanisme yang dipakai BlackLittermanService
        untuk "tilt" portfolio verhadap posterior returns (equilibrium +
        investor views) alih-alih sample mean historis -- covariance
        matrix TETAP dari returns_matrix yang sama, TIDAK ADA formulasi
        QP baru, hanya vektor expected_returns yang disubstitusi SEBELUM
        constraint dibangun.
        """
        returns_array = np.array(returns_matrix)
        expected_returns, cov_matrix = cls._annualize_inputs(returns_array)
        if expected_returns_override is not None:
            expected_returns = np.array(expected_returns_override, dtype=float)
        num_assets = len(expected_returns)
        excess_returns = expected_returns - risk_free_rate

        y = cp.Variable(num_assets)
        kappa = cp.Variable()

        constraints = [
            excess_returns @ y == 1,
            cp.sum(y) == kappa,
            y >= 0,
            kappa >= 0,
        ]
        problem = cp.Problem(cp.Minimize(cp.quad_form(y, cov_matrix)), constraints)
        problem.solve()
        cls._require_solved(problem, "maximum_sharpe_portfolio")

        # Penjaga tambahan (BUKAN duplikasi _require_solved di atas):
        # secara matematis kappa=sum(y) TIDAK BISA 0 pada solusi optimal
        # yang valid (constraint excess_returns @ y == 1 dengan y >= 0
        # mengharuskan y punya massa positif), tapi presisi
        # floating-point solver TETAP bisa menghasilkan kappa.value
        # yang sangat kecil mendekati nol -- membagi dengan itu akan
        # menghasilkan bobot yang meledak (bukan NaN/Infinity murni,
        # tapi angka yang secara praktis tidak bermakna). Ditolak
        # eksplisit, TIDAK PERNAH diam-diam menghasilkan bobot yang
        # tidak stabil secara numerik.
        if abs(kappa.value) < 1e-10:
            raise InvalidPortfolioError(
                "maximum_sharpe_portfolio: kappa terlalu dekat dengan nol "
                f"(kappa={kappa.value!r}) -- solusi optimal degenerate secara numerik, "
                "bobot portfolio TIDAK dikembalikan supaya tidak mengarang hasil yang "
                "tidak stabil."
            )

        weights = y.value / kappa.value
        return cls._build_result(weights, expected_returns, cov_matrix, risk_free_rate)

    @classmethod
    def risk_parity_portfolio(cls, returns_matrix: list[list[float]]) -> OptimizedPortfolio:
        """
        Mencari bobot portfolio Equal Risk Contribution (ERC) -- setiap
        aset menyumbang porsi risiko portfolio yang KIRA-KIRA SAMA,
        BUKAN bobot yang sama (equal weight != equal risk contribution;
        aset dengan variance/covariance lebih tinggi harus dapat bobot
        LEBIH KECIL supaya kontribusi risikonya seimbang dengan aset
        yang lebih tenang).

        DEFINISI MATEMATIS (untuk bobot w, covariance matrix Σ, N aset):
        - portfolio variance:            sigma_p^2 = w^T . Sigma . w
        - portfolio volatility:          sigma_p    = sqrt(sigma_p^2)
        - marginal contribution to risk: MCR_i = (Sigma . w)_i / sigma_p
        - risk contribution:             RC_i  = w_i * MCR_i
        - target Risk Parity:            RC_i ~= sigma_p / N untuk semua i

        FORMULASI -- konveks (Spinu 2013; Maillard, Roncalli & Teiletche
        2010), BUKAN ERC non-linear yang butuh solver iteratif terpisah
        (mis. scipy.optimize) -- CVXPY (engine yang SAMA dipakai
        minimum_variance_portfolio/maximum_sharpe_portfolio di atas,
        TIDAK ADA engine optimasi kedua) SUDAH cukup:

            minimize   0.5 * y^T . Sigma . y - sum(log(y_i))
            subject to y >= 1e-8   (domain log, epsilon kecil bukan 0)

        lalu w = y / sum(y) (normalisasi ke sum(w)=1). Ini TERBUKTI
        (Spinu 2013, Theorem 1) menghasilkan solusi ERC yang sama
        persis dengan solusi non-linear RC_i = sigma_p/N untuk semua i,
        KARENA kondisi first-order dari problem konveks ini
        (Sigma.y = 1/y, elementwise) SECARA ALJABAR ekuivalen dengan
        w_i * (Sigma.w)_i konstan untuk semua i setelah normalisasi --
        BUKAN pendekatan/aproksimasi, transformasi matematis eksak.
        `-sum(log(y_i))` adalah fungsi convex (negatif dari log yang
        concave), dijumlahkan dengan quadratic form yang convex (Sigma
        PSD) -- problem keseluruhan tetap convex, CVXPY DCP-compliant.

        Constraint sum(weights)=1 TIDAK ditambahkan secara eksplisit di
        sini (beda dari minimum_variance_portfolio/
        maximum_sharpe_portfolio) -- transformasi y->w SUDAH menjamin
        sum(w)=1 by construction (normalisasi), constraint tambahan
        akan redundant/mengubah domain y secara tidak perlu.

        Setiap aset HARUS punya variance > 0 (lihat
        _MIN_ASSET_VARIANCE_FOR_RISK_PARITY) -- aset dengan return
        konstan punya risk contribution 0 selamanya, tidak ada solusi
        ERC yang valid kalau ada aset seperti itu, ditolak eksplisit
        (bukan dibiarkan menghasilkan bobot yang meledak/unbounded --
        problem convex ini SECARA MATEMATIS unbounded below kalau ada
        kolom/baris nol di Sigma, karena -log(y_i) bisa dibuat sekecil
        mungkin dengan y_i -> infinity tanpa penalti quadratic yang
        menyeimbangkan).
        """
        returns_array = np.array(returns_matrix)
        expected_returns, cov_matrix = cls._annualize_inputs(returns_array)
        num_assets = len(expected_returns)

        if num_assets == 1:
            # Trivial: satu-satunya aset menyumbang 100% risiko yang
            # ada, ERC dengan N=1 selalu weights=[1.0] -- tidak perlu
            # solver (dan formulasi log-barrier di bawah butuh >=1
            # variable tapi secara matematis juga akan konvergen ke
            # [1.0], jalur eksplisit ini menghindari overhead solver
            # untuk kasus sepele).
            weights = np.array([1.0])
        else:
            asset_variances = np.diag(cov_matrix)
            if np.any(asset_variances <= _MIN_ASSET_VARIANCE_FOR_RISK_PARITY):
                raise InvalidPortfolioError(
                    "risk_parity_portfolio: setiap aset harus memiliki variance > 0 -- Equal "
                    "Risk Contribution tidak terdefinisi untuk aset dengan return konstan "
                    "(risk contribution aset tersebut akan selalu 0, tidak bisa disamakan "
                    "dengan aset lain secara matematis)."
                )

            y = cp.Variable(num_assets)
            constraints = [y >= 1e-8]
            objective = cp.Minimize(0.5 * cp.quad_form(y, cov_matrix) - cp.sum(cp.log(y)))
            problem = cp.Problem(objective, constraints)
            problem.solve()
            cls._require_solved(problem, "risk_parity_portfolio")

            y_value = np.asarray(y.value, dtype=float)
            y_sum = float(np.sum(y_value))
            if y_sum <= 0 or not np.all(np.isfinite(y_value)):
                raise InvalidPortfolioError(
                    "risk_parity_portfolio: solver menghasilkan solusi degenerate (jumlah y "
                    "<= 0 atau non-finite) -- bobot portfolio TIDAK dikembalikan supaya tidak "
                    "mengarang hasil yang tidak stabil secara numerik."
                )
            weights = y_value / y_sum

        return cls._build_result(weights, expected_returns, cov_matrix, include_risk_contributions=True)

    @classmethod
    def efficient_frontier(
        cls,
        returns_matrix: list[list[float]],
        num_points: int = 20,
    ) -> list[EfficientFrontierPoint]:
        """
        Membangun kurva Efficient Frontier: untuk setiap target return
        (dari minimum sampai maximum return aset individual), cari bobot
        portfolio dengan variance PALING RENDAH yang mencapai target itu.
        """
        returns_array = np.array(returns_matrix)
        expected_returns, cov_matrix = cls._annualize_inputs(returns_array)
        num_assets = len(expected_returns)

        min_return = float(np.min(expected_returns))
        max_return = float(np.max(expected_returns))
        target_returns = np.linspace(min_return, max_return, num_points)

        frontier_points = []
        for target in target_returns:
            weights = cp.Variable(num_assets)
            portfolio_variance = cp.quad_form(weights, cov_matrix)

            constraints = [
                cp.sum(weights) == 1,
                weights >= 0,
                expected_returns @ weights == target,
            ]
            problem = cp.Problem(cp.Minimize(portfolio_variance), constraints)
            problem.solve()

            if weights.value is None:
                continue

            variance = PortfolioMathService.portfolio_variance(weights.value, cov_matrix)
            volatility = PortfolioMathService.portfolio_volatility(variance)
            frontier_points.append(EfficientFrontierPoint(
                target_return=float(target),
                volatility=volatility,
                weights=weights.value.tolist(),
            ))

        return frontier_points

    @staticmethod
    def _risk_contributions(
        weights: np.ndarray, cov_matrix: np.ndarray, portfolio_volatility: float
    ) -> tuple[list[float], list[float]]:
        """
        MCR_i = (Sigma . w)_i / sigma_p (marginal contribution to risk)
        RC_i  = w_i * MCR_i (risk contribution) -- Sum(RC_i) = sigma_p
        normalized_i = RC_i / sigma_p -- Sum(normalized_i) = 1

        portfolio_volatility <= 0 (SEHARUSNYA tidak pernah terjadi
        untuk risk_parity_portfolio() setelah guard variance>0, tapi
        dijaga di sini juga karena _build_result dipanggil use case
        lain juga) -- dikembalikan sebagai 0.0 per aset, TIDAK PERNAH
        membagi dengan nol.
        """
        if portfolio_volatility <= 0:
            zeros = [0.0] * len(weights)
            return zeros, zeros

        marginal_contributions = (cov_matrix @ weights) / portfolio_volatility
        risk_contributions = weights * marginal_contributions
        normalized_risk_contributions = risk_contributions / portfolio_volatility
        return risk_contributions.tolist(), normalized_risk_contributions.tolist()

    @staticmethod
    def _build_result(
        weights: np.ndarray,
        expected_returns: np.ndarray,
        cov_matrix: np.ndarray,
        risk_free_rate: float = 0.0,
        include_risk_contributions: bool = False,
    ) -> OptimizedPortfolio:
        """Menghitung metrik ringkasan (return, volatility, Sharpe) dari bobot portfolio."""
        portfolio_return = PortfolioMathService.portfolio_expected_return(weights, expected_returns)
        variance = PortfolioMathService.portfolio_variance(weights, cov_matrix)
        portfolio_volatility = PortfolioMathService.portfolio_volatility(variance)
        sharpe = PortfolioMathService.sharpe_ratio(portfolio_return, risk_free_rate, portfolio_volatility)

        risk_contributions = None
        normalized_risk_contributions = None
        if include_risk_contributions:
            risk_contributions, normalized_risk_contributions = (
                PortfolioOptimizationService._risk_contributions(weights, cov_matrix, portfolio_volatility)
            )

        return OptimizedPortfolio(
            weights=weights.tolist(),
            expected_return=portfolio_return,
            volatility=portfolio_volatility,
            sharpe_ratio=sharpe,
            risk_contributions=risk_contributions,
            normalized_risk_contributions=normalized_risk_contributions,
        )
