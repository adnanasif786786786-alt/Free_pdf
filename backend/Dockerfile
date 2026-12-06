# FREE PDF API + worker image (same image, different command).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TEMP_ROOT=/data/jobs

# PDF engines. Each phase adds the system packages its tools need.
RUN apt-get update && apt-get install -y --no-install-recommends \
      ghostscript qpdf poppler-utils ocrmypdf \
      tesseract-ocr tesseract-ocr-eng tesseract-ocr-urd tesseract-ocr-ara tesseract-ocr-hin \
      tesseract-ocr-fra tesseract-ocr-deu tesseract-ocr-spa tesseract-ocr-por tesseract-ocr-ita \
      tesseract-ocr-rus tesseract-ocr-tur tesseract-ocr-chi-sim tesseract-ocr-jpn tesseract-ocr-kor \
      libreoffice-writer libreoffice-calc libreoffice-impress libreoffice-draw \
      fonts-dejavu fonts-liberation fonts-noto-core fonts-noto-cjk \
      espeak-ng ffmpeg \
 && rm -rf /var/lib/apt/lists/*
# fonts-noto-core includes Noto Nastaliq Urdu and Noto Naskh Arabic (translated PDFs).
# espeak-ng: basic voices for PDF to Audio (~100 languages, incl. Urdu). For natural voices,
# install Piper and mount voice models: see docs/DEPLOYMENT.md ("Speech voices").

RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --home-dir /home/app --create-home app \
 && mkdir -p /data/jobs && chown app:app /data/jobs

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt \
 && PLAYWRIGHT_BROWSERS_PATH=/opt/playwright playwright install --with-deps chromium
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/playwright
COPY app ./app

USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4).status == 200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--no-access-log"]
