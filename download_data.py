"""Download raw public datasets for the two portfolio projects.
Run from the portfolio root with Python 3.10+: python download_data.py
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import io
import time
import zipfile

import requests

ROOT = Path(__file__).resolve().parent
TASKS = {
    "online retail ii": (
        "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip",
        ROOT / "data" / "raw" / "online_retail_ii.xlsx",
        True,
    ),
    "FRED DGS10": (
        "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10",
        ROOT / "data" / "raw" / "DGS10.csv",
        False,
    ),
}


def download(name, url, destination, zipped):
    destination.parent.mkdir(parents=True, exist_ok=True)
    error = None
    for attempt in range(3):
        try:
            response = requests.get(
                url, headers={"User-Agent": "PublicDataResumePortfolio/1.0"},
                timeout=(15, 90),
            )
            response.raise_for_status()
            body = response.content
            if zipped:
                with zipfile.ZipFile(io.BytesIO(body)) as archive:
                    xlsx = next(n for n in archive.namelist() if n.lower().endswith(".xlsx"))
                    body = archive.read(xlsx)
            destination.write_bytes(body)
            return f"{name}: {len(body):,} bytes -> {destination.relative_to(ROOT)}"
        except Exception as exc:
            error = exc
            time.sleep(attempt + 1)
    raise RuntimeError(f"Could not download {name}: {error}")


with ThreadPoolExecutor(max_workers=2) as pool:
    futures = [pool.submit(download, name, *details) for name, details in TASKS.items()]
    for future in as_completed(futures):
        print(future.result())
