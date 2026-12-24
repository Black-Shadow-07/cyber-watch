"""Two count models for the next h days. Both return a point forecast and a simulated 80% / 95% range."""
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.holtwinters import ExponentialSmoothing

warnings.filterwarnings("ignore")
RNG = np.random.default_rng(7)
SIMS = 4000


def ets_total(y: pd.Series, h: int) -> dict:
    """Damped-trend exponential smoothing on daily totals; sums the next h days."""
    fit = ExponentialSmoothing(y.astype(float), trend="add", damped_trend=True, seasonal=None).fit()
    pred = np.clip(fit.forecast(h), 0, None)
    resid = (y.astype(float) - fit.fittedvalues).dropna()
    sd_day = float(resid.std(ddof=1)) if len(resid) > 5 else float(y.std() or 1)
    # Spread of the h-day sum: day errors added in quadrature (independent-day approximation).
    sd_sum = sd_day * np.sqrt(h)
    point = float(pred.sum())
    return {"point": point, "lo80": max(0.0, point - 1.2816 * sd_sum), "hi80": point + 1.2816 * sd_sum,
            "lo95": max(0.0, point - 1.96 * sd_sum), "hi95": point + 1.96 * sd_sum}


def nb_severe(y: pd.Series, h: int, window: int = 60) -> dict:
    """Negative Binomial on the last `window` days of severe counts (intercept only). Sums the next h days.
    Also returns P(at least one severe in h days). Range comes from simulating the fitted distribution."""
    tail = y.iloc[-window:].astype(float)
    mu = max(float(tail.mean()), 1e-3)
    var = float(tail.var(ddof=1)) if len(tail) > 1 else mu
    alpha = max((var - mu) / (mu * mu), 1e-3)  # method-of-moments dispersion
    res = sm.GLM(tail, np.ones((len(tail), 1)), family=sm.families.NegativeBinomial(alpha=alpha)).fit()
    lam = float(np.exp(np.asarray(res.params)[0]))
    n = alpha ** -1
    p = n / (n + lam)
    draws = RNG.negative_binomial(n, p, size=(SIMS, h)).sum(axis=1)
    return {"point": float(lam * h), "lo80": float(np.quantile(draws, 0.10)), "hi80": float(np.quantile(draws, 0.90)),
            "lo95": float(np.quantile(draws, 0.025)), "hi95": float(np.quantile(draws, 0.975)),
            "p_at_least_one": float(1 - np.mean(draws == 0)), "alpha": round(alpha, 4), "daily_rate": round(lam, 4)}
