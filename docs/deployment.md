# ResumeIQ — Deployment & Containerization Guide

## Quick Start with Docker Compose
Works out of the box in **deterministic local-only mode** without `GEMINI_API_KEY`:
```bash
cp .env.example .env   # Optional: add GEMINI_API_KEY for live Gemini mode
docker compose up --build
```
- **Frontend UI:** `http://localhost:3000` (proxies `/api` and `/health` to `backend:8000`)
- **Backend API Docs:** `http://localhost:8000/docs`
- **Health Check:** `http://localhost:8000/health`

### Common Docker Commands
```bash
docker compose ps                     # Check health/status
docker compose logs -f backend        # Follow backend logs
docker compose down                   # Stop services (preserves DB volume)
docker compose down -v                # Stop services AND delete resumeiq_data volume
```

## Local Installation (Without Docker)

### Windows PowerShell
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Linux / macOS
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Tests, Offline Evaluations & Demo Cleanup
```bash
pytest tests/
python evaluation/validate_dataset.py
python -m evaluation.run_benchmark --split held_out --smoke-test --repeats 1
python -m evaluation.evaluate_retrieval
python -m evaluation.evaluate_graph_phase06
# Delete stored demo project via API:
curl -X DELETE http://127.0.0.1:8000/api/v1/projects/<PROJECT_ID>
```

## Optional Embedding Models & Offline Limitations
- `sentence-transformers` (`all-MiniLM-L6-v2`) downloads model weights (~90 MB) on first use if online.
- In air-gapped/offline environments, ResumeIQ automatically falls back to `deterministic_hashed_ngram` embeddings (`app/rag/embeddings.py`) and `lexical_token_overlap_fallback` JD matching (`app/nlp/semantic_matcher.py`), reporting the active backend explicitly.

## Public Multi-User Deployment Checklist
Before exposing ResumeIQ publicly:
1. Add authentication/authorization (JWT or OAuth) replacing caller-supplied `user_id`.
2. Migrate from SQLite to managed PostgreSQL via `DATABASE_URL` and persistent object/vector storage.
3. Add HTTPS/TLS termination, per-user rate limiting, and API quota caps.
4. Enforce malware scanning and resource limits on document parsing containers.
5. Configure retention/TTL policies for uploaded resumes and redacted artifacts.
