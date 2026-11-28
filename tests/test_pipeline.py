from __future__ import annotations

import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from pipeline import run_pipeline


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class PipelineIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = Path(tempfile.mkdtemp(prefix="pipeline_test_"))
        self.input_dir = self.temp_dir / "raw"
        self.input_dir.mkdir()
        shutil.copy(PROJECT_ROOT / "data/raw/covid_cases.csv", self.input_dir / "covid_cases.csv")
        shutil.copy(PROJECT_ROOT / "data/raw/city_population.xlsx", self.input_dir / "city_population.xlsx")
        shutil.copy(PROJECT_ROOT / "data/raw/weather.json", self.input_dir / "weather.json")

    def tearDown(self) -> None:
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_pipeline_creates_csv_sqlite_and_quality_reports(self) -> None:
        output_dir = self.temp_dir / "processed"
        report_dir = self.temp_dir / "reports"
        database = self.temp_dir / "database" / "analytics.db"

        report = run_pipeline(self.input_dir, output_dir, database, report_dir)

        self.assertTrue((output_dir / "cleaned_city_metrics.csv").exists())
        self.assertTrue((report_dir / "quality_report.json").exists())
        self.assertTrue((report_dir / "before_after_quality.csv").exists())
        self.assertTrue(database.exists())
        self.assertEqual(report["final_dataset"]["rows"], 5)
        self.assertEqual(report["final_dataset"]["duplicate_city_date_keys"], 0)

        result = pd.read_csv(output_dir / "cleaned_city_metrics.csv")
        self.assertIn("Bengaluru", set(result["city"]))
        self.assertIn("Mysuru", set(result["city"]))
        self.assertEqual(result["report_date"].str.match(r"^\d{4}-\d{2}-\d{2}$").all(), True)
        self.assertEqual(int(result.loc[result["city"] == "Bengaluru", "confirmed_cases"].iloc[0]), 120)

        with sqlite3.connect(database) as connection:
            tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertIn("daily_city_metrics", tables)
            sql_rows = connection.execute("SELECT COUNT(*) FROM daily_city_metrics").fetchone()[0]
            self.assertEqual(sql_rows, 5)

    def test_unknown_population_is_not_fabricated(self) -> None:
        report = run_pipeline(
            self.input_dir,
            self.temp_dir / "processed",
            self.temp_dir / "database" / "analytics.db",
            self.temp_dir / "reports",
        )
        result = pd.read_csv(self.temp_dir / "processed" / "cleaned_city_metrics.csv")
        mangaluru_population = result.loc[result["city"] == "Mangaluru", "population"].iloc[0]
        self.assertTrue(pd.isna(mangaluru_population))
        self.assertEqual(report["final_dataset"]["rows_without_population_match"], 1)


if __name__ == "__main__":
    unittest.main()
