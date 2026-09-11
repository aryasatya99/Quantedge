"""
Domain Entity: StrategyComparisonResult

Hasil PERBANDINGAN dua backtest yang SUDAH dihitung (ML walk-forward
strategy vs baseline Buy & Hold) -- BUKAN duplikasi BacktestResult,
murni SELISIH field-per-field dari dua hasil yang sudah ada. Lihat
StrategyComparisonService untuk cara hasil ini dibangun (delegasi
penuh ke BacktestingService untuk kedua backtest, TIDAK ADA kalkulasi
P&L/risk/trade baru di sini).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class StrategyComparisonResult:
    """
    Perbandingan performa ML walk-forward strategy vs baseline Buy &
    Hold, DIEVALUASI PADA PERIODE YANG SAMA PERSIS (lihat
    CompareMlStrategyToBaselineUseCase -- baseline posisi 0 selama
    training_window, lalu 1 setelahnya, PERSIS jendela out-of-sample
    yang sama dipakai ML). `*_difference` = ml - baseline (positif
    berarti ML lebih baik untuk return/sharpe, TIDAK selalu untuk
    drawdown/volatility di mana angka lebih kecil = lebih baik --
    caller yang menafsirkan, service ini TIDAK menilai "lebih baik").
    """

    ml_total_return: float
    baseline_total_return: float
    return_difference: float

    ml_annualized_return: float
    baseline_annualized_return: float

    ml_volatility: float
    baseline_volatility: float
    volatility_difference: float

    ml_sharpe_ratio: float
    baseline_sharpe_ratio: float
    sharpe_difference: float

    ml_max_drawdown: float
    baseline_max_drawdown: float
    drawdown_difference: float

    ml_num_trades: int
    baseline_num_trades: int

    ml_win_rate: float
    baseline_win_rate: float

    ml_outperformed: bool
