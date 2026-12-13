"""Load the extracted source data into the warehouse's raw schema, as delivered.

Usage: python -I ingest/load_raw.py

Every value is stored as text so a malformed value can never stop a load. The Communications Authority
reports arrive as the table rows extract_tables.py pulled from them and the chart text extract_figures.py read
from them. The IMF CPI file is flattened to one row per month. Each source's SHA-256 goes into raw._loads, and
an unchanged source is skipped.
"""
import csv
import hashlib
import json
import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def connect():
    return psycopg.connect(
        host=os.environ["WAREHOUSE_HOST"], port=os.environ["WAREHOUSE_PORT"],
        dbname=os.environ["WAREHOUSE_DB"], user=os.environ["WAREHOUSE_USER"],
        password=os.environ["WAREHOUSE_PASSWORD"],
    )


def copy_rows(cur, table, columns, rows):
    """Replace a raw table's contents with rows of text values.

    When the columns are unchanged the table is emptied and refilled, so the staging views on top of it
    survive. When they have changed it is rebuilt, and dbt recreates the views on its next run.
    """
    cols = ", ".join(f'"{c}"' for c in columns)
    cur.execute("select array_agg(column_name::text order by ordinal_position) from information_schema.columns"
                " where table_schema = 'raw' and table_name = %s", (table,))
    existing = cur.fetchone()[0]
    if existing == list(columns):
        cur.execute(f"truncate raw.{table}")
    else:
        cur.execute(f"drop table if exists raw.{table} cascade")
        cur.execute(f"create table raw.{table} ({', '.join(f'{chr(34)}{c}{chr(34)} text' for c in columns)})")
    n = 0
    with cur.copy(f"copy raw.{table} ({cols}) from stdin") as cp:
        for r in rows:
            cp.write_row([None if v is None or v == "" else str(v) for v in r])
            n += 1
    return n


def csv_file(path):
    reader = csv.reader(open(path, newline="", encoding="utf-8"))
    return next(reader), reader


def imf_cpi(path):
    """The SDMX-JSON message holds one series; observations are keyed by position in the time dimension."""
    msg = json.load(open(path))
    periods = msg["data"]["structures"][0]["dimensions"]["observation"][0]["values"]
    series = next(iter(msg["data"]["dataSets"][0]["series"].values()))["observations"]
    rows = sorted((periods[int(k)]["value"], v[0]) for k, v in series.items() if v[0] is not None)
    return ["period", "cpi"], rows


def reports(path):
    """One row per report file on disk, with the manifest's source address."""
    manifest = {r["file"]: r for r in csv.DictReader(open(ROOT / "ingest" / "ca_reports.csv"))}
    rows = []
    for pdf in sorted(path.glob("ca_*.pdf")):
        m = manifest.get(pdf.name, {})
        rows.append((pdf.name, m.get("url"), pdf.stat().st_size, hashlib.sha256(pdf.read_bytes()).hexdigest()))
    return ["file", "url", "bytes", "sha256"], rows


SOURCES = [
    ("ca", "ca_reports", reports),
    ("ca_tables.csv", "ca_table_rows", csv_file),
    ("ca_figure_ocr.csv", "ca_figure_ocr", csv_file),
    ("imf/ken_cpi_monthly.json", "imf_cpi_monthly", imf_cpi),
]


def digest(path):
    h = hashlib.sha256()
    for f in sorted(path.glob("*")) if path.is_dir() else [path]:
        h.update(f.read_bytes())
    return h.hexdigest()


def main(raw_dir=ROOT / "data" / "raw"):
    raw_dir = Path(raw_dir)
    with connect() as conn, conn.cursor() as cur:
        cur.execute("create table if not exists raw._loads (source text primary key, table_name text, sha256 text,"
                    " row_count bigint, loaded_at timestamptz default now())")
        for source, table, reader in SOURCES:
            path = raw_dir / source
            if not path.exists():
                print(f"skip  {source}: not there yet")
                continue
            d = digest(path)
            cur.execute("select sha256 from raw._loads where source = %s", (source,))
            if (row := cur.fetchone()) and row[0] == d:
                print(f"same  {source} -> raw.{table}")
                continue
            columns, rows = reader(path)
            n = copy_rows(cur, table, columns, rows)
            cur.execute("insert into raw._loads (source, table_name, sha256, row_count) values (%s, %s, %s, %s)"
                        " on conflict (source) do update set table_name = excluded.table_name,"
                        " sha256 = excluded.sha256, row_count = excluded.row_count, loaded_at = now()",
                        (source, table, d, n))
            conn.commit()
            print(f"load  {source} -> raw.{table}: {n:,} rows")


if __name__ == "__main__":
    main(*sys.argv[1:])
