# Singapore Energy Forecasting

**Business problem:** establish an auditable monthly peak-demand planning benchmark.  
**Data:** 234 monthly observations from Singapore Energy Statistics, January 2005–June 2024.  
**Archived validation:** train **2005-01 to 2022-06**; test **2022-07 to 2024-06**; 24-month chronological horizon.  
**Archived result:** Holt-Winters reached **107.8 MW MAE**, **131.6 MW RMSE**, and **1.40% MAPE**, versus Seasonal Naive RMSE **222.4 MW**.

![Twenty-four-month holdout](figures/02_forecast_vs_actual.png)

## Archived single-origin forecast

| Item | Definition |
|---|---|
| Train period | 2005-01 through 2022-06 (210 months) |
| Test period | 2022-07 through 2024-06 (24 months) |
| Evaluation horizon | 24 months, direct multi-step forecast |
| Future scenario horizon | 12 months after 2024-06 |
| Baseline | Seasonal Naive using the corresponding month from the final 12 training months |
| Models | Seasonal Naive; trend + annual sine/cosine; damped additive Holt-Winters |
| Selection metric | Lowest holdout RMSE; MAE and MAPE also reported |
| Best model | Holt-Winters |

No random split is used. No lag or rolling features are used. The calendar terms in the linear benchmark come only from each month’s date. Every model fits the 210 training months before forecasting the held-out 24 months.

## Archived results

| Model | MAE (MW) | RMSE (MW) | MAPE |
|---|---:|---:|---:|
| Holt-Winters | 107.8 | 131.6 | 1.40% |
| Trend + Fourier | 124.2 | 151.8 | 1.64% |
| Seasonal Naive | 187.5 | 222.4 | 2.43% |

Holt-Winters reduces holdout RMSE by **40.85% relative to Seasonal Naive**. This is a model-comparison result on one historical window, not realized operational savings. MAPE is not distorted by near-zero denominators: the minimum test demand is 7,268 MW and zero denominators are 0.

### Error by forecast horizon

The published rows reproduce the aggregate metrics. Holt-Winters' RMSE advantage is uneven within the same origin:

| Forecast months | Seasonal Naive RMSE | Holt-Winters RMSE | Relative reduction |
|---|---:|---:|---:|
| 1–6 | 234.6 MW | 120.5 MW | 48.7% |
| 7–12 | 115.7 MW | 112.7 MW | 2.6% |
| 13–24 | 254.5 MW | 145.0 MW | 43.0% |

Run `python src/audit_holdout.py` to verify the 24 consecutive held-out months, recompute MAE, RMSE, and MAPE for all models, and regenerate the [horizon comparison](results/forecast_horizon_audit.csv). Add `--results-dir PATH/TO/RERUN/results` to check a new pipeline output. The audit uses only exported forecasts and the Python standard library.

## Archived pipeline

```mermaid
flowchart LR
  A["EMA SES workbook"] --> B["Schema and date checks"]
  B --> C["210-month training period"]
  B --> D["24-month comparison window"]
  C --> E["Seasonal Naive"]
  C --> F["Trend + calendar seasonality"]
  C --> G["Holt-Winters"]
  E --> H["MAE / RMSE / MAPE"]
  F --> H
  G --> H
  H --> I["Best-model 12-month scenario"]
```

## Reproduce

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt
.venv/Scripts/python src/pipeline.py --workbook "PATH/TO/SES_TIDY.xlsx" --output-dir .
```

## Rolling-origin model selection

The rolling-origin runner fixes the final window at July 2022 to June 2024. It builds expanding training folds every 12 months with at least 60 months of training and the full 24 forecast months ending by June 2022. It reports cumulative 6-, 12-, and 24-month errors. The lowest pooled 24-month development RMSE determines the model, with candidate order resolving exact ties. The selected model and Seasonal Naive are then fitted on all pre-July-2022 data and scored on the final window.

```bash
python -m src.rolling_origin --workbook "PATH/TO/SES_TIDY.xlsx" --output-dir rerun/rolling-origin
python -m unittest discover -s tests
```

The destination must be a new directory. The runner also accepts `--monthly-csv` with `date` and `peak_system_demand_mw` columns. Month-start dates must be unique and consecutive through June 2024. The output contains per-origin scores, pooled development scores, final predictions and scores, and the input SHA-256. The synthetic regression changes every final target and verifies that the earlier scores, selected model, and final predictions stay identical. Only the final errors change.

The exact January 2005–June 2024 workbook has not been independently verified from the available official downloads. The rolling protocol was tested on synthetic data. The published real-data numbers above remain the archived single-origin benchmark and were originally compared on the same historical window.

## Limitations

One chronological holdout; univariate model; no forecast intervals, weather, holidays, economic variables, event flags, or revision analysis. The 12-month output is an analytical scenario, not an EMA projection. Tariff/peak correlation 0.432 is descriptive and not causal.
