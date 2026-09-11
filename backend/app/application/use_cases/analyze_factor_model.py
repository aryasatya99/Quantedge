"""
Use Case: AnalyzeFactorModelUseCase

Meng-orkestrasi Generic Factor Model untuk portfolio user yang sedang
login: mengambil holdings + nilai portfolio saat ini lewat
PortfolioValuationService (REUSE, sama dengan Reports -- tidak
duplikasi), lalu menjalankan FactorModelService (whitelist + exposure
calc) terhadap deret return yang disediakan caller ATAU diresolusi
lewat GetReturnSeriesUseCase (historical market data infra) kalau
`asset_symbol`/`benchmark_symbols` disediakan -- lihat docstring
AnalyzeFactorModelInput. Resolusi historis bersifat best-effort dan
opsional: kalau gagal (mis. Massive rate limit/auth/network, atau
symbol tidak ditemukan), factor yang bersangkutan tetap jatuh ke
status UNAVAILABLE seperti biasa, TIDAK PERNAH melempar exception yang
menggagalkan seluruh analisis.
"""

from datetime import date as date_type
from datetime import datetime, timezone

from app.application.dto.factor_model_dto import (
    AnalyzeFactorModelInput,
    FactorExposureOutput,
    FactorModelResultOutput,
)
from app.application.dto.historical_market_data_dto import GetReturnSeriesInput
from app.application.use_cases.get_return_series import GetReturnSeriesUseCase
from app.domain.entities.factor_model import FactorId, FactorStatus
from app.domain.exceptions.domain_exceptions import DomainError
from app.domain.repositories.holding_repository import HoldingRepository
from app.domain.repositories.market_data_repository import MarketDataRepository
from app.domain.services.factor_model_service import FactorModelService
from app.domain.services.portfolio_valuation_service import PortfolioValuationService

_EXPLANATION = (
    "Factor exposure dihitung sebagai sensitivitas (beta) return portfolio terhadap "
    "return masing-masing factor (Cov(portfolio, factor) / Var(factor)). Contribution "
    "adalah estimasi seberapa besar factor tersebut menyumbang ke return rata-rata "
    "portfolio (exposure x rata-rata return factor). Factor tanpa deret return historis "
    "yang cukup ditampilkan sebagai tidak tersedia, bukan angka yang dikarang."
)


class AnalyzeFactorModelUseCase:
    """Use case untuk menjalankan Generic Factor Model terhadap portfolio milik user."""

    def __init__(
        self,
        holding_repository: HoldingRepository,
        market_data_repository: MarketDataRepository,
        get_return_series_use_case: GetReturnSeriesUseCase | None = None,
    ) -> None:
        self._holding_repository = holding_repository
        self._market_data_repository = market_data_repository
        self._get_return_series_use_case = get_return_series_use_case

    async def execute(self, input_data: AnalyzeFactorModelInput) -> FactorModelResultOutput:
        holdings = await self._holding_repository.find_all_by_user(input_data.user_id)
        valuation = await PortfolioValuationService.valuate(holdings, self._market_data_repository)

        asset_returns, factor_returns = await self._resolve_returns(input_data)

        exposures = FactorModelService.analyze(
            factor_ids=input_data.factor_ids,
            asset_returns=asset_returns,
            factor_returns=factor_returns,
        )

        total_factor_contribution = sum(
            e.contribution for e in exposures if e.status == FactorStatus.AVAILABLE
        )

        return FactorModelResultOutput(
            portfolio_value=valuation.portfolio_value,
            factors=[
                FactorExposureOutput(
                    factor_id=e.factor_id,
                    name=e.name,
                    status=e.status,
                    exposure=e.exposure,
                    contribution=e.contribution,
                    reason=e.reason,
                )
                for e in exposures
            ],
            total_factor_contribution=total_factor_contribution,
            explanation=_EXPLANATION,
            generated_at=datetime.now(timezone.utc),
        )

    async def _resolve_returns(
        self, input_data: AnalyzeFactorModelInput
    ) -> tuple[list[float] | None, dict[FactorId, list[float]] | None]:
        """
        Kalau caller sudah menyediakan asset_returns/factor_returns
        mentah, pakai itu langsung (perilaku lama, tidak berubah).
        Kalau tidak, DAN historical market data infra tersedia
        (get_return_series_use_case di-inject) DAN symbol/rentang
        tanggal disediakan, coba resolusi lewat data historis --
        best-effort, kegagalan tidak menggagalkan analisis, factor
        yang gagal diresolusi cukup jatuh ke UNAVAILABLE seperti biasa.
        """
        asset_returns = input_data.asset_returns
        factor_returns = dict(input_data.factor_returns) if input_data.factor_returns else {}

        if self._get_return_series_use_case is None or input_data.start_date is None or input_data.end_date is None:
            return asset_returns, (factor_returns or input_data.factor_returns)

        if asset_returns is None and input_data.asset_symbol:
            asset_returns = await self._try_fetch_returns(
                input_data.asset_symbol, input_data.start_date, input_data.end_date
            )

        if input_data.benchmark_symbols:
            for factor_id, benchmark_symbol in input_data.benchmark_symbols.items():
                if factor_id in factor_returns:
                    continue
                resolved = await self._try_fetch_returns(
                    benchmark_symbol, input_data.start_date, input_data.end_date
                )
                if resolved is not None:
                    factor_returns[factor_id] = resolved

        return asset_returns, (factor_returns or None)

    async def _try_fetch_returns(
        self, symbol: str, start_date: date_type, end_date: date_type
    ) -> list[float] | None:
        try:
            result = await self._get_return_series_use_case.execute(
                GetReturnSeriesInput(symbol=symbol, start_date=start_date, end_date=end_date)
            )
            return result.returns
        except DomainError:
            return None
