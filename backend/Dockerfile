# VoyageAI backend (FastAPI) - production imajı
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Önce sadece bağımlılıklar: kod değişince bu katman yeniden kurulmaz
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Root olmayan kullanıcı
RUN useradd --create-home voyage && chmod +x docker-baslat.sh && chown -R voyage /app
USER voyage

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/docs', timeout=4)"

CMD ["./docker-baslat.sh"]
