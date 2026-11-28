"""Command-line entry point for the data integration pipeline."""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from pipeline import run_pipeline


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Clean, integrate, and export CSV/Excel/JSON data.")
    parser.add_argument("--input-dir", type=Path, default=Path("data/raw"), help="Folder containing raw source files")
    parser.add_argument("--output-dir", type=Path, default=Path("data/processed"), help="Folder for cleaned CSV output")
    parser.add_argument("--database", type=Path, default=Path("database/analytics.db"), help="SQLite database path")
    parser.add_argument("--report-dir", type=Path, default=Path("reports"), help="Folder for data-quality reports")
    parser.add_argument("--verbose", action="store_true", help="Enable debug-level logging")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )
    report = run_pipeline(args.input_dir, args.output_dir, args.database, args.report_dir)
    print(json.dumps(report["final_dataset"], indent=2))
    print(f"\nCleaned CSV: {args.output_dir / 'cleaned_city_metrics.csv'}")
    print(f"SQLite DB:   {args.database}")
    print(f"Quality:     {args.report_dir / 'quality_report.json'}")


if __name__ == "__main__":
    main()
