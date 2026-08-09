from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parents[1] / ".matplotlib"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error
from statsmodels.tsa.holtwinters import ExponentialSmoothing


COLORS = ["#0B6E4F", "#2D9CDB", "#F2C94C", "#EB5757", "#6C5CE7", "#56CCF2"]


def ensure_dirs(output_dir: Path) -> tuple[Path, Path]:
    figures = output_dir / "figures"
    results = output_dir / "results"
    figures.mkdir(parents=True, exist_ok=True)
    results.mkdir(parents=True, exist_ok=True)
    return figures, results


def savefig(path: Path) -> None:
    plt.tight_layout()
    plt.savefig(path, dpi=180, bbox_inches="tight")
    plt.close()


def regression_features(dates: pd.Series, origin: pd.Timestamp) -> np.ndarray:
    months = ((dates.dt.year - origin.year) * 12 + dates.dt.month - origin.month).to_numpy()
    angle = 2 * np.pi * dates.dt.month.to_numpy() / 12
    return np.column_stack([months, np.sin(angle), np.cos(angle)])


def evaluate(y_true: np.ndarray, pred: np.ndarray) -> dict[str, float]:
    denom = np.where(np.abs(y_true) < 1e-9, np.nan, np.abs(y_true))
    return {
        "mae_mw": float(mean_absolute_error(y_true, pred)),
        "rmse_mw": float(np.sqrt(mean_squared_error(y_true, pred))),
        "mape_pct": float(np.nanmean(np.abs((y_true - pred) / denom)) * 100),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Singapore peak electricity demand analytics")
    parser.add_argument("--workbook", required=True, help="Path to SES_2024_tidy.xlsx")
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    workbook = Path(args.workbook).resolve()
    output_dir = Path(args.output_dir).resolve()
    figures, results = ensure_dirs(output_dir)
    plt.style.use("seaborn-v0_8-whitegrid")

    peak = pd.read_excel(workbook, sheet_name="T2.3")
    peak.columns = [str(c).strip().lower() for c in peak.columns]
    peak = peak.rename(columns={"mth": "month"})
    peak["peak_system_demand_mw"] = pd.to_numeric(peak["peak_system_demand_mw"], errors="coerce")
    peak = peak.dropna(subset=["year", "month", "peak_system_demand_mw"]).copy()
    peak["year"] = peak["year"].astype(int)
    peak["month"] = peak["month"].astype(int)
    peak["date"] = pd.to_datetime(dict(year=peak["year"], month=peak["month"], day=1))
    peak = peak.sort_values("date").drop_duplicates("date").reset_index(drop=True)

    test_months = 24
    train, test = peak.iloc[:-test_months].copy(), peak.iloc[-test_months:].copy()
    y_train = train["peak_system_demand_mw"].to_numpy(float)
    y_test = test["peak_system_demand_mw"].to_numpy(float)

    seasonal_naive = np.resize(y_train[-12:], test_months)
    origin = peak["date"].min()
    reg = LinearRegression().fit(regression_features(train["date"], origin), y_train)
    trend_seasonal = reg.predict(regression_features(test["date"], origin))
    hw = ExponentialSmoothing(
        y_train,
        trend="add",
        damped_trend=True,
        seasonal="add",
        seasonal_periods=12,
        initialization_method="estimated",
    ).fit(optimized=True)
    holt_winters = np.asarray(hw.forecast(test_months))

    predictions = {
        "Seasonal Naive": seasonal_naive,
        "Trend + Fourier": trend_seasonal,
        "Holt-Winters": holt_winters,
    }
    metric_rows = []
    for name, pred in predictions.items():
        metric_rows.append({"model": name, **evaluate(y_test, pred)})
    metric_df = pd.DataFrame(metric_rows).sort_values("rmse_mw").reset_index(drop=True)
    metric_df.to_csv(results / "forecast_metrics.csv", index=False)
    best_model = metric_df.loc[0, "model"]
    baseline_row = metric_df.loc[metric_df["model"] == "Seasonal Naive"].iloc[0]
    best_row = metric_df.iloc[0]
    forecast_audit = {
        "train_period": {
            "start": train["date"].min().date().isoformat(),
            "end": train["date"].max().date().isoformat(),
            "months": int(len(train)),
        },
        "test_period": {
            "start": test["date"].min().date().isoformat(),
            "end": test["date"].max().date().isoformat(),
            "months": int(len(test)),
        },
        "evaluation_horizon_months": test_months,
        "future_scenario_horizon_months": 12,
        "split_method": "single chronological holdout; no random train/test split",
        "baseline": "Seasonal Naive using the corresponding month from the final 12 training months",
        "best_model": str(best_model),
        "best_metrics": best_row.to_dict(),
        "baseline_metrics": baseline_row.to_dict(),
        "rmse_reduction_vs_baseline_pct": float((1 - best_row["rmse_mw"] / baseline_row["rmse_mw"]) * 100),
        "mae_reduction_vs_baseline_pct": float((1 - best_row["mae_mw"] / baseline_row["mae_mw"]) * 100),
        "mape_zero_denominator_months": int((np.abs(y_test) < 1e-9).sum()),
        "minimum_test_demand_mw": float(np.min(y_test)),
        "lag_or_rolling_features": "none",
        "calendar_features": "month-of-year sine/cosine in the linear benchmark; derived from dates only",
        "future_leakage_check": "all three models fit only the training period before forecasting the 24-month holdout",
    }
    (results / "forecast_audit.json").write_text(
        json.dumps(forecast_audit, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
    )

    forecast_frame = test[["date", "peak_system_demand_mw"]].rename(columns={"peak_system_demand_mw": "actual_mw"})
    for name, pred in predictions.items():
        forecast_frame[name] = pred
    forecast_frame.to_csv(results / "holdout_predictions.csv", index=False)

    future_dates = pd.date_range(peak["date"].max() + pd.offsets.MonthBegin(1), periods=12, freq="MS")
    if best_model == "Seasonal Naive":
        future_pred = peak["peak_system_demand_mw"].tail(12).to_numpy(float)
    elif best_model == "Trend + Fourier":
        reg_full = LinearRegression().fit(regression_features(peak["date"], origin), peak["peak_system_demand_mw"])
        future_pred = reg_full.predict(regression_features(pd.Series(future_dates), origin))
    else:
        hw_full = ExponentialSmoothing(
            peak["peak_system_demand_mw"].to_numpy(float),
            trend="add",
            damped_trend=True,
            seasonal="add",
            seasonal_periods=12,
            initialization_method="estimated",
        ).fit(optimized=True)
        future_pred = np.asarray(hw_full.forecast(12))
    future = pd.DataFrame({"date": future_dates, "forecast_peak_demand_mw": future_pred})
    future.to_csv(results / "future_12_month_forecast.csv", index=False)

    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.plot(peak["date"], peak["peak_system_demand_mw"], color=COLORS[0], linewidth=1.8)
    ax.axvspan(test["date"].min(), test["date"].max(), color="#EAF4F0", alpha=0.9, label="24-month holdout")
    ax.set(title="Singapore Monthly Peak System Demand", xlabel="Month", ylabel="Peak demand (MW)")
    ax.legend(frameon=False)
    savefig(figures / "01_peak_demand_trend.png")

    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.plot(test["date"], y_test, color="#111111", linewidth=2.4, marker="o", label="Actual")
    for color, (name, pred) in zip(COLORS, predictions.items()):
        ax.plot(test["date"], pred, linewidth=1.7, label=name, color=color)
    ax.set(title="24-Month Holdout: Forecast vs Actual", xlabel="Month", ylabel="Peak demand (MW)")
    ax.legend(frameon=False, ncol=2)
    savefig(figures / "02_forecast_vs_actual.png")

    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    ordered = metric_df.sort_values("rmse_mw", ascending=True)
    ax.barh(ordered["model"], ordered["rmse_mw"], color=COLORS[: len(ordered)])
    ax.set(title="Forecast Error Comparison", xlabel="RMSE (MW)", ylabel="")
    savefig(figures / "03_forecast_rmse.png")

    sector = pd.read_excel(workbook, sheet_name="T3.2")
    sector.columns = [str(c).strip().lower() for c in sector.columns]
    sector["consumption_gwh"] = pd.to_numeric(sector["consumption_gwh"], errors="coerce")
    latest_sector_year = int(pd.to_numeric(sector["eimh_year"], errors="coerce").max())
    latest_sector = (
        sector[pd.to_numeric(sector["eimh_year"], errors="coerce") == latest_sector_year]
        .groupby("sector", as_index=False)["consumption_gwh"].sum()
        .sort_values("consumption_gwh", ascending=True)
    )
    latest_sector.to_csv(results / "latest_sector_consumption.csv", index=False)
    fig, ax = plt.subplots(figsize=(8, 4.6))
    ax.barh(latest_sector["sector"], latest_sector["consumption_gwh"], color=COLORS[1])
    ax.set(title=f"Electricity Consumption by Sector ({latest_sector_year})", xlabel="Consumption (GWh)", ylabel="")
    savefig(figures / "04_sector_consumption.png")

    mix = pd.read_excel(workbook, sheet_name="T2.2")
    mix.columns = [str(c).strip().lower() for c in mix.columns]
    mix["percentage"] = pd.to_numeric(mix["percentage"], errors="coerce")
    mix["year"] = pd.to_numeric(mix["year"], errors="coerce")
    mix = mix.dropna(subset=["year", "energy_products", "percentage"])
    pivot_mix = mix.pivot_table(index="year", columns="energy_products", values="percentage", aggfunc="sum").sort_index()
    pivot_mix.to_csv(results / "generation_mix.csv")
    fig, ax = plt.subplots(figsize=(10, 4.8))
    for idx, column in enumerate(pivot_mix.columns):
        ax.plot(pivot_mix.index, pivot_mix[column], label=column, linewidth=1.8, color=COLORS[idx % len(COLORS)])
    ax.set(title="Power Generation Fuel Mix", xlabel="Year", ylabel="Share (%)")
    ax.legend(frameon=False, ncol=2, fontsize=8)
    savefig(figures / "05_generation_mix.png")

    tariff = pd.read_excel(workbook, sheet_name="T5.2")
    tariff.columns = [str(c).strip().lower() for c in tariff.columns]
    tariff["date"] = pd.to_datetime(tariff["month"], errors="coerce")
    tariff["tariff_cent_per_kwh"] = pd.to_numeric(tariff["tariff_cent_per_kwh"], errors="coerce")
    joined = peak.merge(tariff[["date", "tariff_cent_per_kwh"]], on="date", how="inner").dropna()
    tariff_corr = float(joined["peak_system_demand_mw"].corr(joined["tariff_cent_per_kwh"]))
    fig, ax1 = plt.subplots(figsize=(10, 4.8))
    ax2 = ax1.twinx()
    ax1.plot(joined["date"], joined["peak_system_demand_mw"], color=COLORS[0], label="Peak demand")
    ax2.plot(joined["date"], joined["tariff_cent_per_kwh"], color=COLORS[3], alpha=0.75, label="Tariff")
    ax1.set(title="Peak Demand and Electricity Tariff", xlabel="Month", ylabel="Peak demand (MW)")
    ax2.set_ylabel("Tariff (cents/kWh)")
    savefig(figures / "06_demand_and_tariff.png")

    solar = pd.read_excel(workbook, sheet_name="T6.1")
    solar.columns = [str(c).strip().lower() for c in solar.columns]
    solar["inst_cap_mwp"] = pd.to_numeric(solar["inst_cap_mwp"], errors="coerce")
    solar["year"] = pd.to_numeric(solar["year"], errors="coerce")
    solar_pivot = solar.pivot_table(index="year", columns="residential_status", values="inst_cap_mwp", aggfunc="sum").sort_index()
    solar_pivot.to_csv(results / "solar_capacity.csv")
    fig, ax = plt.subplots(figsize=(9, 4.6))
    for idx, column in enumerate(solar_pivot.columns):
        ax.plot(solar_pivot.index, solar_pivot[column], marker="o", label=column, color=COLORS[idx % len(COLORS)])
    ax.set(title="Installed Solar PV Capacity", xlabel="Year", ylabel="Capacity (MWp)")
    ax.legend(frameon=False)
    savefig(figures / "07_solar_capacity.png")

    headline = {
        "dataset": {
            "source_file": workbook.name,
            "peak_demand_rows": int(len(peak)),
            "peak_demand_start": peak["date"].min().date().isoformat(),
            "peak_demand_end": peak["date"].max().date().isoformat(),
            "workbook_sheet_count": 34,
        },
        "forecast": {
            "holdout_months": test_months,
            "best_model": best_model,
            "best_metrics": metric_df.iloc[0].to_dict(),
            "train_period": forecast_audit["train_period"],
            "test_period": forecast_audit["test_period"],
            "evaluation_horizon_months": test_months,
            "future_scenario_horizon_months": 12,
            "baseline": "Seasonal Naive",
            "baseline_metrics": baseline_row.to_dict(),
            "rmse_reduction_vs_baseline_pct": forecast_audit["rmse_reduction_vs_baseline_pct"],
            "models_compared": int(len(metric_df)),
        },
        "latest_observed_peak_mw": float(peak.iloc[-1]["peak_system_demand_mw"]),
        "latest_sector_year": latest_sector_year,
        "tariff_peak_demand_correlation": tariff_corr,
        "limitations": [
            "Forecast evaluation uses one 24-month holdout window.",
            "The model is univariate and does not claim causal effects from tariff or solar capacity.",
            "Forecasts are analytical scenarios, not official EMA projections.",
        ],
    }
    (results / "headline_metrics.json").write_text(json.dumps(headline, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    print(json.dumps(headline, indent=2, ensure_ascii=False, default=float))


if __name__ == "__main__":
    main()
