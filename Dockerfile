FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DATABASE_URL=sqlite:////app/data/resumeiq.db \
    RAG_STORAGE_DIR=/app/data/rag_index

WORKDIR /app

# Create non-root user and persistent data directory
RUN groupadd -r appuser && useradd -r -g appuser -d /app appuser \
    && mkdir -p /app/data/rag_index \
    && chown -R appuser:appuser /app

# Install Python dependencies first for layer caching
COPY requirements.txt ./
RUN pip install --upgrade pip \
    && pip install -r requirements.txt

# Copy application source and fictional demo examples
COPY app/ ./app/
COPY examples/ ./examples/
COPY streamlit_app.py ./streamlit_app.py
COPY pyproject.toml ./pyproject.toml

RUN chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
