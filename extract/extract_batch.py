"""
extract_batch.py
----------------
Sends one batch PDF to Gemini and returns a structured list of QuizQuestion objects.

Usage (standalone, for validation):
    python extract/extract_batch.py --batch 1

The script:
1. Loads the batch PDF from extract/batches/batch_NNN.pdf
2. Uploads it via the Gemini Files API
3. Sends a carefully structured prompt requesting JSON output
4. Validates and saves result to extract/output/batch_NNN.json

The API key is selected based on the batch number (round-robin across 5 keys)
unless --api-key is passed explicitly.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import google.generativeai as genai
from dotenv import load_dotenv

# ── Paths ──────────────────────────────────────────────────────────────────────

ROOT = Path(__file__).parent.parent
BATCHES_DIR = ROOT / "extract" / "batches"
OUTPUT_DIR = ROOT / "extract" / "output"

# ── API keys ───────────────────────────────────────────────────────────────────

load_dotenv(ROOT / ".env")

API_KEYS: list[str] = [
    os.environ[f"API_KEY_{i:02d}"]
    for i in range(1, 6)
    if f"API_KEY_{i:02d}" in os.environ
]

if not API_KEYS:
    print("[ERROR] No API keys found in .env (expected API_KEY_01 … API_KEY_05)", file=sys.stderr)
    sys.exit(1)

# ── Model ──────────────────────────────────────────────────────────────────────

MODEL_NAME = "gemini-3.1-flash-lite-preview"

MAX_RETRIES = 5
RETRY_DELAY_S = 30   # base delay; actual wait = RETRY_DELAY_S * 2^(attempt-1)
QUOTA_WAIT_S = 65    # wait this long on 429 / RESOURCE_EXHAUSTED (clears 1-min window)

# ── Response schema ────────────────────────────────────────────────────────────
# Using genai.protos to define the schema so Gemini grammar-constrains its output
# token-by-token — this completely prevents truncated or malformed JSON.

def _build_response_schema() -> genai.protos.Schema:
    """Return a JSON-Schema-style protos.Schema for list[QuizQuestion]."""
    p = genai.protos

    options_schema = p.Schema(
        type=p.Type.OBJECT,
        properties={
            "A": p.Schema(type=p.Type.STRING),
            "B": p.Schema(type=p.Type.STRING),
            "C": p.Schema(type=p.Type.STRING),
            "D": p.Schema(type=p.Type.STRING),
        },
        required=["A", "B", "C", "D"],
    )

    question_schema = p.Schema(
        type=p.Type.OBJECT,
        properties={
            "batch_id":             p.Schema(type=p.Type.INTEGER),
            "index_in_batch":       p.Schema(type=p.Type.INTEGER),
            "question_text":        p.Schema(type=p.Type.STRING),
            "options":              options_schema,
            "correct_answer":       p.Schema(type=p.Type.STRING, enum=["A", "B", "C", "D", "UNKNOWN"]),
            "has_diagram":          p.Schema(type=p.Type.BOOLEAN),
            "diagram_reproducible": p.Schema(type=p.Type.BOOLEAN, nullable=True),
            "diagram_type":         p.Schema(type=p.Type.STRING,  nullable=True,
                                             enum=["mermaid", "ascii", "markdown_table"]),
            "diagram_markdown":     p.Schema(type=p.Type.STRING,  nullable=True),
            "needs_manual_diagram": p.Schema(type=p.Type.BOOLEAN),
            "has_formula":          p.Schema(type=p.Type.BOOLEAN),
            "is_incomplete":        p.Schema(type=p.Type.BOOLEAN),
            "incomplete_position":  p.Schema(type=p.Type.STRING,  nullable=True,
                                             enum=["starts_here", "ends_here"]),
            "notes":                p.Schema(type=p.Type.STRING,  nullable=True),
        },
        required=[
            "batch_id", "index_in_batch", "question_text", "options",
            "correct_answer", "has_diagram", "needs_manual_diagram",
            "has_formula", "is_incomplete",
        ],
    )

    return p.Schema(
        type=p.Type.ARRAY,
        items=question_schema,
    )


RESPONSE_SCHEMA = _build_response_schema()

# ── Prompt ─────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are a precise document parser specialising in multiple-choice examination papers.

You will receive a PDF containing EXACTLY one batch of pages from a larger exam paper.
The PDF is formatted as a two-column table:
- Column A: The question text (may include diagrams, figures, or code)
- Column B: Four answer options labelled A, B, C, D — one of which is highlighted/bold/underlined as the correct answer

Your task is to extract EVERY question on these pages and return a JSON array.

=== OUTPUT SCHEMA (one object per question) ===

{
  "batch_id": <integer, provided below>,
  "index_in_batch": <1-based integer position of this question within this batch>,
  "question_text": <string, full question text; use backticks for inline code/formulae>,
  "options": {
    "A": <string>,
    "B": <string>,
    "C": <string>,
    "D": <string>
  },
  "correct_answer": <"A" | "B" | "C" | "D" | "UNKNOWN">,
  "has_diagram": <boolean>,
  "diagram_reproducible": <true | false | null>,
  "diagram_type": <"mermaid" | "ascii" | "markdown_table" | null>,
  "diagram_markdown": <string with full mermaid/ascii/markdown source, or null>,
  "needs_manual_diagram": <boolean>,
  "is_incomplete": <boolean>,
  "incomplete_position": <"starts_here" | "ends_here" | null>,
  "notes": <string or null>
}

=== RULES ===

CORRECT ANSWER:
- The highlighted / bold / underlined option in Column B is the correct answer.
- Set correct_answer to its letter ("A", "B", "C", or "D").
- If you genuinely cannot determine the highlight, set correct_answer = "UNKNOWN" and explain in notes.

DIAGRAMS:
- has_diagram = true if the question contains an image, figure, table, circuit, flowchart, UML, or any non-text visual element.
- diagram_reproducible = true if the diagram can be faithfully reproduced as:
    • A Mermaid diagram (flowcharts, sequence diagrams, state machines, class diagrams, ER diagrams, simple network topologies)
    • An ASCII art diagram
    • A Markdown table
  diagram_reproducible = false if the diagram is: a photograph, a complex electronic circuit, a waveform, scanned handwriting, or anything that requires pixel-perfect reproduction.
- If diagram_reproducible = true:  populate diagram_type and diagram_markdown.
- If diagram_reproducible = false: set needs_manual_diagram = true and leave diagram_markdown null.
- If has_diagram = false: set diagram_reproducible, diagram_type, diagram_markdown all to null, needs_manual_diagram = false.

INCOMPLETE QUESTIONS (split across page boundary):
- If a question appears at the VERY BEGINNING of page 1 of this batch and clearly starts mid-sentence or mid-option (the question began in the previous batch):
    → set is_incomplete = true, incomplete_position = "ends_here"
- If a question appears at the VERY END of the last page of this batch and is clearly not finished (options cut off, or question text is cut off):
    → set is_incomplete = true, incomplete_position = "starts_here"
- For all other questions: set is_incomplete = false, incomplete_position = null.
- IMPORTANT: Even for incomplete questions, fill in as much as you can.

FORMULAS:
- has_formula = true if the question or any of its options contains ANY of the following:
    • Boolean / propositional logic expressions (∧, ∨, ¬, →, ↔, overlines indicating negation)
    • Set theory notation (∪, ∩, ∈, ⊂, complement)
    • Mathematical formulas, equations, or inequalities
    • Complexity / asymptotic notation (O, Ω, Θ, o, ω)
    • Regular expression or formal language notation
    • Recurrence relations, summations, or subscripted variables
  These questions require a human correctness pass because negation overlines,
  subscripts, and special symbols are easily misread from scanned PDFs.
- has_formula = false for plain English questions with no symbolic notation.

NOTES:
- Use the notes field to record: OCR artefacts, ambiguous highlighting, multi-part questions, etc.
- If a question has sub-parts (i, ii, iii), treat the whole group as ONE question entry.

Return ONLY the JSON array with no preamble, no markdown fences, no explanation.
"""

# ── Core extraction function ───────────────────────────────────────────────────

def extract_batch(batch_id: int, api_key: str) -> list[dict]:
    """
    Upload batch PDF to Gemini and return a list of extracted QuizQuestion dicts.
    Retries up to MAX_RETRIES times on failure.
    """
    batch_path = BATCHES_DIR / f"batch_{batch_id:03d}.pdf"
    if not batch_path.exists():
        raise FileNotFoundError(f"Batch PDF not found: {batch_path}")

    genai.configure(api_key=api_key)

    # ── Upload PDF ─────────────────────────────────────────────────────────────
    print(f"  [batch {batch_id:03d}] Uploading PDF ({batch_path.stat().st_size // 1024} KB)…")
    uploaded_file = genai.upload_file(
        path=str(batch_path),
        mime_type="application/pdf",
        display_name=f"batch_{batch_id:03d}",
    )

    # Wait for file to become ACTIVE
    for _ in range(30):
        file_info = genai.get_file(uploaded_file.name)
        if file_info.state.name == "ACTIVE":
            break
        time.sleep(2)
    else:
        raise RuntimeError(f"[batch {batch_id:03d}] Uploaded file never became ACTIVE")

    # ── Prompt ─────────────────────────────────────────────────────────────────
    user_prompt = (
        f"BATCH ID: {batch_id}\n\n"
        f"Extract all questions from the attached PDF batch and return them as a JSON array "
        f"following the schema in your instructions.\n"
        f"Remember: batch_id for every question in this batch is {batch_id}."
    )

    # ── Generate ───────────────────────────────────────────────────────────────
    model = genai.GenerativeModel(
        model_name=MODEL_NAME,
        system_instruction=SYSTEM_PROMPT,
    )

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            print(f"  [batch {batch_id:03d}] Calling Gemini (attempt {attempt})…")
            response = model.generate_content(
                contents=[user_prompt, uploaded_file],
                generation_config=genai.GenerationConfig(
                    response_mime_type="application/json",
                    response_schema=RESPONSE_SCHEMA,
                    temperature=0,          # deterministic parsing
                    max_output_tokens=32768, # ~120 questions of headroom (some batches have 50+)
                ),
            )
            raw_json = response.text.strip()

            # Strip markdown fences if the model wraps them despite schema enforcement
            if raw_json.startswith("```"):
                raw_json = raw_json.split("\n", 1)[1]
                raw_json = raw_json.rsplit("```", 1)[0].strip()

            try:
                questions = json.loads(raw_json)
            except json.JSONDecodeError as json_err:
                # Dump raw response to disk for manual inspection
                debug_path = OUTPUT_DIR / f"batch_{batch_id:03d}_raw_debug.txt"
                OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
                debug_path.write_text(raw_json, encoding="utf-8")
                print(f"  [batch {batch_id:03d}] JSON parse error at char {json_err.pos}. Raw saved: {debug_path}")
                raise

            if not isinstance(questions, list):
                raise ValueError("Response is not a JSON array")

            print(f"  [batch {batch_id:03d}] ✓ {len(questions)} questions extracted")

            # Clean up uploaded file to avoid quota accumulation
            try:
                genai.delete_file(uploaded_file.name)
            except Exception:
                pass

            return questions

        except Exception as exc:
            err_str = str(exc).lower()
            is_quota = any(tok in err_str for tok in (
                "429", "resource_exhausted", "quota", "rate", "too many requests"
            ))
            wait = QUOTA_WAIT_S if is_quota else RETRY_DELAY_S * (2 ** (attempt - 1))
            print(f"  [batch {batch_id:03d}] Attempt {attempt} failed ({'quota' if is_quota else 'error'}): {exc}")
            if attempt < MAX_RETRIES:
                print(f"  [batch {batch_id:03d}] Waiting {wait}s before retry…")
                time.sleep(wait)
            else:
                raise

    return []  # unreachable, but satisfies type checker


def save_batch_output(batch_id: int, questions: list[dict]) -> Path:
    """Write questions to extract/output/batch_NNN.json and return the path."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUT_DIR / f"batch_{batch_id:03d}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(questions, f, indent=2, ensure_ascii=False)
    return out_path


# ── CLI entry point ────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Extract quiz questions from one batch PDF.")
    parser.add_argument("--batch", type=int, required=True, help="Batch number (1-based)")
    parser.add_argument("--api-key", type=str, default=None, help="Override API key")
    args = parser.parse_args()

    api_key = args.api_key or API_KEYS[0]
    print(f"[INFO] Batch {args.batch}, using key …{api_key[-6:]}")

    questions = extract_batch(args.batch, api_key)
    out_path = save_batch_output(args.batch, questions)
    print(f"[OK] Saved: {out_path}")


if __name__ == "__main__":
    main()
