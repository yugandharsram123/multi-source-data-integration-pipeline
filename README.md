# Multi-Source Data Integration and Cleaning Pipeline

A reproducible Python ETL project that combines messy CSV, Excel, and JSON data into one clean city-level dataset, audits data quality, and exports the result to SQLite.

> **Dataset notice:** The bundled city-level COVID, population, and weather rows are synthetic examples for demonstrating data engineering techniques. They are not official statistics.

## Project objectives

- Read data from CSV, Excel (`.xlsx`), and JSON sources.
- Standardize column names, city aliases, string casing, dates, and numeric formats.
- Handle missing values and duplicate records using documented rules.
- Concatenate CSV chunks row-wise, then integrate the sources using key-based left joins while preserving the COVID fact rows.
- Export the clean dataset to CSV and a SQL database (SQLite).
- Produce before/after data-quality reports and automated integration tests.

## Repository structure

```text
multi-source-data-integration-pipeline/
├── data/
│   ├── raw/
│   │   ├── covid_cases.csv
│   │   ├── city_population.xlsx
│   │   └── weather.json
│   └── processed/                 # generated cleaned CSV
├── database/                      # generated SQLite database
├── docs/
│   ├── cleaning_decisions.md
│   └── data_dictionary.md
├── sql/
│   └── analysis_queries.sql        # sample queries against SQLite
├── .github/workflows/             # automated tests on pushes / pull requests
├── reports/                       # generated quality reports
├── tests/
│   └── test_pipeline.py
├── main.py                         # command-line entry point
├── pipeline.py                     # ETL implementation
├── requirements.txt
└── README.md
```

## Requirements

- Python 3.10 or newer
- `pandas`
- `openpyxl`

SQLite is included with Python; no separate database server is required.

## Run locally

### 1. Clone or open the project

```bash
git clone https://github.com/<your-username>/multi-source-data-integration-pipeline.git
cd multi-source-data-integration-pipeline
```

### 2. Create and activate a virtual environment

**Windows PowerShell:**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Run the ETL pipeline

```bash
python main.py
```

Optional custom paths:

```bash
python main.py --input-dir data/raw --output-dir data/processed --database database/analytics.db --report-dir reports
```

### 5. Run the tests

```bash
python -m unittest discover -s tests -v
```

## Outputs

After a successful run, the project creates:

| Output | Purpose |
|---|---|
| `data/processed/cleaned_city_metrics.csv` | Final integrated dataset |
| `database/analytics.db` | SQLite database containing `daily_city_metrics`, `city_population`, and `daily_weather` tables |
| `reports/quality_report.json` | Detailed source and final data-quality metrics |
| `reports/before_after_quality.csv` | Compact before/after quality summary |

Example SQL query:

```sql
SELECT city, report_date, confirmed_cases, population, avg_temp_c
FROM daily_city_metrics
ORDER BY report_date, city;
```

You can inspect the database with DB Browser for SQLite or Python's built-in `sqlite3` module. Sample analysis queries are in [`sql/analysis_queries.sql`](sql/analysis_queries.sql). GitHub Actions also runs the unit/integration tests on pushes and pull requests.

## Cleaning decisions

The choices are documented in [`docs/cleaning_decisions.md`](docs/cleaning_decisions.md), including alias normalization, date parsing, numeric conversion, missing-value handling, deduplication, and join strategy. The output columns are defined in [`docs/data_dictionary.md`](docs/data_dictionary.md).

## GitHub upload guide

1. Sign in to [GitHub](https://github.com/) and create a new repository named `multi-source-data-integration-pipeline`. Choose **Public** or **Private**. Do not initialize it with a README, `.gitignore`, or license because this project already includes those files.
2. Open a terminal in this project folder.
3. Configure Git once on your computer, if you have not already:

   ```bash
   git config --global user.name "Your Name"
   git config --global user.email "you@example.com"
   ```

4. Initialize the local repository and commit the project:

   ```bash
   git init
   git add .
   git commit -m "Build multi-source data integration pipeline"
   git branch -M main
   ```

5. Connect the new GitHub repository and push:

   ```bash
   git remote add origin https://github.com/<your-username>/multi-source-data-integration-pipeline.git
   git push -u origin main
   ```

6. Refresh the GitHub repository page. Confirm that `README.md`, `pipeline.py`, `main.py`, `data/`, `docs/`, and `tests/` are visible.

### Updating the project later

After changing files, run the tests and then push a new commit:

```bash
python -m unittest discover -s tests -v
git add .
git commit -m "Describe your update"
git push
```

### Common GitHub upload issues

- **`git` is not recognized:** install Git for Windows and reopen the terminal.
- **Authentication failure:** use GitHub's browser sign-in prompt or configure a Git credential manager; GitHub account passwords are not accepted for HTTPS Git operations.
- **`remote origin already exists`:** run `git remote -v`; update it with `git remote set-url origin https://github.com/<your-username>/multi-source-data-integration-pipeline.git`.
- **Push rejected because the remote has commits:** the simplest fix for a brand-new project is to create the GitHub repository without initializing it with extra files. If it already has a README or other commit, pull/reconcile the histories before pushing rather than force-pushing blindly.

## Scope and limitations

This is an educational ETL example. Production deployment would additionally need source-specific validation rules, schema/version management, stronger provenance, configurable imputation policies, and operational monitoring. The synthetic dataset should be replaced with approved data before using the pipeline for real analysis.
