"""
Domain Service: StrategyComparisonService

Membandingkan hasil DUA backtest yang SUDAH dihitung -- TIDAK ADA
kalkulasi P&L/risk/trade baru di sini, murni selisih field-per-field
dari dua `BacktestResult` (entity yang SUDAH ADA, lihat
app/domain/entities/backtest_result.py) yang sudah dihasilkan
BacktestingService yang sudah ada. Kedua backtest HARUS SUDAH
dievaluasi pada periode/initial_capital/transaction_cost_pct/
slippage_pct yang SAMA -- caller (lihat
CompareMlStrategyToBaselineUseCase) yang menjamin kesetaraan itu,
service ini murni menghitung selisih.
"""

from dataclasses import dataclass

from app.domain.entities.strategy_comparison import StrategyComparisonResult


@dataclass(frozen=True)
class ComparableBacktestMetrics:
    """
    Subset field BacktestResult yang relevan untuk perbandingan --
    TIDAK mengimpor BacktestResult langsung supaya service ini juga
    bisa menerima metrik ML walk-forward (yang membawa field yang
    sama tapi berasal dari DTO berbeda, lihat use case) tanpa coupling
    ke tipe use-case-layer.
    """

    total_return: float
    annualized_return: float
    annualized_volatility: float
    sharpe_ratio: float
    max_drawdown: float
    num_trades: int
    win_rate: float


class StrategyComparisonService:
    """Domain service pure untuk membandingkan dua hasil backtest yang sudah dihitung."""

    @staticmethod
    def compare(
        ml_metrics: ComparableBacktestMetrics,
        baseline_metrics: ComparableBacktestMetrics,
    ) -> StrategyComparisonResult:
        return StrategyComparisonResult(
            ml_total_return=ml_metrics.total_return,
            baseline_total_return=baseline_metrics.total_return,
            return_difference=ml_metrics.total_return - baseline_metrics.total_return,
            ml_annualized_return=ml_metrics.annualized_return,
            baseline_annualized_return=baseline_metrics.annualized_return,
            ml_volatility=ml_metrics.annualized_volatility,
            baseline_volatility=baseline_metrics.annualized_volatility,
            volatility_difference=(
                ml_metrics.annualized_volatility - baseline_metrics.annualized_volatility
            ),
            ml_sharpe_ratio=ml_metrics.sharpe_ratio,
            baseline_sharpe_ratio=baseline_metrics.sharpe_ratio,
            sharpe_difference=ml_metrics.sharpe_ratio - baseline_metrics.sharpe_ratio,
            ml_max_drawdown=ml_metrics.max_drawdown,
            baseline_max_drawdown=baseline_metrics.max_drawdown,
            drawdown_difference=ml_metrics.max_drawdown - baseline_metrics.max_drawdown,
            ml_num_trades=ml_metrics.num_trades,
            baseline_num_trades=baseline_metrics.num_trades,
            ml_win_rate=ml_metrics.win_rate,
            baseline_win_rate=baseline_metrics.win_rate,
            ml_outperformed=ml_metrics.total_return > baseline_metrics.total_return,
        )
