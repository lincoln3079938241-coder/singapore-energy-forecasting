import unittest

import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal

from src.forecast_models import DEMAND, MODELS
from src.rolling_origin import FINAL_END, FINAL_START, development_scores, run_backtest, split_history


def monthly_fixture():
    dates = pd.date_range("2014-07-01", FINAL_END, freq="MS")
    index = np.arange(len(dates))
    demand = 5400 + 17 * index + 225 * np.sin(2 * np.pi * index / 12) + (index % 7) * 9
    return pd.DataFrame({"date": dates, DEMAND: demand})


class RollingOriginTest(unittest.TestCase):
    def test_final_values_cannot_change_selection_or_predictions(self):
        original = monthly_fixture()
        altered = original.copy()
        altered.loc[altered["date"] >= FINAL_START, DEMAND] += 4000
        before = run_backtest(original)
        after = run_backtest(altered)

        self.assertEqual(before["selected_model"], after["selected_model"])
        self.assertIn(before["selected_model"], MODELS)
        self.assertIn(len(before["holdout_scores"]), (1, 2))
        for field in ("folds", "development_summary", "holdout_predictions"):
            assert_frame_equal(before[field], after[field])
        self.assertGreater(after["holdout_scores"]["rmse_mw"].min(), before["holdout_scores"]["rmse_mw"].max())

        folds = before["folds"]
        self.assertSetEqual(set(folds["horizon_months"]), {6, 12, 24})
        self.assertEqual(folds.loc[folds["horizon_months"] == 24, "validation_start"].nunique(), 2)
        self.assertTrue((folds["train_end"] < folds["validation_start"]).all())
        self.assertTrue((folds["validation_end"] < FINAL_START).all())
        self.assertEqual(before["holdout_predictions"]["date"].iloc[0], FINAL_START)
        self.assertEqual(before["holdout_predictions"]["date"].iloc[-1], FINAL_END)

    def test_duplicate_or_missing_month_is_rejected(self):
        frame = monthly_fixture()
        cases = (
            pd.concat([frame, frame.iloc[[0]]], ignore_index=True),
            frame.drop(frame.index[-3]),
            frame.drop(frame.index[-1]),
        )
        for invalid in cases:
            with self.subTest(rows=len(invalid)):
                with self.assertRaisesRegex(ValueError, "consecutive, unique month starts"):
                    split_history(invalid)

    def test_selection_rejects_final_months_and_insufficient_history(self):
        frame = monthly_fixture()
        development, _ = split_history(frame)
        with self.assertRaisesRegex(ValueError, "end before the final holdout"):
            development_scores(frame)
        with self.assertRaisesRegex(ValueError, "at least two complete development origins"):
            development_scores(development.iloc[1:])

    def test_newer_months_are_excluded(self):
        frame = monthly_fixture()
        new = pd.concat(
            [frame, pd.DataFrame({"date": [FINAL_END + pd.offsets.MonthBegin(1)], DEMAND: [100000]})],
            ignore_index=True,
        )
        development, holdout = split_history(frame)
        extended_development, extended_holdout = split_history(new)
        assert_frame_equal(development, extended_development)
        assert_frame_equal(holdout, extended_holdout)


if __name__ == "__main__":
    unittest.main()
