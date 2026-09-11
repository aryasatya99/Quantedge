"""
Domain Service: ResearchInsightService

Menghasilkan ringkasan naratif DETERMINISTIK & RULE-BASED dari hasil
riset yang SUDAH DIHITUNG (backtest/risk/factor/ML comparison) --
BUKAN LLM, BUKAN model prediksi, BUKAN klaim yang tidak didukung data
("strategi ini akan profitable", "saham ini akan naik"). Setiap baris
insight murni derivasi langsung (perbandingan tanda +/-, format
persentase) dari SATU angka yang SUDAH dihitung use case lain -- TIDAK
ADA kalkulasi/prediksi baru di sini sama sekali.

Fungsi ini PURE (tidak menerima objek DTO/entity apa pun, hanya
primitives) supaya domain layer tetap tidak bergantung pada tipe
application layer -- caller (use case) yang mengekstrak angka relevan
dari hasil use case lain sebelum memanggil ini.
"""


class ResearchInsightService:
    """Domain service pure untuk menghasilkan insight naratif rule-based dari hasil riset."""

    @staticmethod
    def generate(
        total_return: float,
        num_trades: int,
        win_rate: float | None,
        factor_r_squared: float | None = None,
        ml_return_difference: float | None = None,
        ml_sharpe_difference: float | None = None,
    ) -> list[str]:
        insights: list[str] = []

        direction = "positive" if total_return > 0 else "negative" if total_return < 0 else "flat"
        insights.append(f"Strategy achieved a {direction} total return of {total_return:.2%}.")

        if num_trades > 0 and win_rate is not None:
            insights.append(
                f"{num_trades} trade(s) were executed, with a period win rate of {win_rate:.2%}."
            )
        else:
            insights.append("No trades were executed during the backtest period.")

        if factor_r_squared is not None:
            insights.append(
                f"The factor regression explains {factor_r_squared:.2%} of strategy return "
                "variance (R²)."
            )

        if ml_return_difference is not None:
            if ml_return_difference > 0:
                insights.append(
                    f"The ML walk-forward strategy outperformed the Buy & Hold baseline by "
                    f"{ml_return_difference:.2%} in total return over the same out-of-sample period."
                )
            elif ml_return_difference < 0:
                insights.append(
                    f"The ML walk-forward strategy underperformed the Buy & Hold baseline by "
                    f"{abs(ml_return_difference):.2%} in total return over the same out-of-sample period."
                )
            else:
                insights.append(
                    "The ML walk-forward strategy matched the Buy & Hold baseline exactly on "
                    "total return."
                )

        if ml_sharpe_difference is not None:
            if ml_sharpe_difference > 0:
                insights.append(
                    "The ML walk-forward strategy showed better risk-adjusted performance "
                    "(Sharpe ratio) than the Buy & Hold baseline."
                )
            elif ml_sharpe_difference < 0:
                insights.append(
                    "The ML walk-forward strategy showed worse risk-adjusted performance "
                    "(Sharpe ratio) than the Buy & Hold baseline."
                )

        return insights
