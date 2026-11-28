"""Multi-source data integration, cleaning, quality reporting, and SQLite export."""
from __future__ import annotations

import json
import logging
import re
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

LOGGER = logging.getLogger(__name__)

# Common city-name variants are mapped to one canonical spelling.
CITY_ALIASES = {
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "mysore": "Mysuru",
    "mysuru": "Mysuru",
    "mangalore": "Mangaluru",
    "mangaluru": "Mangaluru",
}

COVID_RENAME = {
    "city": "city",
    "state name": "state",
    "report date": "report_date",
    "confirmed cases": "confirmed_cases",
    "deaths": "deaths",
    "recoveries": "recoveries",
}
POPULATION_RENAME = {
    "city name": "city",
    "state / ut": "state",
    "population 2023": "population",
}
WEATHER_RENAME = {
    "city name": "city",
    "city_name": "city",
    "observed on": "report_date",
    "observed_on": "report_date",
    "avg temp c": "avg_temp_c",
    "avg_temp_c": "avg_temp_c",
    "humidity pct": "humidity_pct",
    "humidity_pct": "humidity_pct",
    "precipitation mm": "precipitation_mm",
    "precipitation_mm": "precipitation_mm",
}


def _clean_column_name(value: Any) -> str:
    """Lowercase a column label and collapse punctuation/whitespace to spaces."""
    text = str(value).strip().lower()
    text = re.sub(r"[_\-/]+", " ", text)
    return re.sub(r"\s+", " ", text)


def _rename_columns(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    result = df.copy()
    result.columns = [_clean_column_name(column) for column in result.columns]
    normalized_mapping = {_clean_column_name(key): value for key, value in mapping.items()}
    return result.rename(columns=normalized_mapping)


def _normalize_city(value: Any) -> Any:
    if pd.isna(value):
        return pd.NA
    raw = re.sub(r"\s+", " ", str(value)).strip()
    if not raw:
        return pd.NA
    key = raw.casefold()
    return CITY_ALIASES.get(key, raw.title())


def _normalize_state(value: Any) -> Any:
    if pd.isna(value):
        return pd.NA
    raw = re.sub(r"\s+", " ", str(value)).strip()
    return raw.title() if raw else pd.NA


def _parse_dates(series: pd.Series) -> pd.Series:
    # Inputs intentionally contain ISO, slash-separated, and month-name formats.
    return pd.to_datetime(series.astype("string").str.strip(), errors="coerce", format="mixed").dt.normalize()


def _to_numeric(series: pd.Series) -> pd.Series:
    cleaned = series.astype("string").str.replace(",", "", regex=False).str.strip()
    return pd.to_numeric(cleaned, errors="coerce")


def _last_non_null(series: pd.Series) -> Any:
    values = series.dropna()
    return values.iloc[-1] if not values.empty else pd.NA


def _deduplicate_by_key(df: pd.DataFrame, keys: list[str]) -> tuple[pd.DataFrame, int]:
    before = len(df)
    # Keep the last non-null value for each field, so a sparse duplicate does
    # not erase valid values supplied by an earlier row.
    aggregations = {column: _last_non_null for column in df.columns if column not in keys}
    if before == 0:
        return df.copy(), 0
    deduped = df.groupby(keys, as_index=False, dropna=False, sort=False).agg(aggregations)
    return deduped, before - len(deduped)


def _impute_by_city_then_global(df: pd.DataFrame, columns: list[str]) -> dict[str, int]:
    """Fill selected continuous/count fields using city median, then global median."""
    counts: dict[str, int] = {}
    for column in columns:
        # Use floating point during imputation because a median can be fractional.
        df[column] = pd.to_numeric(df[column], errors="coerce").astype("float64")
        missing_before = int(df[column].isna().sum())
        city_medians = df.groupby("city")[column].transform("median")
        df[column] = df[column].fillna(city_medians)
        global_median = df[column].median()
        if pd.notna(global_median):
            df[column] = df[column].fillna(global_median)
        counts[column] = missing_before - int(df[column].isna().sum())
    return counts


def _missing_by_column(df: pd.DataFrame) -> dict[str, int]:
    return {str(column): int(value) for column, value in df.isna().sum().items()}


def _read_csv_in_chunks(path: Path, chunksize: int = 50_000) -> pd.DataFrame:
    """Read a potentially large CSV and concatenate same-schema chunks row-wise."""
    chunks = list(pd.read_csv(path, dtype="string", chunksize=chunksize))
    if not chunks:
        raise ValueError(f"CSV contains no readable header/data: {path}")
    return pd.concat(chunks, ignore_index=True, sort=False)


def load_and_clean_covid(path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    raw = _read_csv_in_chunks(path)
    raw_rows = len(raw)
    df = _rename_columns(raw, COVID_RENAME)
    required = {"city", "state", "report_date", "confirmed_cases", "deaths", "recoveries"}
    missing_columns = required - set(df.columns)
    if missing_columns:
        raise ValueError(f"COVID CSV is missing required columns: {sorted(missing_columns)}")

    df["city"] = df["city"].map(_normalize_city)
    df["state"] = df["state"].map(_normalize_state)
    df["report_date"] = _parse_dates(df["report_date"])
    invalid_dates = int(df["report_date"].isna().sum())
    df = df.dropna(subset=["city", "report_date"]).copy()

    numeric_columns = ["confirmed_cases", "deaths", "recoveries"]
    for column in numeric_columns:
        df[column] = _to_numeric(df[column])
        df.loc[df[column] < 0, column] = pd.NA

    df, duplicates_removed = _deduplicate_by_key(df, ["city", "report_date"])
    # Integer-like count metrics are stored as nullable integers after imputation.
    imputed = _impute_by_city_then_global(df, numeric_columns)
    for column in numeric_columns:
        df[column] = df[column].round().astype("Int64")
    df = df.sort_values(["report_date", "city"]).reset_index(drop=True)

    metrics = {
        "raw_rows": raw_rows,
        "invalid_date_rows": invalid_dates,
        "duplicate_keys_removed": duplicates_removed,
        "missing_values_before_cleaning": _missing_by_column(_rename_columns(raw, COVID_RENAME)),
        "imputed_values": imputed,
        "clean_rows": len(df),
        "missing_values_after_cleaning": _missing_by_column(df),
    }
    return df, metrics


def load_and_clean_population(path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    raw = pd.read_excel(path, dtype="object")
    raw_rows = len(raw)
    df = _rename_columns(raw, POPULATION_RENAME)
    required = {"city", "state", "population"}
    missing_columns = required - set(df.columns)
    if missing_columns:
        raise ValueError(f"Population workbook is missing required columns: {sorted(missing_columns)}")

    df["city"] = df["city"].map(_normalize_city)
    df["state"] = df["state"].map(_normalize_state)
    df["population"] = _to_numeric(df["population"])
    df.loc[df["population"] <= 0, "population"] = pd.NA
    df = df.dropna(subset=["city"]).copy()
    df, duplicates_removed = _deduplicate_by_key(df, ["city"])
    df["population"] = df["population"].round().astype("Int64")
    metrics = {
        "raw_rows": raw_rows,
        "duplicate_city_rows_removed": duplicates_removed,
        "missing_values_before_cleaning": _missing_by_column(_rename_columns(raw, POPULATION_RENAME)),
        "clean_rows": len(df),
        "missing_values_after_cleaning": _missing_by_column(df),
    }
    return df, metrics


def load_and_clean_weather(path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    with path.open("r", encoding="utf-8") as file:
        raw_records = json.load(file)
    if not isinstance(raw_records, list):
        raise ValueError("Weather JSON must contain a top-level list of records")
    raw = pd.DataFrame(raw_records)
    raw_rows = len(raw)
    df = _rename_columns(raw, WEATHER_RENAME)
    required = {"city", "report_date", "avg_temp_c", "humidity_pct", "precipitation_mm"}
    missing_columns = required - set(df.columns)
    if missing_columns:
        raise ValueError(f"Weather JSON is missing required fields: {sorted(missing_columns)}")

    df["city"] = df["city"].map(_normalize_city)
    df["report_date"] = _parse_dates(df["report_date"])
    invalid_dates = int(df["report_date"].isna().sum())
    df = df.dropna(subset=["city", "report_date"]).copy()
    for column in ["avg_temp_c", "humidity_pct", "precipitation_mm"]:
        df[column] = _to_numeric(df[column])
    df.loc[(df["humidity_pct"] < 0) | (df["humidity_pct"] > 100), "humidity_pct"] = pd.NA
    df.loc[df["precipitation_mm"] < 0, "precipitation_mm"] = pd.NA
    df, duplicates_removed = _deduplicate_by_key(df, ["city", "report_date"])
    imputed = _impute_by_city_then_global(df, ["avg_temp_c", "humidity_pct", "precipitation_mm"])
    df = df.sort_values(["report_date", "city"]).reset_index(drop=True)
    metrics = {
        "raw_rows": raw_rows,
        "invalid_date_rows": invalid_dates,
        "duplicate_keys_removed": duplicates_removed,
        "missing_values_before_cleaning": _missing_by_column(_rename_columns(raw, WEATHER_RENAME)),
        "imputed_values": imputed,
        "clean_rows": len(df),
        "missing_values_after_cleaning": _missing_by_column(df),
    }
    return df, metrics


def run_pipeline(
    input_dir: str | Path = "data/raw",
    output_dir: str | Path = "data/processed",
    database_path: str | Path = "database/analytics.db",
    report_dir: str | Path = "reports",
) -> dict[str, Any]:
    """Run the complete ETL pipeline and return its quality report."""
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    database_path = Path(database_path)
    report_dir = Path(report_dir)

    for path in [output_dir, database_path.parent, report_dir]:
        path.mkdir(parents=True, exist_ok=True)

    LOGGER.info("Loading and cleaning source files")
    covid, covid_metrics = load_and_clean_covid(input_dir / "covid_cases.csv")
    population, population_metrics = load_and_clean_population(input_dir / "city_population.xlsx")
    weather, weather_metrics = load_and_clean_weather(input_dir / "weather.json")

    # COVID is the fact table: left joins retain every valid city/date record.
    merged = covid.merge(population[["city", "population"]], on="city", how="left", validate="many_to_one")
    merged = merged.merge(
        weather[["city", "report_date", "avg_temp_c", "humidity_pct", "precipitation_mm"]],
        on=["city", "report_date"],
        how="left",
        validate="one_to_one",
    )

    final_rows = len(merged)
    population_unmatched = int(merged["population"].isna().sum())
    weather_unmatched = int(merged["avg_temp_c"].isna().sum())
    merged = merged.sort_values(["report_date", "city"]).reset_index(drop=True)
    merged["report_date"] = pd.to_datetime(merged["report_date"]).dt.strftime("%Y-%m-%d")

    # Keep the canonical output schema stable and friendly for SQL consumers.
    ordered_columns = [
        "city", "state", "report_date", "confirmed_cases", "deaths", "recoveries",
        "population", "avg_temp_c", "humidity_pct", "precipitation_mm",
    ]
    merged = merged[ordered_columns]

    csv_path = output_dir / "cleaned_city_metrics.csv"
    merged.to_csv(csv_path, index=False)

    LOGGER.info("Exporting cleaned tables to SQLite: %s", database_path)
    with sqlite3.connect(database_path) as connection:
        merged.to_sql("daily_city_metrics", connection, if_exists="replace", index=False)
        population.to_sql("city_population", connection, if_exists="replace", index=False)
        weather_out = weather.copy()
        weather_out["report_date"] = pd.to_datetime(weather_out["report_date"]).dt.strftime("%Y-%m-%d")
        weather_out.to_sql("daily_weather", connection, if_exists="replace", index=False)
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_daily_city_metrics_city_date "
            "ON daily_city_metrics(city, report_date)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_daily_weather_city_date "
            "ON daily_weather(city, report_date)"
        )
        connection.commit()

    final_metrics = {
        "rows": final_rows,
        "missing_values": _missing_by_column(merged),
        "duplicate_city_date_keys": int(merged.duplicated(["city", "report_date"]).sum()),
        "rows_without_population_match": population_unmatched,
        "rows_without_weather_match": weather_unmatched,
        "columns": ordered_columns,
    }
    report: dict[str, Any] = {
        "project": "Multi-Source Data Integration and Cleaning Pipeline",
        "dataset_note": "Synthetic demonstration data; not official public-health or weather statistics.",
        "sources": {
            "covid_csv": covid_metrics,
            "population_excel": population_metrics,
            "weather_json": weather_metrics,
        },
        "final_dataset": final_metrics,
        "outputs": {
            "cleaned_csv": str(csv_path),
            "sqlite_database": str(database_path),
            "sqlite_table": "daily_city_metrics",
        },
    }

    report_path = report_dir / "quality_report.json"
    report_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    comparison_rows = [
        {"metric": "COVID source rows", "before": covid_metrics["raw_rows"], "after": covid_metrics["clean_rows"]},
        {"metric": "COVID invalid dates", "before": covid_metrics["invalid_date_rows"], "after": 0},
        {"metric": "COVID duplicate keys removed", "before": covid_metrics["duplicate_keys_removed"], "after": 0},
        {"metric": "Weather source rows", "before": weather_metrics["raw_rows"], "after": weather_metrics["clean_rows"]},
        {"metric": "Weather duplicate keys removed", "before": weather_metrics["duplicate_keys_removed"], "after": 0},
        {"metric": "Final dataset rows", "before": covid_metrics["raw_rows"], "after": final_metrics["rows"]},
        {"metric": "Final missing population values", "before": population_metrics["missing_values_before_cleaning"].get("population", 0), "after": final_metrics["missing_values"].get("population", 0)},
    ]
    pd.DataFrame(comparison_rows).to_csv(report_dir / "before_after_quality.csv", index=False)

    LOGGER.info("Pipeline completed: %s rows written", final_rows)
    return report
