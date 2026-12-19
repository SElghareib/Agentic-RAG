FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install the locked Python dependencies. The project uses psycopg2-binary,
# so PostgreSQL client headers and a system compiler are not required.
# The pinned dependencies provide wheels for the supported Linux/Python target.
COPY requirements.lock ./
RUN pip install --upgrade pip && \
    pip install --index-url https://pypi.org/simple \
    --extra-index-url https://download.pytorch.org/whl/cpu \
    -r requirements.lock

COPY . .

RUN useradd -m -u 1000 appuser \
    # Create the model-cache mount point in the image before Docker mounts the
    # named volume. Docker then copies this ownership into a new empty volume.
    && mkdir -p /data/uploads /home/appuser/.cache/huggingface \
    && chown -R appuser:appuser /app /data /home/appuser/.cache
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=5)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
