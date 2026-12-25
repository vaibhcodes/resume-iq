"""
Deterministic Python SVG architecture diagram generator for ResumeIQ (Phase 19).
Generates 6 clean, editable vector SVGs strictly representing actual runtime code.
Palette: Navy #0F172A, Blue #2563EB, Teal #0F766E, Amber #B45309, Bg #FFFFFF.
"""
from html import escape
from pathlib import Path
from typing import List, Tuple

OUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "assets" / "architecture"
NAVY = "#0F172A"
BLUE = "#2563EB"
TEAL = "#0F766E"
AMBER = "#B45309"
SLATE = "#475569"
BORDER = "#CBD5E1"
BG = "#FFFFFF"


def _box(x: int, y: int, w: int, h: int, title: str, subtitle: str = "", stroke: str = NAVY, fill: str = "#F8FAFC") -> str:
    cy = y + (h / 2 - 4 if subtitle else h / 2 + 4)
    sub = f'<text x="{x + w/2}" y="{y + h/2 + 12}" text-anchor="middle" font-size="10.5" fill="{SLATE}">{escape(subtitle)}</text>' if subtitle else ""
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>'
        f'<text x="{x + w/2}" y="{cy}" text-anchor="middle" font-size="12" font-weight="600" fill="{NAVY}">{escape(title)}</text>'
        f'{sub}'
    )


def _arrow(x1: int, y1: int, x2: int, y2: int, color: str = SLATE, dashed: bool = False, label: str = "") -> str:
    dash = ' stroke-dasharray="5,4"' if dashed else ""
    lbl = ""
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2 - 6
        lbl = f'<text x="{mx}" y="{my}" text-anchor="middle" font-size="9.5" fill="{SLATE}">{escape(label)}</text>'
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1.6"{dash} marker-end="url(#arr)"/>{lbl}'


def _group(x: int, y: int, w: int, h: int, label: str, stroke: str = BORDER, fill: str = "none", dashed: bool = True) -> str:
    dash = ' stroke-dasharray="6,4"' if dashed else ""
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="1.2"{dash}/>'
        f'<text x="{x + 12}" y="{y + 18}" font-size="10" font-weight="700" fill="{stroke}">{escape(label)}</text>'
    )


def _wrap_svg(width: int, height: int, title: str, body: List[str]) -> str:
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" font-family="Inter, Segoe UI, Arial, sans-serif">',
        f'<rect width="{width}" height="{height}" fill="{BG}"/>',
        '<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
        f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{SLATE}"/></marker></defs>',
        f'<text x="{width/2}" y="28" text-anchor="middle" font-size="15.5" font-weight="700" fill="{NAVY}">{escape(title)}</text>',
        *body,
        "</svg>",
    ])


def _render_flow(stem: str, title: str, nodes: List[Tuple[str, str, str]], extra: List[str] = None) -> None:
    """Renders a clean left-to-right diagram with optional grouped annotation."""
    w = max(920, 60 + len(nodes) * 165)
    h = 250 if not extra else 300
    body: List[str] = list(extra or [])
    bw, bh = 140, 64
    gap = 25
    start_x = 30
    y = 95
    for i, (t, sub, color) in enumerate(nodes):
        x = start_x + i * (bw + gap)
        body.append(_box(x, y, bw, bh, t, sub, stroke=color))
        if i < len(nodes) - 1:
            body.append(_arrow(x + bw, y + bh // 2, x + bw + gap, y + bh // 2))
    (OUT_DIR / f"{stem}.svg").write_text(_wrap_svg(w, h, title, body), encoding="utf-8")


def generate_all() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. System Architecture
    b1 = [
        _group(20, 48, 725, 290, "LOCAL BOUNDARY (NO RAW PII LEAVES)", stroke=TEAL),
        _group(765, 118, 175, 115, "OPTIONAL EXTERNAL", stroke=AMBER),
        _box(38, 95, 120, 56, "User / Browser", "React or Streamlit", NAVY),
        _box(188, 95, 130, 56, "FastAPI Backend", "app/main.py", BLUE),
        _box(348, 68, 165, 52, "Ingestion & PII Scrub", "parser + pii_scrubber", TEAL),
        _box(348, 138, 165, 52, "NLP & Evidence RAG", "matcher + app/rag", TEAL),
        _box(348, 208, 165, 52, "6-Pillar Scoring", "calculator.py", BLUE),
        _box(548, 95, 175, 56, "Verification Guard", "hallucination_guard.py", TEAL),
        _box(548, 208, 175, 56, "SQLite & Export", "db + docx/html exporter", NAVY),
        _box(782, 150, 140, 58, "Gemini API", "temp=0.0 (optional)", AMBER, "#FFFBEB"),
        _arrow(158, 123, 188, 123),
        _arrow(318, 115, 348, 94),
        _arrow(318, 130, 348, 164),
        _arrow(318, 140, 348, 234),
        _arrow(513, 164, 548, 123),
        _arrow(513, 234, 548, 234),
        _arrow(723, 123, 782, 172, AMBER, dashed=True, label="scrubbed"),
        _arrow(782, 188, 723, 135, AMBER, dashed=True),
        _arrow(635, 151, 635, 208),
    ]
    (OUT_DIR / "system-architecture.svg").write_text(
        _wrap_svg(960, 360, "ResumeIQ — High-Level System Architecture (Actual Runtime)", b1),
        encoding="utf-8",
    )

    # 2. Resume Processing Pipeline
    _render_flow(
        "resume-processing",
        "Resume Processing Pipeline (app/ingestion/)",
        [
            ("PDF / DOCX / TXT", "Max 10 MB", NAVY),
            ("DocumentParser", "bbox & tables", BLUE),
            ("Normalizer", "NFKC + dedup", TEAL),
            ("PIIScrubber", "local masking", TEAL),
            ("Segmenter", "sections & bullets", BLUE),
            ("ParsedResume", "skills + numbers", NAVY),
        ],
    )

    # 3. Evidence-Grounded RAG Pipeline
    _render_flow(
        "rag-pipeline",
        "Evidence-Grounded Retrieval Pipeline (app/rag/)",
        [
            ("Resume & Docs", "permission gated", NAVY),
            ("EvidenceChunker", "PII scrub + IDs", TEAL),
            ("EmbeddingStore", "user_id isolated", BLUE),
            ("Hybrid / RRF", "exact+BM25+dense", TEAL),
            ("Context Budget", "dedup + top-K", BLUE),
            ("Grounded Review", "[EV_...] citations", NAVY),
        ],
    )

    # 4. LLM Validation & Corrective Workflow
    _render_flow(
        "verification-workflow",
        "LLM Validation & Bounded Corrective Workflow (app/workflow/state_machine.py)",
        [
            ("Scrubbed Input", "XML data tags", NAVY),
            ("LLM / Offline", "ExecutionMetadata", AMBER),
            ("Schema Check", "booleans only", BLUE),
            ("Claim Guard", "nums/tools/claims", TEAL),
            ("Bounded Retry", "max_retries=1", AMBER),
            ("Final / Review", "review_required", NAVY),
        ],
    )

    # 5. Explainable Scoring Engine
    b5 = [
        _group(25, 58, 520, 215, "DETERMINISTIC PILLARS (75% GENERAL / 80% JD_MATCH)", stroke=TEAL),
        _group(565, 58, 175, 215, "XYZ PILLAR (25% / 20%)", stroke=AMBER),
        _box(42, 92, 150, 52, "P1: Parseability", "15 pts (both)", TEAL),
        _box(208, 92, 150, 52, "P3: Content/Impact", "25 GEN / 15 JD", TEAL),
        _box(374, 92, 150, 52, "P4: Skill Alignment", "15 GEN / 30 JD", TEAL),
        _box(118, 172, 160, 52, "P5: Grammar", "10 pts (both)", TEAL),
        _box(298, 172, 160, 52, "P6: Presentation", "10 pts (deduped)", TEAL),
        _box(582, 130, 140, 58, "P2: XYZ Depth", "25 GEN / 20 JD", AMBER, "#FFFBEB"),
        _box(770, 124, 150, 70, "Canonical Score", "0–100 + Ledger", NAVY, "#EFF6FF"),
        _arrow(545, 160, 770, 160, TEAL),
        _arrow(722, 160, 770, 160, AMBER),
    ]
    (OUT_DIR / "scoring-engine.svg").write_text(
        _wrap_svg(945, 295, "Canonical 6-Pillar Explainable Scoring Engine (app/scoring/calculator.py)", b5),
        encoding="utf-8",
    )

    # 6. Experimental Evaluation Framework
    _render_flow(
        "evaluation-framework",
        "Offline Experimental Evaluation Framework (evaluation/ & results/)",
        [
            ("Datasets v1/v2", "family-isolated", NAVY),
            ("Validate Split", "zero leakage", TEAL),
            ("Configs A–G", "explicit status", BLUE),
            ("Ablations", "guard/rag/graph", TEAL),
            ("Metrics & CIs", "Wilson 95% / P95", BLUE),
            ("PNG/SVG Charts", "no fake live LLM", NAVY),
        ],
    )
    print(f"Generated 6 architecture SVGs in {OUT_DIR}")


if __name__ == "__main__":
    generate_all()
