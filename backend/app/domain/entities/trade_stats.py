"""
Domain Entity: TradeStats

Statistik agregat dari daftar Trade yang direkonstruksi (lihat
TradeReconstructionService.compute_stats). Trade yang masih terbuka
di akhir data (is_open_at_end=True) DIKECUALIKAN dari seluruh
statistik win/loss di sini (belum direalisasi) -- tapi TETAP dihitung
di `total_trades`.

- trade_win_rate: winning_trades / closed_trades, 0.0 kalau tidak ada
  trade yang closed (BUKAN metrik `win_rate` yang sudah ada di
  BacktestResult -- itu period-based, ini trade-based, dua metrik
  yang TIDAK PERNAH boleh dianggap sama).
- profit_factor: sum(winning return) / abs(sum(losing return)). None
  kalau tidak ada losing trade (TIDAK PERNAH mengembalikan infinity).
- expectancy: rata-rata return_pct seluruh closed trade.
- average_win/average_loss/largest_win/largest_loss: None kalau tidak
  ada trade winning/losing yang sesuai (TIDAK PERNAH dikarang jadi 0).
- winning_streak/losing_streak: jumlah TERPANJANG closed trade
  beruntun yang win/loss (dalam urutan kronologis entry_index),
  0 kalau tidak ada closed trade sama sekali. Trade dengan
  return_pct == 0 (bukan win, bukan loss) MEMUTUS kedua streak
  (bukan bagian dari salah satunya) -- konsisten dengan definisi
  winner (`return_pct > 0`) & loser (`return_pct < 0`) yang sudah
  dipakai trade_win_rate/profit_factor di atas.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class TradeStats:
    total_trades: int
    winning_trades: int
    losing_trades: int
    trade_win_rate: float
    profit_factor: float | None
    expectancy: float
    average_win: float | None
    average_loss: float | None
    largest_win: float | None
    largest_loss: float | None
    winning_streak: int
    losing_streak: int
