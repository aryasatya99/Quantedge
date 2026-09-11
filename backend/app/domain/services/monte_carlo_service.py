"""
Domain Service: MonteCarloService

Mensimulasikan pergerakan harga aset menggunakan Geometric Brownian
Motion (GBM), model standar di quant finance yang sama menjadi dasar
Black-Scholes:

    S(t+dt) = S(t) * exp((mu - 0.5*sigma^2)*dt + sigma*sqrt(dt)*Z)

di mana Z ~ N(0,1). Seluruh simulasi menggunakan operasi NumPy
vectorized (bukan Python loop) untuk performa -- generate seluruh
matriks random shock sekaligus, lalu hitung semua path secara paralel.
"""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class MonteCarloResult:
    """
    Hasil simulasi Monte Carlo.

    - final_prices: array harga akhir dari seluruh simulasi (untuk
      analisis distribusi lebih lanjut jika diperlukan)
    - mean_final_price: rata-rata harga akhir di seluruh simulasi
    - percentile_5 / percentile_95: rentang kepercayaan 90%
    - var_95: Value at Risk 95% dihitung dari distribusi hasil simulasi
    - probability_of_loss: proporsi simulasi yang berakhir di bawah harga awal
    """

    mean_final_price: float
    median_final_price: float
    percentile_5: float
    percentile_95: float
    var_95: float
    probability_of_loss: float


class MonteCarloService:
    """Domain service untuk simulasi Monte Carlo pergerakan harga aset (GBM)."""

    @staticmethod
    def simulate_gbm(
        initial_price: float,
        expected_return: float,
        volatility: float,
        time_horizon_years: float,
        num_simulations: int = 10_000,
        num_steps: int = 252,
        random_seed: int | None = None,
    ) -> MonteCarloResult:
        """
        Menjalankan simulasi Monte Carlo Geometric Brownian Motion.

        num_steps default 252 merepresentasikan jumlah hari trading
        dalam setahun (konvensi standar quant finance), sehingga
        time_horizon_years=1 berarti simulasi 1 tahun ke depan.
        """
        if random_seed is not None:
            np.random.seed(random_seed)

        dt = time_horizon_years / num_steps
        drift = (expected_return - 0.5 * volatility**2) * dt
        diffusion = volatility * np.sqrt(dt)

        # Generate SELURUH random shocks sekaligus (vectorized),
        # bentuk matriks: (num_simulations, num_steps)
        random_shocks = np.random.normal(size=(num_simulations, num_steps))

        # Hitung log-return kumulatif untuk setiap path secara vectorized,
        # lalu ubah jadi price path lewat exponensial.
        cumulative_log_returns = np.cumsum(drift + diffusion * random_shocks, axis=1)
        price_paths = initial_price * np.exp(cumulative_log_returns)

        final_prices = price_paths[:, -1]

        mean_final = float(np.mean(final_prices))
        median_final = float(np.median(final_prices))
        p5 = float(np.percentile(final_prices, 5))
        p95 = float(np.percentile(final_prices, 95))

        # VaR dari distribusi simulasi: seberapa besar potensi rugi
        # (dalam persentase terhadap harga awal) pada persentil ke-5.
        simulated_returns = (final_prices - initial_price) / initial_price
        var_95 = abs(min(float(np.percentile(simulated_returns, 5)), 0.0))

        probability_of_loss = float(np.mean(final_prices < initial_price))

        return MonteCarloResult(
            mean_final_price=mean_final,
            median_final_price=median_final,
            percentile_5=p5,
            percentile_95=p95,
            var_95=var_95,
            probability_of_loss=probability_of_loss,
        )
