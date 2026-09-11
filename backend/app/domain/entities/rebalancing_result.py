"""
Domain Entity: RebalancingResult

Merepresentasikan hasil lengkap dari satu simulasi Portfolio
Rebalancing (Milestone 20) -- lihat PortfolioRebalancingService.
"""

from dataclasses import dataclass
from datetime import date as date_type


@dataclass(frozen=True)
class RebalanceEvent:
    """
    Satu kejadian rebalance -- portfolio digeser dari bobot hasil drift
    (`weights_before`) kembali ke `target_weights`.

    - date: tanggal kejadian (baris returns_matrix, BUKAN tanggal masa
      depan -- rebalance HANYA memakai informasi sampai tanggal ini).
    - reason: "PERIODIC" (batas periode kalender tercapai) atau
      "THRESHOLD" (deviasi bobot melebihi threshold yang dikonfigurasi).
    - turnover: one-way turnover = Σ|target_i - drifted_i| / 2 (desimal,
      mis. 0.10 = 10% dari nilai portfolio berpindah aset).
    - cost: biaya transaksi dalam DOLAR untuk rebalance ini (M19 cost
      model diterapkan pada turnover -- lihat PortfolioRebalancingService).
    """

    date: date_type
    reason: str
    turnover: float
    cost: float


@dataclass(frozen=True)
class RebalancingResult:
    """
    Hasil simulasi rebalancing -- SATU deret waktu portfolio (bukan per
    aset), dari drift harian + rebalance events + biaya transaksi M19.

    - total_return/gross_return/total_transaction_cost: SAMA PERSIS
      konvensi BacktestResult Milestone 19 (gross = TANPA cost sama
      sekali, net = SUDAH termasuk cost, total_transaction_cost dalam
      dolar = gross_equity_curve akhir - net_equity_curve akhir).
    - annualized_return/annualized_volatility/sharpe_ratio/
      sortino_ratio/max_drawdown: dihitung dari NET return series
      (SUDAH termasuk cost), konvensi annualization SAMA (252 trading
      days/tahun) dengan BacktestingService/PortfolioMathService.
    - num_rebalances/total_turnover/total_transaction_cost: agregat
      dari `events` -- HANYA field yang bisa dihitung jujur dari
      representasi weight-drift + return harian yang ada (TIDAK ADA
      data fill/order per-transaksi, lihat docstring modul
      PortfolioRebalancingService).
    """

    net_equity_curve: list[float]
    gross_equity_curve: list[float]
    total_return: float
    gross_return: float
    annualized_return: float
    annualized_volatility: float
    sharpe_ratio: float
    sortino_ratio: float
    max_drawdown: float
    num_rebalances: int
    total_turnover: float
    total_transaction_cost: float
    events: list[RebalanceEvent]
