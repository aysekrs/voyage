#!/bin/sh
# 8. hafta: backend konteyneri açılışı. Önce veritabanını hazırla, sonra sunucuyu başlat.
set -e
python kurulum.py
# Render gibi platformlar dinlenecek portu PORT ile verir; yoksa 8000 (docker compose)
exec uvicorn main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers "${WEB_WORKERS:-2}"
