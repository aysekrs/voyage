"""9. hafta (Ayşe Kıraş): hesaplanmış sonuçları LLM'e doğal dille anlattırma.

Bütçe koçu ve grup uzlaştırıcı aynı kuralla çalışır:
  * Bütün sayılar ve kararlar kodda hesaplanır; LLM yalnızca bunları kısa ve
    sıcak bir Türkçeyle anlatır. İstemde "verilmeyen sayı uydurma" kuralı var.
  * LLM ayarlı değilse, hata verirse ya da boş dönerse None döner; çağıran
    taraf kendi şablon metnini kullanır. Böylece demo anahtarsız da çalışır.

LLM bağlantısı Kişi B'nin ai_cikarim.llm_cagir fonksiyonuyla yapılır (yedek
modele geçiş, zaman aşımı ve yeniden deneme orada).
"""
from __future__ import annotations

import json
import logging
from datetime import date

import ai_cikarim

log = logging.getLogger(__name__)

ORTAK_KURALLAR = """
Kurallar:
- Sadece sana verilen JSON'daki bilgileri kullan. JSON'da olmayan hiçbir sayı,
  fiyat, şehir ya da yer adı uydurma.
- Tutarları JSON'daki gibi TL olarak, binlik ayırıcıyla yaz (ör. 12.400 TL).
- En fazla 3 kısa cümle. Samimi ama abartısız bir dil kullan, emoji kullanma.
- Cevabın SADECE şu JSON olsun: {"metin": "..."}
"""


def anlat(sistem_istemi: str, veri: dict, zaman_asimi: float = 12) -> str | None:
    """veri'yi sistem istemine göre anlatan kısa metin; olmazsa None."""
    if not ai_cikarim.llm_ayarli():
        return None
    try:
        sonuc, hata = ai_cikarim.llm_cagir(
            [json.dumps(veri, ensure_ascii=False, default=str)],
            date.today(),
            zaman_asimi=zaman_asimi,
            sistem_istemi=sistem_istemi + ORTAK_KURALLAR,
        )
    except Exception as e:  # LLM hiçbir durumda sayfayı bozmasın
        log.warning("LLM anlatımı başarısız: %s", e)
        return None
    if hata or not sonuc:
        log.warning("LLM anlatımı başarısız: %s", hata)
        return None
    metin = " ".join(str(sonuc.get("metin") or "").split())
    return metin[:800] or None


def tl(tutar: float) -> str:
    """12400.5 -> '12.401 TL' (şablon metinler için)."""
    return f"{round(tutar):,}".replace(",", ".") + " TL"
