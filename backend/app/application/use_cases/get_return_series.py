"""
Use Case: GetReturnSeriesUseCase

Mengomposisikan GetHistoricalMarketDataUseCase (fetch + cache OHLCV)
dengan ReturnSeriesService (kalkulasi return) -- TIDAK ada logic fetch
baru di sini, murni orkestrasi + reuse.
"""

from app.application.dto.historical_market_data_dto import (
    GetHistoricalPricesInput,
    GetReturnSeriesInput,
    GetReturnSeriesOutput,
)
from app.application.use_cases.get_historical_market_data import GetHistoricalMarketDataUseCase
from app.domain.exceptions.domain_exceptions import InvalidPriceSeriesError
from app.domain.services.return_series_service import PriceField, ReturnSeriesService, ReturnType


class GetReturnSeriesUseCase:
    """Use case untuk mengambil deret return (simple/log) dari data historis."""

    def __init__(self, get_historical_market_data_use_case: GetHistoricalMarketDataUseCase) -> None:
        self._get_historical_market_data_use_case = get_historical_market_data_use_case

    async def execute(self, input_data: GetReturnSeriesInput) -> GetReturnSeriesOutput:
        prices_result = await self._get_historical_market_data_use_case.execute(
            GetHistoricalPricesInput(
                symbol=input_data.symbol,
                start_date=input_data.start_date,
                end_date=input_data.end_date,
                interval=input_data.interval,
            )
        )

        prices = self._extract_prices(prices_result.bars, input_data.price_field)

        if input_data.return_type == ReturnType.SIMPLE:
            returns = ReturnSeriesService.simple_returns(prices)
        else:
            returns = ReturnSeriesService.log_returns(prices)

        dates = [b.date for b in prices_result.bars[1:]]

        return GetReturnSeriesOutput(
            symbol=prices_result.symbol,
            return_type=input_data.return_type,
            price_field=input_data.price_field,
            dates=dates,
            returns=returns,
        )

    @staticmethod
    def _extract_prices(bars, price_field: PriceField) -> list[float]:
        if price_field == PriceField.CLOSE:
            return [b.close for b in bars]

        prices = []
        for bar in bars:
            if bar.adjusted_close is None:
                raise InvalidPriceSeriesError(
                    f"{bar.date}: adjusted_close tidak tersedia -- tidak akan disubstitusi "
                    "dengan close secara diam-diam"
                )
            prices.append(bar.adjusted_close)
        return prices
