# Energy Forecast Audit

| Check | Result |
|---|---|
| Time order | Preserved; sorted and de-duplicated monthly dates |
| Random split | None |
| Future leakage | None found; models fit only 2005-01–2022-06 before holdout forecast |
| Lag/rolling features | None |
| Calendar features | Month sine/cosine only in linear benchmark; date-derived |
| Baseline | Seasonal Naive |
| Holdout | 2022-07–2024-06, 24 months |
| Best model | Damped additive Holt-Winters |
| Best errors | MAE 107.8 MW; RMSE 131.6 MW; MAPE 1.40% |
| Baseline errors | MAE 187.5 MW; RMSE 222.4 MW; MAPE 2.43% |
| MAPE denominator | Minimum test demand 7,268 MW; 0 zero denominators |
| Complexity judgment | Holt-Winters materially beats baseline on this window; rolling origins still required |

Release conclusion: READY as a transparent benchmark, not as a production or official EMA forecast.
