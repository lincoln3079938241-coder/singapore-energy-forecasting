# Interview Guide — Singapore Energy Forecasting

## 30-second version

I rebuilt an energy dashboard project as a code-first monthly peak-demand benchmark. Training covers 2005-01–2022-06 and testing the next 24 months. Holt-Winters achieved 107.8 MW MAE and 1.40% MAPE, with RMSE 40.85% below Seasonal Naive on that window. I keep the future scenario unofficial and all contextual correlations non-causal.

## 2-minute version

The key improvement was methodological clarity. I froze the data snapshot, sorted monthly observations, used no random split, compared an explicit seasonal baseline with a trend/calendar benchmark and Holt-Winters, and reported errors in both MW and percentage terms. Holt-Winters wins the 24-month holdout, but a single window is not production proof. The next step is rolling-origin validation, intervals, and weather/economic drivers.

## 15 questions

### 1. What is the forecast target?

Monthly peak system demand in MW.

### 2. What are the train and test periods?

2005-01–2022-06 train; 2022-07–2024-06 test.

### 3. Why a 24-month holdout?

It covers two annual cycles while keeping 210 months for fitting.

### 4. Was a random split used?

No; all evaluation is chronological.

### 5. What is the baseline?

The corresponding month from the final 12 training months, repeated over the 24-month horizon.

### 6. Why Holt-Winters?

It models level, damped trend, and additive annual seasonality transparently.

### 7. How did it perform?

107.8 MW MAE, 131.6 MW RMSE, and 1.40% MAPE.

### 8. Did it beat the baseline?

Yes on this window: RMSE is 40.85% lower than Seasonal Naive.

### 9. Could MAPE be misleading?

Not from zero demand here; minimum test demand is 7,268 MW.

### 10. Are there lag or rolling leaks?

No lag or rolling features are used.

### 11. Are calendar features valid?

The linear benchmark uses only month sine/cosine derived from each date.

### 12. Is the future forecast official?

No; it is a 12-month analytical scenario.

### 13. Does tariff cause demand?

No causal claim; 0.432 is a descriptive correlation.

### 14. What is the main weakness?

One holdout and an univariate model without intervals or exogenous drivers.

### 15. What would production require?

Rolling origins, intervals, weather/economic variables, data revision checks, and monitoring.
