"""Download the full Sharadar history (Nasdaq Data Link bulk export) and keep it for good.

Runs in GitHub Actions (.github/workflows/sharadar.yml) with the repository secret SHARADAR_API_KEY.
For each table it asks Nasdaq Data Link for a bulk export, waits until the file is ready, downloads
the zipped CSV, and writes a Parquet copy. Both go to a GitHub release on this private repository
(the zips are the original CSVs to keep in Google Drive; the Parquet files are what the engine reads).

Tables (each one the subscription does not include is skipped, not fatal):
  SF1      core fundamentals, 1998 on, delisted companies included (the survivorship-free part)
  SEP      daily equity prices, delisted included
  TICKERS  company metadata, delisting dates, exchanges, CIKs
  ACTIONS  splits, delistings, acquisitions, bankruptcies, ticker changes
  DAILY    daily market cap, EV and valuation ratios
  SF3, SF2 13F holdings and insider trades, if the plan includes them

  python fetch_sharadar.py --out sharadar/          # needs SHARADAR_API_KEY in the environment
"""
from __future__ import annotations

import argparse
import os
import sys
import time
import zipfile
from pathlib import Path

import requests

BASE = "https://data.nasdaq.com/api/v3/datatables/SHARADAR/{table}.json"
TABLES = ["TICKERS", "ACTIONS", "SF1", "SEP", "DAILY", "SF3", "SF2"]


def export_link(table: str, key: str, wait_minutes: int = 60) -> str | None:
    """Ask for a bulk export and wait until its file is ready. None if the plan doesn't include the table."""
    deadline = time.time() + wait_minutes * 60
    while True:
        r = requests.get(BASE.format(table=table), params={"qopts.export": "true", "api_key": key}, timeout=60)
        if r.status_code in (403, 404):
            print(f"{table}: not in this subscription ({r.status_code}); skipped", flush=True)
            return None
        if r.status_code == 429:
            time.sleep(30)
            continue
        r.raise_for_status()
        f = r.json()["datatable_bulk_download"]["file"]
        print(f"{table}: export {f.get('status')} (snapshot {f.get('data_snapshot_time')})", flush=True)
        if f.get("link") and str(f.get("status", "")).lower() == "fresh":
            return f["link"]
        if time.time() > deadline:
            raise SystemExit(f"{table}: export not ready after {wait_minutes} minutes; run again later")
        time.sleep(30)


def download(url: str, path: Path) -> None:
    with requests.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(1 << 22):
                f.write(chunk)
    print(f"  {path.name}: {path.stat().st_size / 1e6:,.0f} MB", flush=True)


def to_parquet(zpath: Path, out: Path, block_size: int = 64 << 20) -> int:
    """Stream the zipped CSV into Parquet (SEP is tens of millions of rows; never all in memory)."""
    import pyarrow as pa
    import pyarrow.csv as pcsv
    import pyarrow.parquet as pq

    with zipfile.ZipFile(zpath) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        # Types come from the first block; a column empty there becomes text, and whole numbers become
        # floats, so a later block (a value appearing, a decimal) can't break the stream.
        with z.open(name) as f:
            first = pcsv.open_csv(f, read_options=pcsv.ReadOptions(block_size=block_size)).schema
        types = {fld.name: (pa.string() if pa.types.is_null(fld.type) else
                            pa.float64() if pa.types.is_integer(fld.type) else fld.type) for fld in first}
        with z.open(name) as f:
            reader = pcsv.open_csv(f, read_options=pcsv.ReadOptions(block_size=block_size),
                                   convert_options=pcsv.ConvertOptions(column_types=types,
                                                                       strings_can_be_null=True))
            writer, rows = None, 0
            for batch in reader:
                if writer is None:
                    writer = pq.ParquetWriter(out, batch.schema, compression="zstd")
                writer.write_table(pa.Table.from_batches([batch]))
                rows += batch.num_rows
            if writer:
                writer.close()
    print(f"  {out.name}: {rows:,} rows, {out.stat().st_size / 1e6:,.0f} MB", flush=True)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="sharadar")
    ap.add_argument("--tables", default=",".join(TABLES))
    a = ap.parse_args()
    key = os.environ.get("SHARADAR_API_KEY")
    if not key:
        raise SystemExit("SHARADAR_API_KEY is not set")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    got = []
    for t in a.tables.split(","):
        link = export_link(t, key)
        if not link:
            continue
        z = out / f"SHARADAR_{t}.zip"
        download(link, z)
        rows = to_parquet(z, out / f"SHARADAR_{t}.parquet")
        got.append(f"{t}: {rows:,} rows")
    if not any(g.startswith(("SF1", "SEP")) for g in got):
        raise SystemExit("neither SF1 nor SEP downloaded; check the subscription and the key")
    (out / "MANIFEST.txt").write_text(f"Downloaded {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}\n"
                                      + "\n".join(got) + "\n")
    print("\n".join(got))


if __name__ == "__main__":
    sys.exit(main())
