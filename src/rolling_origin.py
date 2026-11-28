from __future__ import annotations

import argparse
import hashlib
import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from .forecast_models import DEMAND, MODELS, SEASONAL_NAIVE, evaluate, predict_models, read_peak_workbook


FINAL_START = pd.Timestamp("2022-07-01")
FINAL_END = pd.Timestamp("2024-06-01")
HORIZONS = (6, 12, 24)
MIN_TRAIN_MONTHS = 60
ORIGIN_STEP_MONTHS = 12


def split_history(monthly: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    ordered = monthly[["date", DEMAND]].copy()
    ordered["date"] = pd.to_datetime(ordered["date"], errors="raise")
    if ordered["date"].isna().any():
        raise ValueError("Every row needs a valid month.")
    ordered = ordered.sort_values("date")
    ordered = ordered.loc[ordered["date"] < FINAL_END + pd.offsets.MonthBegin(1)].reset_index(drop=True)
    if ordered.empty:
        raise ValueError("The input has no months in the analysis period.")
    expected = pd.date_range(ordered["date"].iloc[0], FINAL_END, freq="MS")
    if not pd.DatetimeIndex(ordered["date"]).equals(expected):
        raise ValueError("Expected consecutive, unique month starts through June 2024.")
    ordered[DEMAND] = pd.to_numeric(ordered[DEMAND], errors="raise")
    values = ordered[DEMAND].to_numpy(float)
    if not np.isfinite(values).all() or np.any(values <= 0):
        raise ValueError("Monthly peak demand must be finite and positive.")
    development = ordered.loc[ordered["date"] < FINAL_START]
    holdout = ordered.loc[ordered["date"] >= FINAL_START]
    return development, holdout


def development_scores(development: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    if (development["date"] >= FINAL_START).any():
        raise ValueError("The selection history must end before the final holdout.")
    # Work back from the latest complete development origin so that the final
    # development target is June 2022 even when the history length differs.
    latest_origin = len(development) - max(HORIZONS)
    origins = list(range(latest_origin, MIN_TRAIN_MONTHS - 1, -ORIGIN_STEP_MONTHS))
    if len(origins) < 2:
        raise ValueError("Need at least two complete development origins with 60 training months each.")

    rows = []
    for origin in sorted(origins):
        train = development.iloc[:origin]
        validation = development.iloc[origin : origin + max(HORIZONS)]
        actual = validation[DEMAND].to_numpy(float)
        for model, predictions in predict_models(train, validation["date"]).items():
            for horizon in HORIZONS:
                rows.append(
                    {
                        "model": model,
                        "horizon_months": horizon,
                        "train_end": train["date"].iloc[-1],
                        "validation_start": validation["date"].iloc[0],
                        "validation_end": validation["date"].iloc[horizon - 1],
                        **evaluate(actual[:horizon], predictions[:horizon]),
                    }
                )

    folds = pd.DataFrame(rows)
    summary_rows = []
    for (model, horizon), group in folds.groupby(["model", "horizon_months"], sort=False):
        # Each origin contributes the same number of forecast errors per horizon.
        summary_rows.append(
            {
                "model": model,
                "horizon_months": int(horizon),
                "origins": int(len(group)),
                "mae_mw": float(group["mae_mw"].mean()),
                "rmse_mw": float(np.sqrt(np.square(group["rmse_mw"]).mean())),
                "mape_pct": float(group["mape_pct"].mean()),
            }
        )
    return folds, pd.DataFrame(summary_rows)


def run_backtest(monthly: pd.DataFrame) -> dict:
    development, holdout = split_history(monthly)
    folds, development_summary = development_scores(development)
    ranking = development_summary.loc[development_summary["horizon_months"] == max(HORIZONS)]
    score_by_model = ranking.set_index("model")["rmse_mw"]
    # In an exact tie, preserve the declared candidate order with the baseline first.
    selected = min(MODELS, key=score_by_model.__getitem__)

    final_models = tuple(dict.fromkeys((selected, SEASONAL_NAIVE)))
    predictions = predict_models(development, holdout["date"], final_models)
    actual = holdout[DEMAND].to_numpy(float)
    holdout_scores = [
        {"model": model, "selected": model == selected, **evaluate(actual, forecast)}
        for model, forecast in predictions.items()
    ]
    return {
        "selected_model": selected,
        "folds": folds,
        "development_summary": development_summary,
        "holdout_predictions": pd.DataFrame({"date": holdout["date"], **predictions}),
        "holdout_scores": pd.DataFrame(holdout_scores),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate model selection before the final energy holdout.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--workbook", type=Path, help="Tidy SES workbook containing T2.3")
    source.add_argument("--monthly-csv", type=Path, help="CSV with date and peak_system_demand_mw columns")
    parser.add_argument("--output-dir", required=True, type=Path, help="Separate directory for rolling-origin outputs")
    args = parser.parse_args()

    destination = args.output_dir.resolve()
    if destination.exists():
        parser.error("--output-dir must name a new directory to preserve prior runs.")
    input_path = args.workbook or args.monthly_csv
    source_bytes = input_path.read_bytes()
    source_file = BytesIO(source_bytes)
    monthly = read_peak_workbook(source_file) if args.workbook else pd.read_csv(source_file)
    result = run_backtest(monthly)

    report = {
        "source": input_path.name,
        "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "selected_model": result["selected_model"],
        "selection_rule": "lowest pooled 24-month RMSE on development origins; ties use candidate order",
        "development_origins": int(result["folds"]["validation_start"].nunique()),
        "development_horizons_months": list(HORIZONS),
        "first_final_month": FINAL_START.date().isoformat(),
        "last_final_month": FINAL_END.date().isoformat(),
        "holdout_scores": result["holdout_scores"].to_dict(orient="records"),
    }
    summary = json.dumps(report, indent=2)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="rolling-origin-", dir=destination.parent) as temporary:
        staged = Path(temporary) / "report"
        staged.mkdir()
        for key in ("folds", "development_summary", "holdout_predictions", "holdout_scores"):
            result[key].to_csv(staged / f"{key}.csv", index=False)
        (staged / "protocol.json").write_text(summary + "\n", encoding="utf-8")
        staged.rename(destination)
    print(summary)


if __name__ == "__main__":
    main()
