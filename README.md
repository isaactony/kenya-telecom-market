# Kenya's telecom and mobile money market

Almost eighteen years of the Communications Authority of Kenya's quarterly sector statistics (December 2008 to
June 2026) rebuilt as one dataset: subscriptions and market shares for every operator, mobile money subscriptions,
agents and transfers for every provider, and market totals. From mid 2022 the operator figures are only printed as
labels on charts, so those are read by hand and checked against OCR.

Write-up: https://isaactony.github.io/projects/kenya-telecom-market/

## Sources

| Data | Source | Licence |
| --- | --- | --- |
| Quarterly sector statistics reports, 66 PDFs | Communications Authority of Kenya, https://www.ca.go.ke/statistics | CA terms |
| Consumer price index, Kenya, all items, monthly | IMF CPI dataset (SDMX 3.0 API) | IMF terms |

The PDFs are not in this repository. `ingest/ca_reports.csv` lists every report with its URL, size and SHA-256, and
`data/raw/SHA256SUMS` lists every file used.

## How it fits together

- `ingest/download.py` fetches the reports and the CPI series and checks each report against its hash.
- `ingest/extract_tables.py` runs `pdftotext -layout` on every report, finds tables by their captions (and the
  untitled summary table at the front of the newer reports), repairs numbers that wrap across lines and writes
  each data row with its page, line, label, the text above and below it, and the column each value sits in.
- `ingest/extract_figures.py` pulls every chart image out of the reports from 2021/22 onwards with `pdfimages`
  and reads it with Apple's Vision text recogniser (`ingest/ocr.swift`, compiled to `build/ocr` with
  `swiftc -O ingest/ocr.swift -o build/ocr`) at its own size, enlarged and turned a quarter turn each way.
- `ingest/load_raw.py` loads everything into a `raw` schema and skips files whose hash hasn't changed.
- `dbt/` builds everything else in Postgres 16:
  - seeds describe the columns of each table in each report (`ca_table_layouts`), map row labels to operators and
    measures (`ca_entity_patterns`, `ca_measure_patterns`), hold my readings of the share labels on the charts
    (`ca_chart_shares`) and explain every known problem in the source (`ca_known_source_issues`)
  - `int_ca__row_labels` resolves wrapped operator names by trying the label, the line above and the lines below
  - `int_ca__latest_values` keeps the latest report's figure for each quarter
  - `mart_market_shares`, `mart_market_concentration`, `mart_implied_subscriptions`, `mart_market_totals`,
    `mart_mobile_money_providers` and `mart_value_per_user` answer the questions in the write-up
  - `mart_checks` has one row per check (operators add up to the total, chart shares add up to 100, each chart
    reading appears in the OCR text, no chart repeats the previous one) with a status and a reason for each failure
  - `mart_restatements` and `mart_repeated_values` list figures that change between reports and figures carried
    forward unchanged
- Tests fail the build if any check fails without an explanation, if an explanation no longer matches a failure,
  if a table named in the layouts wasn't found, or if shares don't add up.
- `metabase/` defines four dashboards as YAML and deploys them through the Metabase API.
- `analysis/charts.py` draws the article's charts and `analysis/export_csv.py` writes its download files.

## Running it

```bash
docker compose up -d
python -m venv .venv && .venv/bin/pip install -r requirements.txt
mkdir -p build && swiftc -O ingest/ocr.swift -o build/ocr
.venv/bin/python -I ingest/download.py
.venv/bin/python -I ingest/extract_tables.py data/raw/ca data/raw/ca_tables.csv
.venv/bin/python -I ingest/extract_figures.py data/raw/ca data/raw/ca_figure_ocr.csv
.venv/bin/python -I ingest/load_raw.py
set -a && . ./.env && set +a && (cd dbt && ../.venv/bin/dbt build --profiles-dir .)
.venv/bin/python -I metabase/connect.py
.venv/bin/python -I metabase/deploy.py --prune
.venv/bin/python -I analysis/charts.py docs/charts
```

The OCR step needs macOS. `.env` needs `WAREHOUSE_PASSWORD`, `METABASE_READER_PASSWORD`, `MB_URL` and `MB_API_KEY`.
