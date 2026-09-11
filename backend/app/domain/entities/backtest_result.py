"""
Domain Entity: BacktestResult

Merepresentasikan hasil lengkap dari satu proses backtesting strategi
trading terhadap data historis.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class BacktestResult:
    """
    Hasil backtesting strategi trading.

    - total_return: return total selama periode backtest (desimal, misal 0.25 = 25%)
    - annualized_return: return yang disetahunkan (CAGR)
    - annualized_volatility: volatilitas return yang disetahunkan
    - sharpe_ratio: rasio return terhadap risiko (diasumsikan risk-free rate = 0 untuk simplifikasi)
    - sortino_ratio: SAMA seperti sharpe_ratio (annualized_return / risiko), TAPI penyebutnya
      HANYA downside deviation (std periode return NEGATIF, disetahunkan) -- BUKAN
      annualized_volatility penuh. 0.0 kalau tidak ada periode return negatif sama sekali
      (TIDAK PERNAH infinity, konsisten dengan guard sharpe_ratio saat volatility=0).
    - calmar_ratio: annualized_return / max_drawdown. 0.0 kalau max_drawdown=0 (TIDAK PERNAH
      infinity, konsisten dengan guard sharpe_ratio/sortino_ratio).
    - max_drawdown: penurunan terbesar dari puncak ke lembah (desimal, misal 0.30 = 30%)
    - max_drawdown_duration: jumlah periode (baris equity_curve) TERPANJANG yang berturut-turut
      berada di bawah puncak sebelumnya ("underwater") -- BUKAN durasi drawdown TERBESAR secara
      spesifik, melainkan drawdown TERPANJANG (bisa jadi episode drawdown yang berbeda dari
      max_drawdown kalau drawdown terdalam justru cepat pulih). 0 kalau equity_curve tidak
      pernah turun dari puncaknya.
    - recovery_duration: jumlah periode dari titik TERENDAH (trough) episode max_drawdown
      sampai equity_curve PERTAMA KALI kembali >= puncak sebelum episode itu. None kalau belum
      pulih sampai akhir data yang tersedia -- TIDAK PERNAH dikarang jadi angka.
    - recovery_factor: total_return / abs(max_drawdown) -- 0.0 kalau max_drawdown=0 (TIDAK
      PERNAH infinity, konsisten dengan guard sharpe_ratio/sortino_ratio/calmar_ratio).
    - num_trades: jumlah total transaksi (entry+exit dihitung terpisah)
    - win_rate: proporsi trade yang menghasilkan profit
    - equity_curve: nilai portfolio dari waktu ke waktu (untuk divisualisasikan)
    - gross_return (Milestone 19): total_return TANPA transaction_cost_pct/
      slippage_pct/spread_cost_pct/fixed_fee sama sekali -- SAMA PERSIS
      total_return kalau semua parameter cost = 0.0 (default).
    - total_transaction_cost (Milestone 19): total biaya eksekusi dalam
      DOLAR (gross_equity_curve akhir - equity_curve akhir) -- SELALU
      0.0 kalau semua parameter cost = 0.0, TIDAK PERNAH negatif untuk
      cost >= 0.
    """

    total_return: float
    annualized_return: float
    annualized_volatility: float
    sharpe_ratio: float
    sortino_ratio: float
    calmar_ratio: float
    max_drawdown: float
    max_drawdown_duration: int
    recovery_duration: int | None
    recovery_factor: float
    num_trades: int
    win_rate: float
    equity_curve: list[float]
    gross_return: float = 0.0
    total_transaction_cost: float = 0.0
