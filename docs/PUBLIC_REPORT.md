# Public Methodology Report

The forecast trains on January 2005–June 2022 and evaluates one direct 24-month horizon from July 2022–June 2024. Seasonal Naive, a trend/calendar benchmark, and damped additive Holt-Winters all fit training data only. Holt-Winters has the lowest holdout RMSE at 131.6 MW, versus 222.4 MW for Seasonal Naive, a 40.85% relative reduction. MAE is 107.8 MW and MAPE 1.40%; test demand never approaches zero.

After model selection, the best specification is refit on all 234 observed months to create a separate 12-month analytical scenario. It is not an official forecast. Context charts for sector consumption, generation mix, tariff, and solar are descriptive. No causal effect is assigned to the tariff/peak correlation.
