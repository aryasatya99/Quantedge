"""
Application DTOs untuk GenerateResearchAnalysisUseCase

Research Analysis mengagregasi hasil use case yang SUDAH ADA (backtest,
risk, factor regression, ML strategy comparison) menjadi SATU hasil
riset yang koheren -- TIDAK ADA field yang menduplikasi/meng-copy
struktur hasil yang sudah ada, output SETIAP section adalah objek
output use case yang SUDAH ADA (RunBacktestOutput, CalculateVarOutput,
RunFactorRegressionOutput, CompareMlStrategyToBaselineOutput) dipakai
LANGSUNG lewat komposisi, bukan disalin ulang field-by-field.
"""

from dataclasses import dataclass
from datetime import date

from app.application.dto.backtest_dto import RunBacktestOutput
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from app.application.dto.ml_strategy_comparison_dto import CompareMlStrategyToBaselineOutput
from app.application.dto.portfolio_theory_dto import AnalyzeCapmOutput, RunFactorRegressionOutput
from app.application.dto.risk_analytics_dto import CalculateVarOutput


@dataclass(frozen=True)
class GenerateResearchAnalysisInput:
    """
    Input untuk GenerateResearchAnalysisUseCase.

    Backtest (WAJIB) -- field SAMA PERSIS dengan RunBacktestInput
    (/backtest/run), dipakai APA ADANYA (TIDAK ADA duplikasi skema
    request backtest).

    Risk (opsional via `include_risk`) -- TIDAK butuh input tambahan:
    deret return strategi diturunkan dari equity_curve hasil backtest
    yang SAMA (lihat use case), persis pola yang sudah dipakai
    BacktestBenchmarkComparisonService.

    Factor (opsional) -- HANYA dihitung kalau `factor_returns`
    disuplai. `asset_returns` untuk regresi diturunkan dari
    equity_curve backtest yang SAMA (bukan input terpisah).

    ML (opsional) -- HANYA dihitung kalau `ml_features` disuplai.
    Field SAMA PERSIS dengan CompareMlStrategyToBaselineInput
    (kecuali `prices`, yang di-reuse dari input backtest di atas).
    """

    # Backtest (wajib) -- reuse RunBacktestInput
    prices: list[float]
    short_window: int
    long_window: int
    initial_capital: float = 10_000.0
    transaction_cost_pct: float = 0.0
    slippage_pct: float = 0.0
    include_trades: bool = False

    # Risk (opsional toggle, tidak butuh input tambahan)
    include_risk: bool = True
    var_confidence_level: float = 0.95

    # Benchmark (opsional -- Milestone 14, HANYA dihitung kalau
    # `benchmark_returns` disuplai). `asset_returns` untuk CAPM
    # diturunkan dari equity_curve backtest yang SAMA (bukan input
    # terpisah, SAMA PERSIS pola factor di bawah) -- HARUS berjumlah
    # observasi yang SAMA dengan strategy returns (divalidasi use
    # case), reuse AnalyzeCapmUseCase/CAPMService APA ADANYA, TIDAK ADA
    # rumus CAPM kedua.
    benchmark_returns: list[float] | None = None
    risk_free_rate: float = 0.02

    # Factor (opsional -- None berarti section ini tidak dihitung)
    factor_returns: dict[str, list[float]] | None = None

    # ML (opsional -- None berarti section ini tidak dihitung)
    ml_features: list[list[float]] | None = None
    ml_training_window: int = 252
    ml_prediction_horizon: int = 1
    ml_retrain_every: int = 20
    ml_min_training_observations: int | None = None
    ml_window_mode: str = "rolling"
    ml_threshold: float = 0.0


@dataclass(frozen=True)
class GenerateResearchAnalysisOutput:
    """
    Output GenerateResearchAnalysisUseCase -- KOMPOSISI hasil use case
    yang sudah ada, bukan struktur baru yang menduplikasi field.
    Section opsional (`risk`/`factor`/`ml_comparison`) bernilai None
    kalau tidak diminta/tidak disuplai inputnya -- TIDAK PERNAH
    dikarang jadi nilai default yang menyesatkan.
    """

    backtest: RunBacktestOutput
    risk: CalculateVarOutput | None
    benchmark: AnalyzeCapmOutput | None
    factor: RunFactorRegressionOutput | None
    ml_comparison: CompareMlStrategyToBaselineOutput | None
    insights: list[str]


@dataclass(frozen=True)
class GenerateResearchAnalysisFromHistoricalDataInput:
    """
    Input untuk GenerateResearchAnalysisFromHistoricalDataUseCase --
    SAMA PERSIS dengan GenerateResearchAnalysisInput, kecuali `prices`
    diganti `symbol`/`start_date`/`end_date` (harga diresolusi lewat
    Historical Market Data infra, bukan disuplai caller). Factor/ML
    TETAP butuh `factor_returns`/`ml_features` mentah dari caller kalau
    section itu diinginkan -- aplikasi ini tidak punya sumber SMB/HML/
    RMW/CMA maupun feature-engineering pipeline otomatis dari harga
    historis, jadi kedua section itu tetap opsional/None secara default.
    """

    symbol: str
    start_date: date
    end_date: date
    short_window: int
    long_window: int
    initial_capital: float = 10_000.0
    transaction_cost_pct: float = 0.0
    slippage_pct: float = 0.0
    include_trades: bool = False

    include_risk: bool = True
    var_confidence_level: float = 0.95

    # Benchmark (opsional -- Milestone 14). BEDA dari
    # `benchmark_returns` raw-array di GenerateResearchAnalysisInput:
    # `benchmark_symbol` diresolusi lewat Historical Market Data infra
    # yang SUDAH ADA (SAMA PERSIS market_symbol pada CAPM historical),
    # lalu diselaraskan by-date dengan strategy returns lewat
    # ReturnSeriesService.align() yang SUDAH ADA (TIDAK PERNAH
    # forward-fill/interpolasi) -- lihat use case.
    benchmark_symbol: str | None = None
    risk_free_rate: float = 0.02

    factor_returns: dict[str, list[float]] | None = None

    ml_features: list[list[float]] | None = None
    ml_training_window: int = 252
    ml_prediction_horizon: int = 1
    ml_retrain_every: int = 20
    ml_min_training_observations: int | None = None
    ml_window_mode: str = "rolling"
    ml_threshold: float = 0.0


@dataclass(frozen=True)
class GenerateResearchAnalysisFromHistoricalDataOutput:
    """
    Output GenerateResearchAnalysisFromHistoricalDataUseCase -- pola
    status/result/reason/observations_used yang SAMA PERSIS dengan
    CAPM/Fama-French/Backtest historical-data use case yang sudah ada.

    `benchmark_reason` -- BEDA dari `reason` di atas (yang menjelaskan
    kegagalan resolusi historis ASET utama, membuat SELURUH request
    UNAVAILABLE): kalau `benchmark_symbol` diminta tapi resolusi/
    alignment-nya gagal (mis. symbol tidak valid, tidak ada overlap
    tanggal dengan aset), request tetap AVAILABLE (analisis lain tetap
    valid) tapi `result.benchmark` bernilai None DAN `benchmark_reason`
    terisi penjelasannya -- TIDAK PERNAH dikarang jadi hasil CAPM palsu.
    """

    status: AnalysisAvailability
    result: GenerateResearchAnalysisOutput | None
    reason: str | None
    observations_used: int
    benchmark_reason: str | None = None
