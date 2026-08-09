# Singapore Energy Forecasting

**Business problem:** establish an auditable monthly peak-demand planning benchmark.  
**Data:** 234 monthly observations from Singapore Energy Statistics, January 2005–June 2024.  
**Validation:** train **2005-01 to 2022-06**; test **2022-07 to 2024-06**; 24-month chronological horizon.  
**Result:** Holt-Winters reached **107.8 MW MAE**, **131.6 MW RMSE**, and **1.40% MAPE**, versus Seasonal Naive RMSE **222.4 MW**.

![Twenty-four-month holdout](figures/02_forecast_vs_actual.png)

## Forecast contract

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

## Results

| Model | MAE (MW) | RMSE (MW) | MAPE |
|---|---:|---:|---:|
| Holt-Winters | 107.8 | 131.6 | 1.40% |
| Trend + Fourier | 124.2 | 151.8 | 1.64% |
| Seasonal Naive | 187.5 | 222.4 | 2.43% |

Holt-Winters reduces holdout RMSE by **40.85% relative to Seasonal Naive**. This is a model-comparison result on one historical window, not realized operational savings. MAPE is not distorted by near-zero denominators: the minimum test demand is 7,268 MW and zero denominators are 0.

## Architecture

```mermaid
flowchart LR
  A["EMA SES workbook"] --> B["Schema and date checks"]
  B --> C["210-month training period"]
  B --> D["24-month untouched holdout"]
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

## Limitations

One chronological holdout; univariate model; no forecast intervals, weather, holidays, economic variables, event flags, or revision analysis. The 12-month output is an analytical scenario, not an EMA projection. Tariff/peak correlation 0.432 is descriptive and not causal.
