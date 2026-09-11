"""
Domain Service: BacktestingService

Engine simulasi backtesting: menerima data harga historis dan sinyal
dari sebuah Strategy, lalu mensimulasikan bagaimana portfolio akan
berkinerja jika strategi tersebut benar-benar dijalankan di masa lalu.

PENCEGAHAN LOOK-AHEAD BIAS (sangat penting):
Sinyal di index [i] dihasilkan dari data SAMPAI index [i]. Tapi kita
TIDAK BOLEH langsung menerapkan sinyal itu ke return pada index [i]
yang sama -- karena return index [i] merepresentasikan pergerakan harga
DARI index [i-1] ke [i], yang sudah "terjadi" sebelum sinyal index [i]
sempat diketahui. Solusinya: sinyal di-shift(1) sebelum dikalikan
dengan return, memastikan kita hanya "trading" berdasarkan sinyal yang
sudah diketahui SEBELUM periode return tersebut terjadi.

MODEL SLIPPAGE (opsional, `slippage_pct`, default 0.0):
Engine ini SEPENUHNYA berbasis return (close-to-close) -- TIDAK ADA
konsep harga eksekusi/fill diskrit (tidak ada "beli di harga X") di
mana pun dalam simulasi ini, baik untuk raw-array maupun
historical-data flow (keduanya HANYA menerima deret `close`, bahkan
saat data sumbernya OHLCV lengkap -- lihat
BacktestStrategyFromHistoricalDataUseCase). Karena tidak ada level
harga eksekusi untuk "digeser", slippage TIDAK BISA dimodelkan sebagai
penyesuaian harga entry/exit terpisah tanpa merombak total engine ini
jadi price-level/fill-based -- itu di luar scope perubahan minimal ini.
Sebagai gantinya, slippage dimodelkan lewat MEKANISME YANG SAMA PERSIS
dengan transaction_cost_pct yang sudah ada: potongan return pada hari
posisi berubah, proporsional terhadap besar perubahan posisi
(`position_changes.abs()`), TIDAK PERNAH bergantung pada harga
masa depan (persis titik waktu yang sama dengan transaction cost,
jadi tidak menambah risiko look-ahead apa pun). Ini adalah simplifikasi
standar untuk vectorized return-based backtester (dipakai banyak
framework backtesting saat tidak ada simulasi fill per-order), BUKAN
data yang dikarang -- didokumentasikan secara eksplisit di sini, bukan
disembunyikan. `slippage_pct` dan `transaction_cost_pct` adalah DUA
TERM TERPISAH (masing-masing bisa 0 independen) -- TIDAK PERNAH
digabung jadi satu rate sebelum dikurangkan, supaya kontribusi
masing-masing tetap bisa diverifikasi terpisah (lihat test suite).

MILESTONE 19 -- TRANSACTION COST & EXECUTION REALISM:
Dua term BARU ditambahkan di sini, KEDUANYA opsional & default 0.0
(hasil backtest existing TIDAK berubah sama sekali kalau tidak
disuplai -- lihat test regression "zero-cost identik dengan engine
lama"):

- `spread_cost_pct`: bid-ask spread, dimodelkan SEBAGAI PARAMETER
  EKSEKUSI YANG BISA DIKONFIGURASI (SAMA PERSIS mekanisme
  transaction_cost_pct/slippage_pct -- proporsional terhadap
  position_changes.abs()), BUKAN dari data bid/ask historis riil
  (aplikasi ini TIDAK PUNYA sumber data bid/ask -- mengarang deret
  bid/ask historis DILARANG KERAS oleh brief task ini). ANGKA HARUS
  DIISI CALLER, bukan diturunkan dari mana pun.
- `fixed_fee`: biaya TETAP dalam dolar per transaksi (bukan
  persentase) -- BEDA secara fundamental dari 3 term proporsional di
  atas, karena butuh basis notional (equity dalam dolar) untuk
  dikonversi jadi dampak return. Engine ini SUDAH punya notional
  (equity_curve, dalam dolar) sehingga fixed_fee BISA dimodelkan
  secara EXACT (bukan aproksimasi) TANPA mengarang data fill/order:
  setiap kali posisi berubah, `fixed_fee` dikurangkan LANGSUNG dari
  equity dalam dolar pada periode itu (SEBELUM compounding periode
  berikutnya) -- dihitung lewat loop sekuensial murni karena efeknya
  compound (fee mengurangi notional yang dipakai utk trade berikutnya),
  TIDAK bisa divektorisasi sebagai `cumprod()` tunggal seperti 3 term
  proporsional di atas. Return efektif PER PERIODE kemudian DITURUNKAN
  ULANG dari equity_curve yang sudah termasuk fixed_fee (lihat
  `_apply_fixed_fee_and_derive_returns`) -- SATU sumber angka
  (equity_curve <-> returns SELALU konsisten), dipakai utk SEMUA
  metrik turunan (Sharpe/Sortino/volatility/drawdown), TIDAK ADA
  metrik yang dihitung dari return series yang berbeda dengan
  equity_curve yang dilaporkan.

GROSS vs NET (Milestone 19): `gross_return` (Milestone 19, field baru
di BacktestResult) dihitung dari return strategi TANPA cost SAMA
SEKALI (transaction_cost_pct/slippage_pct/spread_cost_pct/fixed_fee
semuanya diabaikan) -- BUKAN backtest kedua, murni cumprod kedua dari
`strategy_returns` yang SUDAH dihitung (return mentah, sebelum cost
apa pun dikurangi), biaya komputasi diabaikan (O(n) tambahan pada
array yang sudah ada di memory). `total_transaction_cost` (dolar) =
`gross_equity_curve[-1] - equity_curve[-1]` -- SELALU 0.0 kalau semua
parameter cost = 0.0 (default), TIDAK PERNAH negatif untuk cost >= 0.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.domain.entities.backtest_result import BacktestResult
from app.domain.services.strategies.base_strategy import Strategy

_TRADING_DAYS_PER_YEAR = 252


@dataclass(frozen=True)
class BacktestSimulationState:
    """
    Hasil lengkap satu simulasi -- `result` sama persis dengan yang
    dikembalikan `BacktestingService.run()`, PLUS deret internal
    (`executed_position`, `strategy_returns_after_cost`) yang
    sebelumnya HANYA dibuang di dalam `run()`. Dipakai TradeReconstructionService
    untuk merekonstruksi trades TANPA menjalankan ulang simulasi
    (lihat BacktestingService.run_with_internal_state).
    """

    result: BacktestResult
    executed_position: pd.Series
    strategy_returns_after_cost: pd.Series


class BacktestingService:
    """Domain service untuk menjalankan backtest strategi trading."""

    @staticmethod
    def run(
        prices: pd.Series,
        strategy: Strategy,
        initial_capital: float = 10_000.0,
        transaction_cost_pct: float = 0.0,
        slippage_pct: float = 0.0,
        spread_cost_pct: float = 0.0,
        fixed_fee: float = 0.0,
    ) -> BacktestResult:
        """
        Menjalankan backtest lengkap: generate sinyal, simulasikan
        eksekusi (dengan shift untuk mencegah look-ahead bias), dan
        hitung seluruh metrik performa.
        """
        return BacktestingService.run_with_internal_state(
            prices,
            strategy,
            initial_capital,
            transaction_cost_pct,
            slippage_pct,
            spread_cost_pct,
            fixed_fee,
        ).result

    @staticmethod
    def run_with_internal_state(
        prices: pd.Series,
        strategy: Strategy,
        initial_capital: float = 10_000.0,
        transaction_cost_pct: float = 0.0,
        slippage_pct: float = 0.0,
        spread_cost_pct: float = 0.0,
        fixed_fee: float = 0.0,
    ) -> BacktestSimulationState:
        """
        SAMA PERSIS dengan `run()` (rumus/kalkulasi tidak berubah sama
        sekali) -- bedanya mengembalikan juga `executed_position` &
        `strategy_returns_after_cost` yang sebelumnya dibuang begitu
        `BacktestResult` selesai dibangun. `run()` sendiri sekarang
        cuma wrapper tipis di atas method ini untuk menjaga
        signature/return type publiknya persis seperti sebelumnya.
        """
        signals = strategy.generate_signals(prices)

        # Return harian aktual dari harga (pergerakan pasar sesungguhnya).
        daily_returns = prices.pct_change()

        # KUNCI ANTI LOOK-AHEAD BIAS: sinyal di-shift 1 periode.
        # Artinya posisi yang kita pegang PADA HARI INI ditentukan oleh
        # sinyal yang dihasilkan KEMARIN (dari data sampai kemarin),
        # bukan sinyal hari ini yang baru terbentuk.
        executed_position = signals.shift(1).fillna(0)

        strategy_returns = executed_position * daily_returns

        # Biaya transaksi dikenakan setiap kali posisi BERUBAH (entry/exit).
        position_changes = executed_position.diff().fillna(0)
        num_trades = int((position_changes != 0).sum())
        transaction_costs = position_changes.abs() * transaction_cost_pct
        # Slippage: term TERPISAH dari transaction cost (lihat docstring
        # modul) -- mekanisme sama (potongan proporsional terhadap
        # besar perubahan posisi), TIDAK PERNAH digabung jadi satu rate
        # sebelum dikurangkan, supaya kontribusi masing-masing tetap
        # bisa dihitung & diverifikasi terpisah.
        slippage_costs = position_changes.abs() * slippage_pct
        # Spread (Milestone 19): TERM KETIGA yang terpisah, mekanisme
        # SAMA PERSIS (lihat docstring modul) -- parameter eksekusi yang
        # dikonfigurasi caller, BUKAN diturunkan dari data bid/ask riil
        # (tidak ada sumbernya di aplikasi ini).
        spread_costs = position_changes.abs() * spread_cost_pct
        strategy_returns_after_proportional_cost = (
            strategy_returns - transaction_costs - slippage_costs - spread_costs
        ).fillna(0)

        if fixed_fee > 0:
            # fixed_fee (Milestone 19): dolar TETAP per transaksi, TIDAK
            # bisa divektorisasi sebagai pengurangan return proporsional
            # (butuh notional dolar aktual per periode, yang hanya ada
            # SETELAH compounding periode sebelumnya) -- lihat docstring
            # modul untuk penjelasan lengkap kenapa loop sekuensial di
            # sini BUKAN pendekatan yang mengarang data, melainkan
            # SATU-SATUNYA cara merepresentasikan biaya dolar tetap
            # secara exact dalam engine berbasis compounding return.
            equity_curve, strategy_returns_after_cost = (
                BacktestingService._apply_fixed_fee_and_derive_returns(
                    strategy_returns_after_proportional_cost,
                    position_changes,
                    initial_capital,
                    fixed_fee,
                )
            )
        else:
            strategy_returns_after_cost = strategy_returns_after_proportional_cost
            equity_curve = initial_capital * (1 + strategy_returns_after_cost).cumprod()

        total_return = float(equity_curve.iloc[-1] / initial_capital - 1)

        # Gross (TANPA cost sama sekali) vs Net (equity_curve di atas,
        # SUDAH termasuk semua cost yang diminta) -- Milestone 19.
        # BUKAN backtest kedua: cumprod kedua dari `strategy_returns`
        # (return mentah yang SUDAH dihitung di atas), murah secara
        # komputasi (O(n) pada array yang sudah di memory). Kalau semua
        # parameter cost = 0.0 (default), gross_equity_curve identik
        # persis dengan equity_curve -> total_transaction_cost = 0.0
        # eksak (diverifikasi test regression).
        gross_equity_curve = initial_capital * (1 + strategy_returns.fillna(0)).cumprod()
        gross_return = float(gross_equity_curve.iloc[-1] / initial_capital - 1)
        total_transaction_cost = float(gross_equity_curve.iloc[-1] - equity_curve.iloc[-1])

        num_periods = len(strategy_returns_after_cost)
        years = num_periods / _TRADING_DAYS_PER_YEAR
        annualized_return = float((1 + total_return) ** (1 / years) - 1) if years > 0 else 0.0

        annualized_volatility = float(
            strategy_returns_after_cost.std() * np.sqrt(_TRADING_DAYS_PER_YEAR)
        )

        sharpe_ratio = (
            float(annualized_return / annualized_volatility) if annualized_volatility > 0 else 0.0
        )

        # Sortino ratio: SAMA seperti sharpe_ratio tapi penyebutnya HANYA
        # downside deviation (std periode return NEGATIF, disetahunkan) --
        # BUKAN annualized_volatility penuh (yang juga menghitung upside).
        # <2 periode negatif -> std tidak terdefinisi (ddof=1) -> 0.0,
        # SAMA prinsip guard dengan sharpe_ratio saat volatility=0.
        downside_periods = strategy_returns_after_cost[strategy_returns_after_cost < 0]
        downside_deviation = (
            float(downside_periods.std() * np.sqrt(_TRADING_DAYS_PER_YEAR))
            if len(downside_periods) > 1
            else 0.0
        )
        sortino_ratio = (
            float(annualized_return / downside_deviation) if downside_deviation > 0 else 0.0
        )

        running_max = equity_curve.cummax()
        drawdown = (equity_curve - running_max) / running_max
        max_drawdown = float(abs(drawdown.min()))

        # Calmar ratio: annualized_return / max_drawdown. 0.0 kalau
        # max_drawdown=0 (TIDAK PERNAH infinity, SAMA prinsip guard
        # dengan sharpe_ratio/sortino_ratio).
        calmar_ratio = float(annualized_return / max_drawdown) if max_drawdown > 0 else 0.0

        # Drawdown duration & recovery (Milestone 15) -- diturunkan
        # MURNI dari equity_curve/drawdown yang SUDAH dihitung di atas,
        # TIDAK ADA backtest/data kedua.
        #
        # max_drawdown_duration: run terpanjang periode berturut-turut
        # "underwater" (drawdown < 0) -- BUKAN durasi episode
        # max_drawdown spesifik, melainkan underwater run TERPANJANG
        # (bisa episode berbeda kalau drawdown terdalam justru cepat
        # pulih dibanding drawdown lain yang lebih dangkal tapi lama).
        is_underwater = (drawdown < 0).to_numpy()
        max_drawdown_duration = 0
        current_underwater_run = 0
        for underwater in is_underwater:
            if underwater:
                current_underwater_run += 1
                max_drawdown_duration = max(max_drawdown_duration, current_underwater_run)
            else:
                current_underwater_run = 0

        # recovery_duration: periode dari trough (titik terendah) episode
        # max_drawdown SAMPAI equity_curve pertama kali kembali >= puncak
        # sebelum episode itu. None kalau belum pulih sampai akhir data
        # -- TIDAK PERNAH dikarang jadi angka.
        trough_index = int(drawdown.to_numpy().argmin())
        peak_before_trough = float(running_max.iloc[trough_index])
        recovery_duration: int | None = None
        for offset, value in enumerate(equity_curve.iloc[trough_index:]):
            if value >= peak_before_trough:
                recovery_duration = offset
                break

        # recovery_factor: total_return / abs(max_drawdown) -- 0.0 kalau
        # max_drawdown=0 (TIDAK PERNAH infinity, SAMA prinsip guard).
        recovery_factor = float(total_return / max_drawdown) if max_drawdown > 0 else 0.0

        winning_periods = strategy_returns_after_cost[strategy_returns_after_cost > 0]
        losing_or_flat_periods = strategy_returns_after_cost[strategy_returns_after_cost <= 0]
        total_active_periods = len(winning_periods) + len(losing_or_flat_periods)
        win_rate = (
            float(len(winning_periods) / total_active_periods) if total_active_periods > 0 else 0.0
        )

        result = BacktestResult(
            total_return=total_return,
            annualized_return=annualized_return,
            annualized_volatility=annualized_volatility,
            sharpe_ratio=sharpe_ratio,
            sortino_ratio=sortino_ratio,
            calmar_ratio=calmar_ratio,
            max_drawdown=max_drawdown,
            max_drawdown_duration=max_drawdown_duration,
            recovery_duration=recovery_duration,
            recovery_factor=recovery_factor,
            num_trades=num_trades,
            win_rate=win_rate,
            equity_curve=equity_curve.tolist(),
            gross_return=gross_return,
            total_transaction_cost=total_transaction_cost,
        )
        return BacktestSimulationState(
            result=result,
            executed_position=executed_position,
            strategy_returns_after_cost=strategy_returns_after_cost,
        )

    @staticmethod
    def _apply_fixed_fee_and_derive_returns(
        strategy_returns_after_proportional_cost: pd.Series,
        position_changes: pd.Series,
        initial_capital: float,
        fixed_fee: float,
    ) -> tuple[pd.Series, pd.Series]:
        """
        Menerapkan fixed_fee (dolar tetap per transaksi) secara EXACT
        lewat loop sekuensial atas equity dalam dolar (lihat docstring
        modul untuk alasan lengkap ini TIDAK bisa divektorisasi sebagai
        pengurangan return proporsional biasa), lalu MENURUNKAN ULANG
        return efektif per periode dari equity_curve yang sudah
        termasuk fee tsb -- SATU sumber angka, equity_curve dan return
        series yang dikembalikan SELALU konsisten satu sama lain,
        dipakai bersama untuk SEMUA metrik turunan (Sharpe/Sortino/
        volatility/drawdown/dst) TANPA pengecualian.
        """
        trades = (position_changes != 0).to_numpy()
        proportional_returns = strategy_returns_after_proportional_cost.to_numpy()

        equity_values = np.empty(len(proportional_returns))
        equity = initial_capital
        for t in range(len(proportional_returns)):
            equity = equity * (1 + proportional_returns[t])
            if trades[t]:
                equity -= fixed_fee
            equity_values[t] = equity

        equity_curve = pd.Series(equity_values, index=strategy_returns_after_proportional_cost.index)

        previous_equity = equity_curve.shift(1)
        previous_equity.iloc[0] = initial_capital
        effective_returns = (equity_curve / previous_equity - 1).fillna(0)

        return equity_curve, effective_returns
