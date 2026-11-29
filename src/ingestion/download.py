"""
Download raw OpenPlay release assets with checksum verification.

The release publishes a single shots.parquet covering all competitions and
seasons. No per-competition/season files are available in v0.1.0.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import requests

RELEASE_BASE = "https://github.com/nlbair/openplay/releases/download/data-v0.1.0"
RELEASE_TAG = "data-v0.1.0"
LICENCE_REF = "openplay attribution-only (Noah Bair) — see LICENSE"

RAW_DIR = Path("data/raw/openplay")

ASSETS = {
    "shots.parquet": f"{RELEASE_BASE}/shots.parquet",
    "coverage.csv": f"{RELEASE_BASE}/coverage.csv",
    "qualifier_dictionary.csv": f"{RELEASE_BASE}/qualifier_dictionary.csv",
    "known_gaps.csv": f"{RELEASE_BASE}/known_gaps.csv",
    "checksums.json": f"{RELEASE_BASE}/checksums.json",
}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def download_asset(filename: str, dest_dir: Path, force: bool = False) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / filename
    if dest.exists() and not force:
        print(f"  already exists: {dest}")
        return dest
    url = ASSETS[filename]
    print(f"  GET {url}")
    resp = requests.get(url, stream=True, timeout=120)
    resp.raise_for_status()
    with open(dest, "wb") as f:
        for chunk in resp.iter_content(chunk_size=65536):
            f.write(chunk)
    print(f"  saved {dest.stat().st_size:,} bytes → {dest}")
    return dest


def verify_checksums(dest_dir: Path) -> dict[str, bool]:
    checksums_file = dest_dir / "checksums.json"
    if not checksums_file.exists():
        raise FileNotFoundError(f"checksums.json not found in {dest_dir}")
    expected = json.loads(checksums_file.read_text())
    results: dict[str, bool] = {}
    for filename, expected_hash in expected.items():
        path = dest_dir / filename
        if not path.exists():
            results[filename] = False
            continue
        actual = _sha256(path)
        ok = actual == expected_hash
        results[filename] = ok
        status = "✓" if ok else "✗ MISMATCH"
        print(f"  {status}  {filename}")
    return results


def download_all(dest_dir: Path = RAW_DIR, force: bool = False) -> dict[str, Path]:
    print(f"\nDownloading OpenPlay {RELEASE_TAG} → {dest_dir}")
    paths: dict[str, Path] = {}
    for filename in ASSETS:
        paths[filename] = download_asset(filename, dest_dir, force=force)
    print("\nVerifying checksums...")
    results = verify_checksums(dest_dir)
    if not all(results.values()):
        failed = [f for f, ok in results.items() if not ok]
        raise RuntimeError(f"Checksum failures: {failed}")
    print("All checksums verified.")
    return paths
