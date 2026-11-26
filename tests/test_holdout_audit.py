import csv
import tempfile
import unittest
from pathlib import Path

from src.audit_holdout import audit


RESULTS = Path(__file__).resolve().parents[1] / "results"


class HoldoutAuditTests(unittest.TestCase):
    def test_published_predictions_recalculate_metrics_and_cover_each_horizon(self):
        report = audit(RESULTS)
        for model in {row["model"] for row in report}:
            spans = [row["months"] for row in report if row["model"] == model]
            self.assertEqual(spans, [6, 6, 12])
        self.assertEqual(len(report), 9)

    def test_gap_in_holdout_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            changed = Path(folder)
            with (RESULTS / "holdout_predictions.csv").open(encoding="utf-8", newline="") as file:
                reader = csv.DictReader(file)
                rows = list(reader)
                fields = reader.fieldnames
            rows[2]["date"] = rows[3]["date"]
            with (changed / "holdout_predictions.csv").open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(ValueError, "24 consecutive"):
                audit(changed)
