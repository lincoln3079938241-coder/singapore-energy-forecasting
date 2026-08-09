# Data Note

Source: Energy Market Authority of Singapore, [Singapore Energy Statistics](https://www.ema.gov.sg/resources/singapore-energy-statistics), a downloadable multi-sheet publication covering energy supply, transformation, consumption, prices, solar, and related topics. The project uses a local 2024 tidy-workbook snapshot ending 2024-06; newer online observations are intentionally not mixed into the frozen benchmark.

The pipeline uses sheet T2.3 for 234 monthly peak observations and selected sheets for context. Invalid numeric/date rows and duplicate months are removed before chronological sorting. Raw workbook data are not redistributed. Code is MIT-licensed; source data remain governed by EMA/Government of Singapore terms.
