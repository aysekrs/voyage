"""9. hafta (Ayşe Kıraş, Nazlı'nın onayıyla masraf modülüne eklendi): fişten masraf okuma.

Kullanıcı fişin ya da faturanın fotoğrafını çeker; görüntü LLM'e (resim
okuyabilen, OpenAI uyumlu bir model; ör. Gemini) gönderilir ve açıklama,
toplam tutar, para birimi, kategori ve tarih çıkarılır. Sonuç VERİTABANINA
YAZILMAZ: yalnızca masraf formunu doldurur, kullanıcı kontrol edip kaydeder.

LLM'in cevabı burada kurallarla doğrulanır (fis_sonucunu_dogrula): tutar
pozitif ve makul mü, para birimi 3 harfli kod mu, kategori listede mi, tarih
gerçek bir tarih mi. Geçersiz alanlar boş bırakılır; uydurma değer forma girmez.

    POST /trips/{trip_id}/expenses/fis-oku   {"gorsel": "data:image/jpeg;base64,..."}
"""
from __future__ import annotations

import json
import logging
import os
import re
from datetime import date, timedelta

from fastapi import APIRouter, Cookie, HTTPException, Path, Request
from pydantic import BaseModel, Field

import ai_cikarim
from cekirdek import conn, current_user, enforce_rate_limit, seyahat_uyeligi

log = logging.getLogger(__name__)
router = APIRouter(tags=["Ortak masraf"])

# Frontend görüntüyü en fazla 1600 piksele küçültür (~300 KB); base64 ile bu sınır bol gelir
EN_BUYUK_GORSEL = 4_000_000
KATEGORILER = {"ulasim", "konaklama", "yemek", "aktivite", "alisveris", "diger"}
PARA_ESANLAMLI = {"TL": "TRY", "₺": "TRY", "YTL": "TRY", "€": "EUR", "EURO": "EUR",
                  "$": "USD", "£": "GBP", "CHF.": "CHF", "FR": "CHF", "KČ": "CZK"}

SISTEM_ISTEMI = """Sen bir harcama fişi okuyucususun. Görüntüdeki fişten ya da faturadan
şu bilgileri çıkar ve SADECE şu JSON'u döndür:
{"fis_mi": true, "aciklama": "işletme adı ya da kısa açıklama (en fazla 60 karakter)",
 "tutar": ödenen genel toplam (KDV dahil, sayı), "para_birimi": "ISO 4217 kodu (TRY, EUR, USD...)",
 "kategori": "ulasim | konaklama | yemek | aktivite | alisveris | diger",
 "tarih": "YYYY-MM-DD ya da null"}
Kurallar: Ara toplam değil, ödenen GENEL TOPLAM'ı al. Okuyamadığın alanı null yap,
tahmin etme. Görüntü bir fiş ya da fatura değilse {"fis_mi": false} döndür."""


class FisGirdisi(BaseModel):
    gorsel: str = Field(min_length=30, max_length=EN_BUYUK_GORSEL)


def fis_sonucunu_dogrula(veri: dict, bugun: date) -> dict:
    """LLM cevabını forma girebilecek alanlara çevirir; geçersiz alan None olur."""
    if not isinstance(veri, dict) or veri.get("fis_mi") is False:
        raise ValueError("Görüntüde bir fiş bulunamadı.")

    aciklama = " ".join(str(veri.get("aciklama") or "").split())[:200] or None

    tutar = veri.get("tutar")
    if isinstance(tutar, str):  # "1.234,50" / "1,234.50" / "123,5"
        t = re.sub(r"[^\d,.]", "", tutar)
        if "," in t and "." in t:
            t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
        else:
            t = t.replace(",", ".")
        try:
            tutar = float(t)
        except ValueError:
            tutar = None
    if not isinstance(tutar, (int, float)) or isinstance(tutar, bool) or not (0 < tutar <= 10_000_000):
        tutar = None
    else:
        tutar = round(float(tutar), 2)

    para = str(veri.get("para_birimi") or "").strip().upper()
    para = PARA_ESANLAMLI.get(para, para)
    if not (len(para) == 3 and para.isalpha()):
        para = None

    kategori = str(veri.get("kategori") or "").strip().lower()
    if kategori not in KATEGORILER:
        kategori = "diger"

    tarih = None
    try:
        d = date.fromisoformat(str(veri.get("tarih") or "")[:10])
        # Gelecekteki ya da çok eski bir tarih büyük ihtimalle yanlış okunmuştur
        if bugun - timedelta(days=730) <= d <= bugun + timedelta(days=1):
            tarih = d.isoformat()
    except ValueError:
        pass

    if tutar is None and aciklama is None:
        raise ValueError("Fiş okunamadı; daha net bir fotoğraf dene.")
    return {"description": aciklama, "amount": tutar, "currency": para,
            "category": kategori, "expense_date": tarih}


def llm_ile_oku(gorsel: str, zaman_asimi: float = 30) -> dict:
    """Görüntüyü OpenAI uyumlu /chat/completions'a gönderir; JSON sözlük döner."""
    import httpx

    url = os.getenv("LLM_BASE_URL", "").rstrip("/") + "/chat/completions"
    basliklar = {"Authorization": f"Bearer {os.getenv('LLM_API_KEY')}"}
    son_hata = "Hiçbir model cevap vermedi."
    for model in ai_cikarim.llm_modelleri():
        govde = {
            "model": model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SISTEM_ISTEMI},
                {"role": "user", "content": [
                    {"type": "text", "text": "Bu fişi oku."},
                    {"type": "image_url", "image_url": {"url": gorsel}},
                ]},
            ],
        }
        try:
            cevap = httpx.post(url, json=govde, timeout=zaman_asimi, headers=basliklar)
            if cevap.status_code == 400:  # response_format'ı tanımayan model
                govde.pop("response_format")
                cevap = httpx.post(url, json=govde, timeout=zaman_asimi, headers=basliklar)
        except Exception as e:
            son_hata = f"{model}: {type(e).__name__}"
            continue
        if cevap.status_code >= 400:
            son_hata = f"{model}: HTTP {cevap.status_code}"
            if cevap.status_code in (401, 403):
                break  # anahtar yanlış: diğer modeller de aynı cevabı verir
            continue
        try:
            icerik = cevap.json()["choices"][0]["message"]["content"] or ""
            return json.loads(re.search(r"\{.*\}", icerik, re.S).group(0))
        except Exception as e:
            son_hata = f"{model}: beklenmeyen cevap ({type(e).__name__})"
    raise RuntimeError(son_hata)


@router.post("/trips/{trip_id}/expenses/fis-oku")
def fis_oku(
    data: FisGirdisi,
    request: Request,
    trip_id: int = Path(gt=0),
    voyage_session: str | None = Cookie(default=None),
):
    payload, email = current_user(voyage_session)
    with conn() as db:
        seyahat_uyeligi(db, trip_id, int(payload["sub"]))
    if not ai_cikarim.llm_ayarli():
        raise HTTPException(503, "Fiş okuma için yapay zekâ ayarlı değil (LLM_* .env'de yok).")
    if not re.match(r"^data:image/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+$", data.gorsel):
        raise HTTPException(422, "Görüntü JPEG, PNG ya da WEBP olmalı.")
    enforce_rate_limit(request, "fis_oku", email, ip_limit=20, account_limit=10)

    try:
        veri = llm_ile_oku(data.gorsel)
    except RuntimeError as e:
        log.warning("Fiş okuma başarısız: %s", e)
        raise HTTPException(502, "Fiş şu an okunamadı, biraz sonra tekrar dene.")
    try:
        return fis_sonucunu_dogrula(veri, date.today())
    except ValueError as e:
        raise HTTPException(422, str(e))
