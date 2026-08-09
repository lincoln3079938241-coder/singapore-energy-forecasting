# 新加坡能源需求预测

基于 EMA Singapore Energy Statistics 的 234 个月峰值需求构建可复现预测基线。训练期为 2005-01 至 2022-06，测试期为 2022-07 至 2024-06；Holt-Winters 在 24 个月时间留出上取得 MAE 107.8 MW、RMSE 131.6 MW、MAPE 1.40%，RMSE 较 Seasonal Naive 低 40.85%。该结果只代表一个历史窗口的模型比较；未来 12 个月输出为分析情景，并非 EMA 官方预测，电价与需求相关性也不作因果解释。
