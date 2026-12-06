#!/bin/sh
# 8. hafta: backend konteyneri açılışı. Önce veritabanını hazırla, sonra sunucuyu başlat.
set -e
python kurulum.py
exec uvicorn main:app --host 0.0.0.0 --port 8000 --workers "${WEB_WORKERS:-2}"
