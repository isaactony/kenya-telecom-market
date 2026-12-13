"""Download the source files into data/raw.

Usage: python -I ingest/download.py

The Communications Authority's quarterly sector statistics reports are listed in ingest/ca_reports.csv with the
SHA-256 of the copy this project was built from. A report that is already on disk with the right hash is
skipped, and a download whose hash differs is kept but reported, because the Authority sometimes replaces a
file at the same address.

Kenya's monthly consumer price index comes from the IMF's public SDMX API (dataset CPI, all items, index).
"""
import csv
import hashlib
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CPI_URL = ("https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/CPI/+/KEN.CPI._T.IX.M"
           "?dimensionAtObservation=TIME_PERIOD&attributes=dsd&measures=all")
HEADERS = {"User-Agent": "kenya-telecom-market/1.0 (portfolio data project)"}


def fetch(url, dest, accept=None):
    req = urllib.request.Request(url.replace(" ", "%20"), headers={**HEADERS, **({"Accept": accept} if accept else {})})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        f.write(r.read())


def main():
    (RAW / "ca").mkdir(parents=True, exist_ok=True)
    (RAW / "imf").mkdir(parents=True, exist_ok=True)
    changed = 0
    for row in csv.DictReader(open(ROOT / "ingest" / "ca_reports.csv")):
        dest = RAW / "ca" / row["file"]
        if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest() == row["sha256"]:
            continue
        fetch(row["url"], dest)
        data = dest.read_bytes()
        if not data.startswith(b"%PDF"):
            sys.exit(f"{row['file']}: not a PDF")
        if hashlib.sha256(data).hexdigest() != row["sha256"]:
            changed += 1
            print(f"{row['file']}: downloaded, but it differs from the copy this project was built from")
        else:
            print(f"{row['file']}: downloaded")
    fetch(CPI_URL, RAW / "imf" / "ken_cpi_monthly.json", accept="application/json")
    print("imf/ken_cpi_monthly.json: downloaded")
    if changed:
        print(f"{changed} report(s) changed at the source since this project was built")


if __name__ == "__main__":
    main()
