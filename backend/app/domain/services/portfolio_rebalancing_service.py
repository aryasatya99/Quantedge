"""
Domain Service: PortfolioRebalancingService (Milestone 20)

Engine simulasi rebalancing PORTFOLIO-LEVEL: menerima deret return
harian N-aset yang SUDAH diresolusi (returns_matrix, SAMA format
dengan yang dipakai PortfolioOptimizationService/PortfolioMathService)
plus tanggal per baris, lalu mensimulasikan bagaimana portfolio
berevolusi kalau bobotnya dijaga tetap dekat `target_weights` lewat
rebalancing periodik atau threshold-based.

BUKAN broker/execution simulator -- TIDAK ADA order/fill/harga
eksekusi diskrit di mana pun di sini (SAMA prinsip dengan
BacktestingService, lihat docstring modul tsb). Engine ini murni
beroperasi pada BOBOT portfolio & return aset harian yang SUDAH ADA,
BUKAN engine backtest kedua -- TIDAK memanggil BacktestingService sama
sekali, tapi REUSE PERSIS model biaya transaksi Milestone 19
(commission/slippage/spread proporsional terhadap turnover + fixed_fee
per rebalance event), hanya basis turnover-nya PORTFOLIO-LEVEL (Σ|Δw|/2)
bukan position_changes single-asset seperti BacktestingService.

ALGORITMA (per hari t, urutan SESUAI `dates`, TIDAK PERNAH memakai
informasi masa depan):
1. Terapkan return aset hari ini ke bobot yang SEDANG dipegang
   (drift): w_drift = w * (1+r_t) / (1 + w . r_t).
2. Tentukan apakah rebalance diperlukan HARI INI (lihat mode di bawah)
   berdasarkan w_drift & tanggal hari ini SAJA -- tidak pernah melihat
   return/tanggal setelah hari ini.
3. Kalau ya: turnover = Σ|target_i - w_drift_i| / 2 (one-way turnover,
   konvensi standar -- setengah dari jumlah selisih absolut karena
   setiap dolar yang dijual dari satu aset dibeli persis di aset lain,
   dihitung sekali bukan dua kali). Biaya = turnover * nilai_portfolio
   * (commission_rate+slippage_rate+spread_cost_rate) + fixed_fee
   (biaya PROPORSIONAL M19 diterapkan ke turnover, fixed_fee dikurangkan
   LANGSUNG dari nilai portfolio dolar -- SAMA PERSIS prinsip M19,
   BUKAN sistem biaya baru). Bobot direset PERSIS ke target_weights.
4. Kalau tidak: bobot TETAP w_drift (portfolio terus "drift" sampai
   rebalance berikutnya).

GROSS vs NET (SAMA PERSIS prinsip M19 BacktestingService): lintasan
BOBOT (kapan rebalance terjadi & berapa turnover) TIDAK BERGANTUNG pada
apakah biaya diterapkan -- reset bobot SELALU PERSIS ke target_weights
setelah rebalance TERLEPAS dari skala dolar portfolio (biaya hanya
mengurangi nilai dolar TOTAL, bukan rasio antar aset). Karena itu
gross_equity_curve & net_equity_curve mengikuti lintasan bobot YANG
SAMA PERSIS -- HANYA nilai dolar net yang dikurangi biaya di setiap
rebalance event. Ini BUKAN dua simulasi terpisah (bandingkan dengan
BacktestingService yang menghitung gross via cumprod kedua dari return
mentah) -- di sini gross & net secara matematis WAJIB memiliki jadwal
rebalance yang identik, jadi dihitung dalam SATU pass.

MODE:
- PERIODIC (monthly/quarterly/yearly): rebalance pada observasi
  PERTAMA yang jatuh di periode kalender baru dibanding observasi
  sebelumnya (bulan/kuartal/tahun kalender berbeda) -- KONVENSI YANG
  DIPILIH karena returns_matrix HANYA berisi hari-hari perdagangan
  aktual (bukan setiap hari kalender), jadi "akhir bulan" tidak selalu
  ada sebagai observasi; observasi pertama periode baru adalah titik
  paling awal & paling tidak ambigu untuk merepresentasikan "rebalance
  di awal periode baru" tanpa mengarang hari perdagangan yang tidak
  ada di data. Observasi PERTAMA di seluruh deret TIDAK PERNAH memicu
  rebalance periodik (dianggap alokasi awal, bukan rebalance).
- THRESHOLD: rebalance pada observasi PERTAMA di mana deviasi absolut
  MAKSIMUM (Σ across asset, diambil max) antara bobot hasil drift &
  target_weights melebihi `threshold` (STRICT >, bukan >=) --
  threshold=0.0 valid (rebalance setiap kali ada deviasi apa pun,
  termasuk observasi pertama kalau initial_weights != target_weights).

TIDAK ADA rebalancing engine kedua/duplikat -- PortfolioOptimizationService
TIDAK dipanggil di sini sama sekali (target_weights SUDAH ditentukan
caller, BUKAN dicari ulang tiap rebalance -- kalau user ingin
re-optimize di setiap rebalance, itu di luar scope Milestone 20 ini,
lihat KNOWN LIMITATIONS pada laporan milestone).
"""

from dataclasses import dataclass
from datetime import date as date_type
from enum import Enum

import numpy as np

from app.domain.entities.rebalancing_result import RebalanceEvent, RebalancingResult
from app.domain.exceptions.domain_exceptions import InvalidPortfolioError

_TRADING_DAYS_PER_YEAR = 252
_WEIGHT_SUM_TOLERANCE = 1e-4
_MIN_OBSERVATIONS = 1


class RebalanceMode(str, Enum):
    PERIODIC = "PERIODIC"
    THRESHOLD = "THRESHOLD"


class RebalanceFrequency(str, Enum):
    MONTHLY = "MONTHLY"
    QUARTERLY = "QUARTERLY"
    YEARLY = "YEARLY"


@dataclass(frozen=True)
class RebalancingConfig:
    """
    Konfigurasi rebalancing -- lihat docstring modul untuk penjelasan
    lengkap tiap mode. `initial_weights=None` (default) berarti
    portfolio DIMULAI persis di `target_weights` (tidak ada drift awal
    sebelum observasi pertama).
    """

    mode: RebalanceMode
    target_weights: list[float]
    frequency: RebalanceFrequency | None = None
    threshold: float | None = None
    initial_weights: list[float] | None = None
    commission_rate: float = 0.0
    slippage_rate: float = 0.0
    spread_cost_rate: float = 0.0
    fixed_fee: float = 0.0


def _period_key(d: date_type, frequency: RebalanceFrequency) -> tuple[int, int]:
    if frequency == RebalanceFrequency.MONTHLY:
        return (d.year, d.month)
    if frequency == RebalanceFrequency.QUARTERLY:
        return (d.year, (d.month - 1) // 3)
    return (d.year, 0)


class PortfolioRebalancingService:
    """Domain service untuk simulasi rebalancing portfolio-level (Milestone 20)."""

    @staticmethod
    def _validate_weights_vector(weights: list[float], num_assets: int, field_name: str) -> np.ndarray:
        if len(weights) != num_assets:
            raise InvalidPortfolioError(
                f"{field_name} berjumlah {len(weights)}, tapi returns_matrix punya "
                f"{num_assets} aset"
            )
        array = np.array(weights, dtype=float)
        if not np.all(np.isfinite(array)):
            raise InvalidPortfolioError(f"{field_name} tidak boleh mengandung NaN/Infinity")
        if not np.isclose(np.sum(array), 1.0, atol=_WEIGHT_SUM_TOLERANCE):
            raise InvalidPortfolioError(
                f"{field_name} harus berjumlah 1.0 (Σw=1) -- jumlah saat ini: {float(np.sum(array))}"
            )
        if np.any(array < -1e-9):
            raise InvalidPortfolioError(
                f"{field_name} tidak boleh negatif -- short-selling belum didukung"
            )
        return array

    @classmethod
    def _validate(
        cls,
        dates: list[date_type],
        returns_matrix: list[list[float]],
        config: RebalancingConfig,
        initial_capital: float,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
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
        if len(dates) != len(returns_matrix):
            raise InvalidPortfolioError(
                f"dates berjumlah {len(dates)}, tapi returns_matrix punya {len(returns_matrix)} baris"
            )

        returns_array = np.array(returns_matrix, dtype=float)
        if not np.all(np.isfinite(returns_array)):
            raise InvalidPortfolioError("returns_matrix tidak boleh mengandung NaN/Infinity")

        num_assets = returns_array.shape[1]
        target = cls._validate_weights_vector(config.target_weights, num_assets, "target_weights")
        initial = (
            cls._validate_weights_vector(config.initial_weights, num_assets, "initial_weights")
            if config.initial_weights is not None
            else target.copy()
        )

        if config.mode == RebalanceMode.PERIODIC and config.frequency is None:
            raise InvalidPortfolioError("frequency wajib diisi untuk mode PERIODIC")
        if config.mode == RebalanceMode.THRESHOLD:
            if config.threshold is None:
                raise InvalidPortfolioError("threshold wajib diisi untuk mode THRESHOLD")
            if not np.isfinite(config.threshold):
                raise InvalidPortfolioError("threshold tidak boleh NaN/Infinity")
            if config.threshold < 0:
                raise InvalidPortfolioError("threshold tidak boleh negatif")

        for rate_name, rate_value in (
            ("commission_rate", config.commission_rate),
            ("slippage_rate", config.slippage_rate),
            ("spread_cost_rate", config.spread_cost_rate),
            ("fixed_fee", config.fixed_fee),
        ):
            if not np.isfinite(rate_value):
                raise InvalidPortfolioError(f"{rate_name} tidak boleh NaN/Infinity")
            if rate_value < 0:
                raise InvalidPortfolioError(f"{rate_name} tidak boleh negatif")

        if not np.isfinite(initial_capital) or initial_capital <= 0:
            raise InvalidPortfolioError("initial_capital harus > 0 dan finite")

        return returns_array, target, initial

    @classmethod
    def run(
        cls,
        dates: list[date_type],
        returns_matrix: list[list[float]],
        config: RebalancingConfig,
        initial_capital: float = 10_000.0,
    ) -> RebalancingResult:
        returns_array, target, weights = cls._validate(dates, returns_matrix, config, initial_capital)

        cost_rate = config.commission_rate + config.slippage_rate + config.spread_cost_rate

        net_value = initial_capital
        gross_value = initial_capital
        net_equity_curve: list[float] = []
        gross_equity_curve: list[float] = []
        events: list[RebalanceEvent] = []

        last_period_key = _period_key(dates[0], config.frequency) if config.frequency else None

        for t, d in enumerate(dates):
            day_returns = returns_array[t]
            portfolio_return = float(weights @ day_returns)

            weights = weights * (1 + day_returns) / (1 + portfolio_return)
            net_value = net_value * (1 + portfolio_return)
            gross_value = gross_value * (1 + portfolio_return)

            should_rebalance = False
            reason: str | None = None

            if config.mode == RebalanceMode.PERIODIC:
                period_key = _period_key(d, config.frequency)
                if t > 0 and period_key != last_period_key:
                    should_rebalance = True
                    reason = "PERIODIC"
                last_period_key = period_key
            else:
                deviation = float(np.max(np.abs(weights - target)))
                if deviation > config.threshold:
                    should_rebalance = True
                    reason = "THRESHOLD"

            if should_rebalance:
                turnover = float(np.sum(np.abs(target - weights))) / 2.0
                cost = turnover * net_value * cost_rate + (config.fixed_fee if turnover > 0 else 0.0)
                net_value -= cost
                weights = target.copy()

                events.append(RebalanceEvent(date=d, reason=reason, turnover=turnover, cost=cost))

            net_equity_curve.append(net_value)
            gross_equity_curve.append(gross_value)

        return cls._build_result(initial_capital, net_equity_curve, gross_equity_curve, events)

    @staticmethod
    def _build_result(
        initial_capital: float,
        net_equity_curve: list[float],
        gross_equity_curve: list[float],
        events: list[RebalanceEvent],
    ) -> RebalancingResult:
        net_array = np.array(net_equity_curve, dtype=float)
        gross_array = np.array(gross_equity_curve, dtype=float)

        total_return = float(net_array[-1] / initial_capital - 1)
        gross_return = float(gross_array[-1] / initial_capital - 1)
        total_transaction_cost = float(gross_array[-1] - net_array[-1])

        previous = np.concatenate(([initial_capital], net_array[:-1]))
        net_returns = net_array / previous - 1

        num_periods = len(net_returns)
        years = num_periods / _TRADING_DAYS_PER_YEAR
        annualized_return = float((1 + total_return) ** (1 / years) - 1) if years > 0 else 0.0

        annualized_volatility = (
            float(np.std(net_returns, ddof=1) * np.sqrt(_TRADING_DAYS_PER_YEAR))
            if num_periods > 1
            else 0.0
        )
        sharpe_ratio = (
            float(annualized_return / annualized_volatility) if annualized_volatility > 0 else 0.0
        )

        downside = net_returns[net_returns < 0]
        downside_deviation = (
            float(np.std(downside, ddof=1) * np.sqrt(_TRADING_DAYS_PER_YEAR)) if len(downside) > 1 else 0.0
        )
        sortino_ratio = (
            float(annualized_return / downside_deviation) if downside_deviation > 0 else 0.0
        )

        running_max = np.maximum.accumulate(net_array)
        drawdown = (net_array - running_max) / running_max
        max_drawdown = float(abs(drawdown.min()))

        return RebalancingResult(
            net_equity_curve=net_array.tolist(),
            gross_equity_curve=gross_array.tolist(),
            total_return=total_return,
            gross_return=gross_return,
            annualized_return=annualized_return,
            annualized_volatility=annualized_volatility,
            sharpe_ratio=sharpe_ratio,
            sortino_ratio=sortino_ratio,
            max_drawdown=max_drawdown,
            num_rebalances=len(events),
            total_turnover=float(sum(e.turnover for e in events)),
            total_transaction_cost=total_transaction_cost,
            events=events,
        )
