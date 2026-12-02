FROM python:3.11-slim-bookworm

WORKDIR /app

# OS packages: Tesseract for OCR and libzbar for QR codes
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    libtesseract-dev \
    libzbar0 \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies exactly as locked. To change one, edit requirements.txt and
# regenerate requirements.lock (the command is at the top of requirements.txt).
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock

# Run as an ordinary user, not root
RUN useradd --create-home --uid 10001 etap
COPY --chown=etap:etap . .
USER etap

EXPOSE 5000
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
  CMD python -c "import os, urllib.request as u; u.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '5000') + '/health', timeout=4)" || exit 1
CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${PORT:-5000}"]
