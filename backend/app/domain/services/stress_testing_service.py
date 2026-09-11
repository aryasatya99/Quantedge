"""
Domain Service: StressTestingService
"""

from dataclasses import dataclass
from enum import Enum


class StressScenario(str, Enum):
    """Skenario stress test predefined berdasarkan kejadian pasar historis."""

    FINANCIAL_CRISIS_2008 = "financial_crisis_2008"
    COVID_CRASH_2020 = "covid_crash_2020"
    DOT_COM_BUBBLE_2000 = "dot_com_bubble_2000"
    FLASH_CRASH_2010 = "flash_crash_2010"
    CUSTOM = "custom"


_SCENARIO_SHOCKS: dict[StressScenario, float] = {
    StressScenario.FINANCIAL_CRISIS_2008: -0.50,
    StressScenario.COVID_CRASH_2020: -0.34,
    StressScenario.DOT_COM_BUBBLE_2000: -0.45,
    StressScenario.FLASH_CRASH_2010: -0.09,
}


@dataclass(frozen=True)
class StressTestResult:
    """Hasil stress test untuk satu skenario terhadap portfolio."""

    scenario: str
    price_shock_percent: float
    portfolio_value_before: float
    portfolio_value_after: float
    absolute_loss: float
    percent_loss: float


class StressTestingService:
    """Domain service untuk menjalankan stress test skenario deterministik."""

    @staticmethod
    def get_scenario_shock(scenario: StressScenario) -> float:
        if scenario == StressScenario.CUSTOM:
            raise ValueError("Skenario CUSTOM memerlukan shock_percent manual, bukan predefined")
        return _SCENARIO_SHOCKS[scenario]

    @staticmethod
    def apply_stress_scenario(
        portfolio_value: float,
        shock_percent: float,
        scenario_name: str = "custom",
    ) -> StressTestResult:
        value_after = portfolio_value * (1 + shock_percent)
        absolute_loss = portfolio_value - value_after
        percent_loss = -shock_percent

        return StressTestResult(
            scenario=scenario_name,
            price_shock_percent=shock_percent,
            portfolio_value_before=portfolio_value,
            portfolio_value_after=value_after,
            absolute_loss=absolute_loss,
            percent_loss=percent_loss,
        )

    @classmethod
    def run_all_historical_scenarios(cls, portfolio_value: float) -> list[StressTestResult]:
        results = []
        for scenario in StressScenario:
            if scenario == StressScenario.CUSTOM:
                continue
            shock = cls.get_scenario_shock(scenario)
            result = cls.apply_stress_scenario(portfolio_value, shock, scenario.value)
            results.append(result)
        return results
