"""Rolling-origin backtest: for each of the last `origins` days, forecast the next h days from data up to that day
and compare with what actually happened. Baseline = the last 7 days' average repeated over h days."""
import numpy as np
import pandas as pd

from .models import ets_total


def backtest_total(daily: pd.DataFrame, h: int, origins: int = 14) -> dict:
    y = daily["total"].astype(float)
    n = len(y)
    errs, naive_errs, actuals = [], [], []
    for k in range(origins, 0, -1):
        cut = n - h - k + 1  # training ends here (exclusive)
        if cut < 30:
            continue
        train, test = y.iloc[:cut], y.iloc[cut:cut + h]
        if len(test) < h:
            continue
        f = ets_total(train, h)["point"]
        naive = float(train.iloc[-7:].mean()) * h
        act = float(test.sum())
        errs.append(abs(f - act)); naive_errs.append(abs(naive - act)); actuals.append(act)
    if not errs:
        return {"h": h, "origins": 0, "note": "not enough history"}
    mae, mae_naive = float(np.mean(errs)), float(np.mean(naive_errs))
    return {"h": h, "origins": len(errs), "mae_model": round(mae, 1), "mae_naive": round(mae_naive, 1),
            "beats_naive": mae < mae_naive, "mase": round(mae / mae_naive, 3) if mae_naive else None,
            "mean_actual": round(float(np.mean(actuals)), 1)}
