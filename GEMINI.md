# Project: ResumeIQ — Core Rules & Guardrails

## Core Product Philosophy (STRICT GUARDRAILS)
1. **Audit, Never Fabricate:** Never write prompts or logic that invent metrics, percentages, latencies, tools, or experiences not present in the source resume.
2. **Bracketed Placeholders Only:** Whenever a resume bullet needs quantification or missing technical depth, suggested rewrites MUST use descriptive square-bracket placeholders (e.g., `[reduced latency by X%]`, `[dataset of N records]`) paired with a clarifying question.
3. **Deterministic First, LLM Second:** At least 65% of the resume score must be calculated deterministically in Python (NLP rules, regex, grammar, semantic embeddings). Use the LLM strictly for structured rubric evaluation (`temperature=0.0`) and critique generation.
4. **Local PII Redaction:** Personal Identifiable Information (phone, email, physical address, URLs) must be scrubbed locally before any text is passed to an external LLM API.

## Auditor & Scoring Module Constraints
1. Never allow an LLM prompt to directly output a raw 0-100 score. The LLM may only output structured boolean rubric fields (`True`/`False`) and categorized critiques, which Python sums mathematically.
2. Always keep `temperature=0.0` on all Gemini API calls inside `app/auditor/`.
3. Every rewrite suggestion returned by `llm_reviewer.py` MUST pass through `hallucination_guard.py` before being returned to the API or UI.
