"""
schema.py
---------
Defines the per-question output schema for the PDF quiz extraction pipeline.

Every extracted question will be validated against QuizQuestion before it is
written to disk.  The schema is also passed to Gemini as response_schema so
the model returns machine-readable JSON directly.
"""

from __future__ import annotations
from typing import Optional
import typing_extensions as te


class Options(te.TypedDict):
    A: str
    B: str
    C: str
    D: str


class QuizQuestion(te.TypedDict):
    """A single multiple-choice question extracted from the PDF."""

    # ── Identity ─────────────────────────────────────────────────────────────
    batch_id: int
    """Which 10-page batch this question came from (1-based)."""

    index_in_batch: int
    """1-based position of this question within its batch."""

    # ── Question body ─────────────────────────────────────────────────────────
    question_text: str
    """Full question text.  Plain text; inline code/formulae may use backticks."""

    options: Options
    """The four answer options A–D."""

    correct_answer: str
    """
    The highlighted / correct answer letter: "A", "B", "C", or "D".
    If the highlighting cannot be determined, use "UNKNOWN".
    """

    # ── Diagram handling ──────────────────────────────────────────────────────
    has_diagram: bool
    """True if the question contains an embedded diagram or image."""

    diagram_reproducible: Optional[bool]
    """
    True  → diagram can be faithfully reproduced as Markdown/Mermaid.
    False → diagram is a photograph / complex circuit / scanned art that
            cannot be reproduced in text (flag for manual handling).
    None  → not applicable (has_diagram is False).
    """

    diagram_type: Optional[str]
    """
    One of: "mermaid" | "ascii" | "markdown_table" | null.
    Populated only when diagram_reproducible is True.
    """

    diagram_markdown: Optional[str]
    """
    The full Markdown/Mermaid source that reproduces the diagram.
    Populated only when diagram_reproducible is True.
    """

    needs_manual_diagram: bool
    """
    True when has_diagram=True AND diagram_reproducible=False.
    Convenience flag so the merge step can easily filter flagged questions.
    """

    has_formula: bool
    """
    True if the question contains mathematical or logical formulas, boolean
    expressions, set notation, complexity notation (Big-O/Θ/Ω), or any
    symbolic notation where negation bars, subscripts, or special operators
    are present.  These need a manual correctness pass because the model may
    mis-read overlines (negation), subscripts, or unicode symbols.
    """

    # ── Boundary / completeness ───────────────────────────────────────────────
    is_incomplete: bool
    """
    True when this question appears to be cut off at a page boundary and is
    therefore split across two batches.

    Specifically, set this to True when:
    • The question appears at the VERY START of page 1 of this batch but
      clearly begins mid-sentence / mid-diagram (the previous batch ended
      in the middle of this question).  Mark incomplete_position = "ends_here".
    • The question appears at the VERY END of the last page of this batch
      but is clearly not finished (the answer options or question text are
      cut off).  Mark incomplete_position = "starts_here".

    Incomplete questions should still be written to the output so a human can
    merge the two halves later.  All other fields should be filled in as far
    as possible.
    """

    incomplete_position: Optional[str]
    """
    "starts_here" → the question starts on the last page of this batch but
                    continues into the next batch.
    "ends_here"   → the question started in the previous batch and ends on
                    the first page of this batch.
    None          → question is complete.
    """

    # ── Misc ──────────────────────────────────────────────────────────────────
    notes: Optional[str]
    """Any ambiguities, OCR artefacts, or parser notes worth recording."""
