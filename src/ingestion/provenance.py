"""
Provenance logging for every data-source acquisition (PRD §4.5).
Call record_acquisition() after each raw download; never overwrite raw files.
"""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

PROVENANCE_LOG = Path("reports/data_quality/provenance_log.csv")

PROVENANCE_FIELDS = [
    "source_name",
    "source_url",
    "provider_model_version",
    "download_date_utc",
    "competition",
    "season",
    "original_filename",
    "endpoint",
    "extraction_parameters",
    "record_count",
    "checksum_sha256",
    "licence_reference",
    "extraction_status",   # ok | partial | failed
    "notes",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def record_acquisition(
    *,
    source_name: str,
    source_url: str,
    provider_model_version: str = "",
    competition: str = "",
    season: str = "",
    original_filename: str = "",
    endpoint: str = "",
    extraction_parameters: dict | None = None,
    record_count: int | None = None,
    raw_file: Path | None = None,
    licence_reference: str = "",
    extraction_status: str = "ok",
    notes: str = "",
) -> None:
    PROVENANCE_LOG.parent.mkdir(parents=True, exist_ok=True)
    write_header = not PROVENANCE_LOG.exists()
    checksum = sha256_file(raw_file) if raw_file and raw_file.exists() else ""
    row = {
        "source_name": source_name,
        "source_url": source_url,
        "provider_model_version": provider_model_version,
        "download_date_utc": datetime.now(timezone.utc).isoformat(),
        "competition": competition,
        "season": season,
        "original_filename": original_filename,
        "endpoint": endpoint,
        "extraction_parameters": json.dumps(extraction_parameters or {}),
        "record_count": record_count if record_count is not None else "",
        "checksum_sha256": checksum,
        "licence_reference": licence_reference,
        "extraction_status": extraction_status,
        "notes": notes,
    }
    with open(PROVENANCE_LOG, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=PROVENANCE_FIELDS)
        if write_header:
            writer.writeheader()
        writer.writerow(row)
