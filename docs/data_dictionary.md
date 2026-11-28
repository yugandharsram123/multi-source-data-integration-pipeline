# Data Dictionary

## `daily_city_metrics`

| Column | Type (logical) | Description |
|---|---|---|
| `city` | text | Canonical city name |
| `state` | text | Standardized state/region name from the COVID source |
| `report_date` | date text (`YYYY-MM-DD`) | Observation date |
| `confirmed_cases` | integer | Confirmed case count from the COVID source after documented imputation |
| `deaths` | integer | Death count from the COVID source after documented imputation |
| `recoveries` | integer | Recovery count from the COVID source after documented imputation |
| `population` | nullable integer | Population lookup value; left blank when unavailable |
| `avg_temp_c` | real | Average temperature in degrees Celsius |
| `humidity_pct` | real | Relative humidity percentage |
| `precipitation_mm` | real | Precipitation in millimetres |

## Supporting SQLite tables

- `city_population`: cleaned city-to-population lookup.
- `daily_weather`: cleaned daily weather observations, including dates and the three weather measurements.

## Quality report

- `sources`: metrics for each raw source (row counts, invalid dates, duplicate handling, missing values, and imputations where applicable).
- `final_dataset`: final row count, missing-value counts, duplicate city/date key count, unmatched lookup counts, and output columns.
- `outputs`: paths and table name written by the run.
