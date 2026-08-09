# Singapore Energy Forecasting

A reproducible monthly peak-demand benchmark using 234 observations from Singapore Energy Statistics. Training spans 2005-01–2022-06 and testing 2022-07–2024-06. Holt-Winters achieves 107.8 MW MAE, 131.6 MW RMSE, and 1.40% MAPE, reducing RMSE by 40.85% versus Seasonal Naive on this single holdout. The future 12-month output is an analytical scenario, not an official EMA projection; contextual correlations are non-causal.
