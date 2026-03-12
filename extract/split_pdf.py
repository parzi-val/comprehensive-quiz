"""
split_pdf.py
------------
Splits questions.pdf into 10-page batch PDFs and writes a manifest JSON.

Usage:
    python extract/split_pdf.py

Output:
    extract/batches/batch_001.pdf … batch_041.pdf
    extract/batches/manifest.json
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import fitz  # PyMuPDF


# ── Configuration ──────────────────────────────────────────────────────────────

ROOT = Path(__file__).parent.parent          # d:\devs\comp-quiz
PDF_PATH = ROOT / "questions.pdf"
BATCHES_DIR = ROOT / "extract" / "batches"
PAGES_PER_BATCH = 10


def split_pdf() -> list[dict]:
    """Split PDF into batches and return manifest entries."""
    if not PDF_PATH.exists():
        print(f"[ERROR] PDF not found: {PDF_PATH}", file=sys.stderr)
        sys.exit(1)

    BATCHES_DIR.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(str(PDF_PATH))
    total_pages = len(doc)
    total_batches = math.ceil(total_pages / PAGES_PER_BATCH)

    print(f"[INFO] Total pages : {total_pages}")
    print(f"[INFO] Pages/batch : {PAGES_PER_BATCH}")
    print(f"[INFO] Total batches: {total_batches}")

    manifest = []

    for batch_num in range(1, total_batches + 1):
        start_page = (batch_num - 1) * PAGES_PER_BATCH          # 0-indexed
        end_page = min(start_page + PAGES_PER_BATCH, total_pages)  # exclusive

        batch_doc = fitz.open()  # blank PDF
        batch_doc.insert_pdf(doc, from_page=start_page, to_page=end_page - 1)

        batch_filename = f"batch_{batch_num:03d}.pdf"
        batch_path = BATCHES_DIR / batch_filename
        batch_doc.save(str(batch_path))
        batch_doc.close()

        entry = {
            "batch_id": batch_num,
            "start_page": start_page + 1,   # 1-indexed for human readability
            "end_page": end_page,            # inclusive
            "page_count": end_page - start_page,
            "path": str(batch_path),
        }
        manifest.append(entry)
        print(f"  [{batch_num:3d}/{total_batches}] pages {start_page+1}–{end_page}  →  {batch_filename}")

    doc.close()

    manifest_path = BATCHES_DIR / "manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"\n[OK] Manifest written: {manifest_path}")
    return manifest


if __name__ == "__main__":
    split_pdf()
