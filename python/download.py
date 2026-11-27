"""
FFIEC Call Reports Downloader
Downloads quarterly call report data (FFIEC 031/041) from CDR.
Resumable, checksum-verified, rate-limited.
"""

import os
import hashlib
import zipfile
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, List
from urllib.parse import urljoin

import requests
from tqdm import tqdm

# ─── Configuration ──────────────────────────────────────────────
BASE_URL = "https://cdr.ffiec.gov/public/PWS/DownloadBulkData.aspx"
DATA_DIR = Path(__file__).parent.parent / "data" / "raw"
MANIFEST_FILE = DATA_DIR / "download_manifest.json"

# Rate limit: be a good citizen
REQUEST_DELAY_SECONDS = 2
CHUNK_SIZE = 1024 * 1024  # 1MB chunks

# ─── Logging ────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(DATA_DIR / "download.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


# ─── Helpers ────────────────────────────────────────────────────
def sha256_checksum(filepath: Path) -> str:
    """Calculate SHA256 for integrity verification."""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK_SIZE), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest() -> dict:
    """Load download manifest (tracks completed quarters)."""
    if MANIFEST_FILE.exists():
        import json
        with open(MANIFEST_FILE) as f:
            return json.load(f)
    return {"completed": [], "failed": []}


def save_manifest(manifest: dict):
    import json
    with open(MANIFEST_FILE, "w") as f:
        json.dump(manifest, f, indent=2)


def quarter_str(year: int, quarter: int) -> str:
    """Format as YYYYQQ (e.g., 2024Q1)."""
    return f"{year}Q{quarter}"


def parse_quarter(qstr: str) -> tuple[int, int]:
    """Parse YYYYQQ -> (year, quarter)."""
    year = int(qstr[:4])
    quarter = int(qstr[5])
    return year, quarter


def get_quarters_since(start_year: int, start_quarter: int) -> List[str]:
    """Generate quarter list from start to previous quarter."""
    now = datetime.now()
    current_quarter = (now.month - 1) // 3 + 1
    current_year = now.year

    quarters = []
    y, q = start_year, start_quarter
    while (y < current_year) or (y == current_year and q < current_quarter):
        quarters.append(quarter_str(y, q))
        q += 1
        if q > 4:
            q = 1
            y += 1
    return quarters


# ─── Core Download Logic ────────────────────────────────────────
def download_quarter(year: int, quarter: int, force: bool = False) -> bool:
    """
    Download a single quarter's call report data.
    Returns True on success, False on failure.
    """
    qstr = quarter_str(year, quarter)
    manifest = load_manifest()

    if qstr in manifest["completed"] and not force:
        logger.info(f"[{qstr}] Already downloaded, skipping (use --force to re-download)")
        return True

    # FFIEC bulk download URL pattern
    # Note: Actual URL structure may vary; this is the documented pattern
    filename = f"FFIEC_CDR_{year}_{quarter}.zip"
    url = f"https://cdr.ffiec.gov/public/PWS/DownloadBulkData.aspx?file={filename}"

    dest = DATA_DIR / filename
    temp_dest = DATA_DIR / f".{filename}.part"

    logger.info(f"[{qstr}] Starting download from {url}")

    try:
        # Stream download with progress bar
        with requests.get(url, stream=True, timeout=300) as response:
            response.raise_for_status()
            total_size = int(response.headers.get("content-length", 0))

            with open(temp_dest, "wb") as f, tqdm(
                total=total_size, unit="B", unit_scale=True, desc=qstr
            ) as pbar:
                for chunk in response.iter_content(chunk_size=CHUNK_SIZE):
                    if chunk:
                        f.write(chunk)
                        pbar.update(len(chunk))

        # Verify download
        if not temp_dest.exists() or temp_dest.stat().st_size == 0:
            raise RuntimeError("Download produced empty file")

        # Atomic move
        temp_dest.replace(dest)
        logger.info(f"[{qstr}] Downloaded {dest.stat().st_size / 1e6:.1f} MB")

        # Verify zip integrity
        with zipfile.ZipFile(dest, "r") as zf:
            bad = zf.testzip()
            if bad:
                raise RuntimeError(f"Corrupt zip: {bad}")
            logger.info(f"[{qstr}] Zip integrity OK: {len(zf.namelist())} files")

        # Update manifest
        manifest["completed"].append(qstr)
        manifest["failed"] = [f for f in manifest["failed"] if f != qstr]
        save_manifest(manifest)

        logger.info(f"[{qstr}] ✓ Complete")
        return True

    except Exception as e:
        logger.error(f"[{qstr}] ✗ Failed: {e}")
        manifest["failed"].append(qstr)
        save_manifest(manifest)
        if temp_dest.exists():
            temp_dest.unlink()
        return False


def extract_quarter(year: int, quarter: int) -> Path:
    """Extract zip to quarter-named directory."""
    qstr = quarter_str(year, quarter)
    zip_path = DATA_DIR / f"FFIEC_CDR_{year}_{quarter}.zip"
    extract_dir = DATA_DIR / qstr

    if extract_dir.exists():
        logger.info(f"[{qstr}] Already extracted")
        return extract_dir

    logger.info(f"[{qstr}] Extracting to {extract_dir}")
    extract_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(extract_dir)

    logger.info(f"[{qstr}] Extracted {len(list(extract_dir.rglob('*')))} files")
    return extract_dir


# ─── CLI Entry Point ────────────────────────────────────────────
if __name__ == "__main__":
    import argparse
    import time

    parser = argparse.ArgumentParser(description="Download FFIEC Call Reports")
    parser.add_argument("--start-year", type=int, default=2020, help="Start year (default: 2020)")
    parser.add_argument("--start-quarter", type=int, default=1, help="Start quarter 1-4 (default: 1)")
    parser.add_argument("--quarter", type=str, help="Single quarter YYYYQQ (e.g., 2024Q1)")
    parser.add_argument("--force", action="store_true", help="Re-download even if completed")
    parser.add_argument("--extract", action="store_true", help="Extract after download")
    args = parser.parse_args()

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if args.quarter:
        year, quarter = parse_quarter(args.quarter)
        quarters = [args.quarter]
    else:
        quarters = get_quarters_since(args.start_year, args.start_quarter)

    logger.info(f"Processing {len(quarters)} quarters: {quarters[0]} → {quarters[-1]}")

    for i, qstr in enumerate(quarters):
        year, quarter = parse_quarter(qstr)
        success = download_quarter(year, quarter, force=args.force)

        if success and args.extract:
            extract_quarter(year, quarter)

        # Rate limiting between requests
        if i < len(quarters) - 1:
            time.sleep(REQUEST_DELAY_SECONDS)

    # Summary
    manifest = load_manifest()
    logger.info(f"Completed: {len(manifest['completed'])} | Failed: {len(manifest['failed'])}")
    if manifest["failed"]:
        logger.warning(f"Failed quarters: {manifest['failed']}")
        exit(1)