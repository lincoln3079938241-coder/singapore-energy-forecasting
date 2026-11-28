from __future__ import annotations

from pathlib import Path
from typing import BinaryIO

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error


DEMAND = "peak_system_demand_mw"
SEASONAL_NAIVE = "Seasonal Naive"
MODELS = (SEASONAL_NAIVE, "Trend + Fourier", "Holt-Winters")


def read_peak_workbook(workbook: Path | BinaryIO) -> pd.DataFrame:
    peak = pd.read_excel(workbook, sheet_name="T2.3")
    peak.columns = [str(column).strip().lower() for column in peak.columns]
    peak = peak.rename(columns={"mth": "month"})
    peak[DEMAND] = pd.to_numeric(peak[DEMAND], errors="coerce")
    peak = peak.dropna(subset=["year", "month", DEMAND]).copy()
    peak["year"] = peak["year"].astype(int)
    peak["month"] = peak["month"].astype(int)
    peak["date"] = pd.to_datetime(dict(year=peak["year"], month=peak["month"], day=1))
    return peak[["date", DEMAND]].sort_values("date").reset_index(drop=True)


def regression_features(dates: pd.Series, origin: pd.Timestamp) -> np.ndarray:
    months = ((dates.dt.year - origin.year) * 12 + dates.dt.month - origin.month).to_numpy()
    angle = 2 * np.pi * dates.dt.month.to_numpy() / 12
    return np.column_stack([months, np.sin(angle), np.cos(angle)])


def predict_models(
    train: pd.DataFrame, target_dates: pd.Series, models: tuple[str, ...] = MODELS
) -> dict[str, np.ndarray]:
    values = train[DEMAND].to_numpy(float)
    predictions = {}
    for model in models:
        if model == SEASONAL_NAIVE:
            predictions[model] = np.resize(values[-12:], len(target_dates))
        elif model == "Trend + Fourier":
            origin = train["date"].iloc[0]
            fitted = LinearRegression().fit(regression_features(train["date"], origin), values)
            predictions[model] = fitted.predict(regression_features(target_dates, origin))
        elif model == "Holt-Winters":
            from statsmodels.tsa.holtwinters import ExponentialSmoothing

            fitted = ExponentialSmoothing(
                values,
                trend="add",
                damped_trend=True,
                seasonal="add",
                seasonal_periods=12,
                initialization_method="estimated",
            ).fit(optimized=True)
            predictions[model] = np.asarray(fitted.forecast(len(target_dates)))
        else:
            raise ValueError(f"Unknown forecasting model: {model}")
    return predictions


def evaluate(actual: np.ndarray, forecast: np.ndarray) -> dict[str, float]:
    denominator = np.where(np.abs(actual) < 1e-9, np.nan, np.abs(actual))
    return {
        "mae_mw": float(mean_absolute_error(actual, forecast)),
        "rmse_mw": float(np.sqrt(mean_squared_error(actual, forecast))),
        "mape_pct": float(np.nanmean(np.abs((actual - forecast) / denominator)) * 100),
    }
