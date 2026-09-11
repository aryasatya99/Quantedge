"""
Domain Entity: Trade

Merepresentasikan satu trade (entry->exit) yang direkonstruksi dari
posisi INTERNAL yang sudah dihitung BacktestingService.run() (lihat
TradeReconstructionService) -- bukan hasil kalkulasi baru.

- entry_index/exit_index: index (bukan tanggal) relatif terhadap deret
  prices/equity_curve yang sama dipakai BacktestResult. Endpoint
  historical-data memetakan index ini ke tanggal riil di lapisan DTO
  (lihat backtest_dto.TradeOutput), TIDAK di sini -- entity domain ini
  tetap univérsal untuk ketiga flow (raw & historical).
- direction: strategi yang ada saat ini HANYA long ("long"), TIDAK
  PERNAH "short" (base_strategy.py/dynamic_strategy.py cuma
  menghasilkan sinyal 1/0). Field ini tetap eksplisit (bukan
  hard-coded di API) supaya strategi short di masa depan tidak butuh
  migrasi skema.
- return_pct: compounded strategy_returns_after_cost SELAMA trade ini
  (SUDAH termasuk transaction_cost_pct & slippage_pct) -- KONSISTEN
  dengan equity_curve/total_return yang sudah ada, bukan rumus return
  baru (lihat TradeReconstructionService untuk definisi batas index
  yang presisi).
- is_open_at_end: True kalau posisi masih terbuka di akhir data
  (belum ada exit). Trade seperti ini TETAP masuk daftar trades, TAPI
  dikecualikan dari TradeStats.trade_win_rate/profit_factor (belum
  direalisasi, jadi bukan win/loss).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Trade:
    entry_index: int
    exit_index: int
    direction: str
    return_pct: float
    holding_periods: int
    is_open_at_end: bool
