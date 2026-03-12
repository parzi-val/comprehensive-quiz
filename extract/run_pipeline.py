"""
run_pipeline.py
---------------
Wave-based orchestrator: processes batches in groups of 5 concurrently,
waits for the rate-limit window to reset between waves, then continues.

Rate limit: 15 RPM → run 5 in parallel, wait ~62s between waves.

Usage:
    python extract/run_pipeline.py                  # all batches
    python extract/run_pipeline.py --start 2        # resume from batch 2
    python extract/run_pipeline.py --batches 2 3 4  # specific batches only
    python extract/run_pipeline.py --no-resume      # re-process done batches

Output:
    extract/output/batch_NNN.json       (one per batch, written as each completes)
    extract/output/questions_all.json
    extract/output/flagged_review.json  (has_formula OR needs_manual_diagram OR is_incomplete)
    extract/output/pipeline_log.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent))
from extract_batch import API_KEYS, extract_batch, save_batch_output

# ── Paths ──────────────────────────────────────────────────────────────────────

ROOT       = Path(__file__).parent.parent
BATCHES_DIR = ROOT / "extract" / "batches"
OUTPUT_DIR  = ROOT / "extract" / "output"

# ── Rate-limit config ──────────────────────────────────────────────────────────

WAVE_SIZE       = 5   # batches per wave (parallel)
WAVE_COOLDOWN_S = 62  # seconds to wait between waves (clears the 1-min RPM window)

# Always use the same key
API_KEY = API_KEYS[0]


# ── Helpers ────────────────────────────────────────────────────────────────────

def load_manifest() -> list[dict]:
    path = BATCHES_DIR / "manifest.json"
    if not path.exists():
        print("[ERROR] manifest.json not found — run split_pdf.py first.", file=sys.stderr)
        sys.exit(1)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def already_done(batch_id: int) -> bool:
    return (OUTPUT_DIR / f"batch_{batch_id:03d}.json").exists()


def process_batch(batch_id: int) -> dict:
    """Worker: extract one batch and return a status dict."""
    start = time.time()
    status = {
        "batch_id": batch_id,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "success": False,
        "question_count": 0,
        "error": None,
        "elapsed_s": 0,
    }
    try:
        questions = extract_batch(batch_id, API_KEY)
        save_batch_output(batch_id, questions)
        status["success"] = True
        status["question_count"] = len(questions)
    except Exception as exc:
        status["error"] = str(exc)
        print(f"  [FAIL] Batch {batch_id:03d}: {exc}", file=sys.stderr)
    finally:
        status["elapsed_s"] = round(time.time() - start, 1)
    return status


# ── Merge ──────────────────────────────────────────────────────────────────────

def merge_outputs(manifest: list[dict]) -> tuple[list[dict], list[dict]]:
    """
    Read all batch_NNN.json files in order, assign sequential IDs to complete
    questions, return (all_questions, flagged_questions).

    Flagged = needs_manual_diagram OR has_formula OR is_incomplete.
    """
    all_questions: list[dict] = []
    flagged:       list[dict] = []
    global_id = 1

    for entry in sorted(manifest, key=lambda e: e["batch_id"]):
        batch_id = entry["batch_id"]
        out_path = OUTPUT_DIR / f"batch_{batch_id:03d}.json"
        if not out_path.exists():
            print(f"  [WARN] Missing output for batch {batch_id:03d}, skipping in merge.")
            continue
        with open(out_path, encoding="utf-8") as f:
            questions = json.load(f)
        for q in questions:
            if q.get("is_incomplete"):
                q["id"] = None
            else:
                q["id"] = global_id
                global_id += 1
            all_questions.append(q)
            if q.get("needs_manual_diagram") or q.get("has_formula") or q.get("is_incomplete"):
                flagged.append(q)

    return all_questions, flagged


# ── Main ───────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Wave-based quiz extraction pipeline.")
    parser.add_argument("--start",     type=int,       default=1,    help="Start from batch N")
    parser.add_argument("--batches",   type=int, nargs="*", default=None, help="Only these batch IDs")
    parser.add_argument("--no-resume", action="store_true",           help="Re-process done batches")
    args = parser.parse_args()

    manifest     = load_manifest()
    total_batches = len(manifest)

    # Which batches to process
    if args.batches:
        batch_ids = sorted(args.batches)
    else:
        batch_ids = [e["batch_id"] for e in manifest if e["batch_id"] >= args.start]

    if not args.no_resume:
        skipped   = [b for b in batch_ids if already_done(b)]
        batch_ids = [b for b in batch_ids if not already_done(b)]
        if skipped:
            print(f"[INFO] Skipping {len(skipped)} already-done batch(es): {skipped[:10]}{'…' if len(skipped)>10 else ''}")

    if not batch_ids:
        print("[INFO] Nothing to process — running merge only.")
    else:
        total_waves = (len(batch_ids) + WAVE_SIZE - 1) // WAVE_SIZE
        print(f"[INFO] {len(batch_ids)} batch(es) · {total_waves} wave(s) of {WAVE_SIZE} · key …{API_KEY[-6:]}")
        print()

        pipeline_log: list[dict] = []
        completed = failed = 0

        for wave_num, wave_start_idx in enumerate(range(0, len(batch_ids), WAVE_SIZE), 1):
            wave = batch_ids[wave_start_idx : wave_start_idx + WAVE_SIZE]
            wave_t0 = time.time()

            print(f"── Wave {wave_num}/{total_waves}  batches {wave} ──")

            with ThreadPoolExecutor(max_workers=len(wave)) as executor:
                futures = {executor.submit(process_batch, b): b for b in wave}
                for future in as_completed(futures):
                    status = future.result()
                    pipeline_log.append(status)
                    if status["success"]:
                        completed += 1
                        print(f"  [✓] Batch {status['batch_id']:03d} — "
                              f"{status['question_count']} questions in {status['elapsed_s']}s")
                    else:
                        failed += 1

            # Save log incrementally
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            (OUTPUT_DIR / "pipeline_log.json").write_text(
                json.dumps(pipeline_log, indent=2), encoding="utf-8"
            )

            # Cool down between waves (not after the last one)
            if wave_start_idx + WAVE_SIZE < len(batch_ids):
                elapsed = time.time() - wave_t0
                wait    = max(0.0, WAVE_COOLDOWN_S - elapsed)
                if wait > 0:
                    print(f"  ⏳ Wave done in {elapsed:.0f}s. Waiting {wait:.0f}s for rate limit…\n")
                    time.sleep(wait)
                else:
                    print(f"  ✓ Wave took {elapsed:.0f}s (>{WAVE_COOLDOWN_S}s) — no extra wait needed.\n")

        print(f"\n[DONE] {completed}/{len(batch_ids)} succeeded, {failed} failed.")

    # ── Merge ──────────────────────────────────────────────────────────────────
    print("\n[INFO] Merging outputs…")
    all_questions, flagged = merge_outputs(manifest)

    all_path     = OUTPUT_DIR / "questions_all.json"
    flagged_path = OUTPUT_DIR / "flagged_review.json"

    all_path.write_text(json.dumps(all_questions, indent=2, ensure_ascii=False), encoding="utf-8")
    flagged_path.write_text(json.dumps(flagged, indent=2, ensure_ascii=False), encoding="utf-8")

    n_formula    = sum(1 for q in all_questions if q.get("has_formula"))
    n_diagram    = sum(1 for q in all_questions if q.get("needs_manual_diagram"))
    n_incomplete = sum(1 for q in all_questions if q.get("is_incomplete"))
    n_complete   = sum(1 for q in all_questions if not q.get("is_incomplete"))

    print(f"\n{'='*58}")
    print(f"  Total questions    : {len(all_questions)}")
    print(f"  Complete (with ID) : {n_complete}")
    print(f"  Has formula        : {n_formula}  ← manual pass needed")
    print(f"  Manual diagram     : {n_diagram}  ← manual pass needed")
    print(f"  Incomplete (split) : {n_incomplete}")
    print(f"  Flagged total      : {len(flagged)}")
    print(f"{'='*58}")
    print(f"  Output  : {all_path}")
    print(f"  Flagged : {flagged_path}")


if __name__ == "__main__":
    main()
