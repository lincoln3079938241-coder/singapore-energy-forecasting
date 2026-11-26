"""Verify published holdout metrics and report errors by forecast horizon."""

from __future__ import annotations

import argparse
import csv
import math
import sys
from datetime import date
from pathlib import Path
from statistics import fmean


BASELINE = "Seasonal Naive"
HORIZONS = ((1, 6), (7, 12), (13, 24))
METRICS = ("mae_mw", "rmse_mw", "mape_pct")


def measure(actual: list[float], prediction: list[float]) -> dict[str, float]:
    errors = [abs(y - pred) for y, pred in zip(actual, prediction, strict=True)]
    return {
        "mae_mw": fmean(errors),
        "rmse_mw": math.sqrt(fmean(error * error for error in errors)),
        "mape_pct": 100 * fmean(error / y for error, y in zip(errors, actual, strict=True)),
    }


def audit(results_dir: Path) -> list[dict[str, str | int | float]]:
    with (results_dir / "holdout_predictions.csv").open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames or reader.fieldnames[:2] != ["date", "actual_mw"]:
            raise ValueError("Holdout predictions must start with date and actual_mw columns")
        models = reader.fieldnames[2:]
        if BASELINE not in models or len(models) != len(set(models)):
            raise ValueError("Expected unique forecast columns including Seasonal Naive")
        rows = list(reader)

    months = [date.fromisoformat(row["date"]) for row in rows]
    month_index = [month.year * 12 + month.month for month in months]
    if (len(months) != 24 or any(month.day != 1 for month in months)
        or any(right != left + 1 for left, right in zip(month_index[:-1], month_index[1:], strict=True))):
        raise ValueError("Expected 24 consecutive, ascending first-of-month observations")
    actual = [float(row["actual_mw"]) for row in rows]
    predictions = {model: [float(row[model]) for row in rows] for model in models}
    if any(not math.isfinite(y) or y <= 0 for y in actual):
        raise ValueError("Actual demand must be positive and finite for the MAPE check")
    if any(not math.isfinite(value) for model_values in predictions.values() for value in model_values):
        raise ValueError("Every forecast must be finite")

    with (results_dir / "forecast_metrics.csv").open(encoding="utf-8", newline="") as file:
        saved_rows = list(csv.DictReader(file))
    saved = {row["model"]: row for row in saved_rows}
    if len(saved) != len(saved_rows) or set(saved) != set(models):
        raise ValueError("Prediction and metric exports must cover the same unique models")
    for model, values in predictions.items():
        for metric, recomputed in measure(actual, values).items():
            if not math.isclose(recomputed, float(saved[model][metric]), rel_tol=1e-9, abs_tol=1e-9):
                raise ValueError(f"{model} {metric} does not agree with holdout_predictions.csv")

    report = []
    for first, last in HORIZONS:
        span = slice(first - 1, last)
        baseline_rmse = measure(actual[span], predictions[BASELINE][span])["rmse_mw"]
        for model, values in predictions.items():
            metrics = measure(actual[span], values[span])
            report.append({
                "first_horizon_month": first, "last_horizon_month": last, "months": last - first + 1,
                "model": model, **metrics,
                "rmse_gain_vs_seasonal_naive_pct": (
                    100 * (1 - metrics["rmse_mw"] / baseline_rmse) if baseline_rmse else ""
                ),
            })
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=Path(__file__).resolve().parents[1] / "results")
    parser.add_argument("--output", type=Path, help="Write a CSV file; otherwise print to stdout")
    args = parser.parse_args()
    report = audit(args.results_dir)
    if args.output:
        with args.output.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(report[0]))
            writer.writeheader()
            writer.writerows(report)
    else:
        writer = csv.DictWriter(sys.stdout, fieldnames=list(report[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(report)


if __name__ == "__main__":
    main()
