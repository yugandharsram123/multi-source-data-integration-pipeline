# Cleaning and Integration Decisions

## 1. Source files

| Input | Format | Role | Key fields |
|---|---|---|---|
| `data/raw/covid_cases.csv` | CSV | Daily city-level case metrics | `city`, `report_date` |
| `data/raw/city_population.xlsx` | Excel workbook | City population lookup | `city` |
| `data/raw/weather.json` | JSON array | Daily city weather observations | `city`, `report_date` |

All supplied records are synthetic examples created for this project. They are not official COVID, population, or weather statistics.

## 2. Standardization

- CSV input is read in chunks and stacked row-wise with `pandas.concat`, demonstrating concatenation for larger extracts. Column labels are stripped, lowercased, and normalized so whitespace, underscores, slashes, and hyphens do not create different names.
- City and state strings are trimmed, repeated whitespace is collapsed, and display casing is standardized.
- The aliases `Bangalore`/`Bengaluru`, `Mysore`/`Mysuru`, and `Mangalore`/`Mangaluru` resolve to the canonical names `Bengaluru`, `Mysuru`, and `Mangaluru`.
- Dates are parsed from ISO, slash-separated, and month-name representations, then represented as `YYYY-MM-DD` in output files.
- Numeric strings have thousands separators removed before numeric conversion. Unparseable values become missing values. Negative counts, population values at or below zero, invalid humidity percentages, and negative precipitation are treated as missing.

## 3. Missing-value policy

- COVID counts (`confirmed_cases`, `deaths`, `recoveries`) and weather measurements are imputed using the median for the same city. If a city has no usable value for a field, the global median for that field is used.
- Population is deliberately **not** imputed. Population is a city-level reference value, and inventing it from other cities or daily observations would be misleading. A missing population remains SQL `NULL` / CSV blank and is reported.
- If a weather record does not exist for a COVID city/date, the left join retains the COVID row and weather columns remain missing. The pipeline does not fabricate a weather observation for a missing city/date.

## 4. Duplicate handling

- COVID records are unique by (`city`, `report_date`). Weather records are unique by the same key. Population records are unique by `city`.
- For duplicate keys, the pipeline keeps the last non-null value for each non-key field. This retains valid values when a later duplicate contains blanks.
- Invalid or missing city/date keys are not eligible for the daily fact table and are excluded; their counts are recorded in the quality report.

## 5. Integration and SQL handoff

- `daily_city_metrics` starts from cleaned COVID data and left-joins population by city and weather by city/date. This preserves all valid COVID city/date observations.
- `city_population` and `daily_weather` are also retained as separate cleaned SQLite tables for traceability.
- SQLite database: `database/analytics.db`.
- Primary consumption table: `daily_city_metrics`.
- Indexes are created on city/date key columns for the daily metric and weather tables.

## 6. Quality checks

The pipeline reports raw and cleaned row counts, invalid dates, duplicate keys removed, missing values before and after cleaning, imputation counts, final missing values, duplicate final keys, and unmatched population/weather rows. See `reports/quality_report.json` and `reports/before_after_quality.csv` after running the pipeline.
