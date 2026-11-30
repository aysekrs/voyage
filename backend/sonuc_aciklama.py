"""VoyageAI - 6. hafta (Kişi B): şehir önerilerinin açıklaması ("Atina neden uygun?").

trip_options.ai_explanation alanına yazılır. İki aşama:

1. Şablon (kural tabanlı): öneriler hesaplanırken her şehir için hemen yazılır.
   İlgi alanı uyumu, bütçe ve sıralamadaki yer, hesaplanan rakamlardan anlatılır.
   LLM olmasa da her kartta bir açıklama olur.
2. LLM: POST /trips/{id}/options/aciklama ile ilk birkaç şehir için tek bir
   istekte daha doğal açıklamalar istenir. LLM'e sadece hesaplanmış rakamlar
   verilir ve yeni rakam uydurmaması istenir; cevap kontrol edilmeden yazılmaz.
   Hata olursa şablon açıklama kalır.

ai_explanation_source: "kural" ya da "llm" (kartta ✨ işareti için).

Bu dosya veritabanına bağlanmaz (tests/test_sonuc_aciklama.py). Veritabanı
ve uç nokta kısmı: aciklama_routes.py.
"""
from __future__ import annotations

import json
from datetime import date

from ai_cikarim import llm_ayarli, llm_cagir, log

ALAN_ADLARI = {
    "nature": "doğa",
    "food": "yeme-içme",
    "history": "tarih/kültür",
    "nightlife": "gece hayatı",
}
LLM_SEHIR_SAYISI = 6   # kartlarda ilk gösterilen şehir sayısı


def tl(tutar) -> str:
    return "₺" + f"{abs(float(tutar)):,.0f}".replace(",", ".")


def _duzey(puan: float) -> str:
    if puan >= 50:
        return "güçlü"
    if puan >= 25:
        return "orta düzeyde"
    return "zayıf"


def sablon_aciklama(sehir: str, agirliklar: dict, sehir_puanlari: dict,
                    toplam_maliyet, kalan_butce, genel_puan, sira: int, sehir_sayisi: int) -> str:
    """Rakamlardan 2-3 cümlelik açıklama. Veritabanına bağlanmaz (testlenir)."""
    cumleler = []

    # 1) İlgi alanı: kullanıcının en önem verdiği alan bu şehirde ne durumda?
    onemli = max(ALAN_ADLARI, key=lambda a: (agirliklar.get(a) or 0))
    guclu = max(ALAN_ADLARI, key=lambda a: (sehir_puanlari.get(a) or 0))
    onemli_puan = sehir_puanlari.get(onemli) or 0
    if (agirliklar.get(onemli) or 0) > 0:
        if onemli == guclu and onemli_puan > 0:
            cumleler.append(
                f"En önem verdiğin {ALAN_ADLARI[onemli]} (%{agirliklar[onemli]}) "
                f"{sehir} şehrinin en güçlü yanı."
            )
        else:
            cumleler.append(
                f"En önem verdiğin {ALAN_ADLARI[onemli]} (%{agirliklar[onemli]}) burada "
                f"{_duzey(onemli_puan)}; şehrin öne çıkan yanı {ALAN_ADLARI[guclu]}."
            )

    # 2) Bütçe
    kalan = float(kalan_butce)
    if kalan >= 0:
        cumleler.append(f"Tahmini toplam {tl(toplam_maliyet)} ile bütçenin {tl(kalan)} altında kalıyor.")
    else:
        cumleler.append(f"Tahmini toplam {tl(toplam_maliyet)}, bütçeni {tl(kalan)} aşıyor.")

    # 3) Sıralama
    cumleler.append(f"Genel puanı {round(float(genel_puan))} ile {sehir_sayisi} şehir arasında {sira}. sırada.")
    return " ".join(cumleler)


# -------------------------------------------------------------------- LLM

ACIKLAMA_ISTEMI = """Sen VoyageAI seyahat asistanısın. Kullanıcıya, önerilen her şehrin
neden uygun olduğunu (ya da neden daha az uygun olduğunu) anlatacaksın.

Kullanıcının ilgi alanı ağırlıkları (toplam 100): {agirliklar}
Bütçe: {butce}

Aşağıda VoyageAI'ın HESAPLADIĞI sonuçlar var (puanlar 0-100). Her şehir için Türkçe,
en çok 2 cümlelik, samimi bir açıklama yaz:
- Kullanıcının en önem verdiği ilgi alanının o şehirde nasıl karşılandığını söyle;
  şehrin bu alandaki tanınmış özelliğinden kısaca (genel bilgiyle) bahsedebilirsin.
- Bütçeye uyumu verilen rakamla belirt.
- SADECE verilen rakamları kullan; yeni fiyat, puan, mesafe ya da süre UYDURMA.
- Tırnak, emoji ya da madde işareti kullanma.

Sadece şu biçimde tek bir JSON nesnesi döndür:
{{"aciklamalar": [{{"id": <öneri id>, "metin": "..."}}]}}

Şehirler:
{sehirler}
"""


def _llm_metni_gecerli(metin) -> bool:
    return isinstance(metin, str) and 20 <= len(metin.strip()) <= 450


def llm_aciklamalari(agirliklar: dict, butce, satirlar, puanlar) -> dict[int, str]:
    """{öneri_id: açıklama}. LLM yoksa ya da hata verirse boş sözlük.
    puanlar: satır -> {"nature": .., "food": .., ...} fonksiyonu."""
    if not llm_ayarli() or not satirlar:
        return {}
    sehirler = [
        {
            "id": s["id"],
            "sehir": s["ad"],
            "ulke": s["ulke"],
            "sira": i,
            "genel_puan": round(float(s["overall_score"])),
            "ilgi_uyumu": round(float(s["preference_score"])),
            "sehir_ilgi_puanlari": {ALAN_ADLARI[a]: round(p or 0) for a, p in puanlar(s).items()},
            "toplam_maliyet_tl": round(float(s["total_cost"])),
            "kalan_butce_tl": round(float(s["remaining_budget"])),
        }
        for i, s in enumerate(satirlar, 1)
    ]
    istem = ACIKLAMA_ISTEMI.format(
        agirliklar=", ".join(f"{ALAN_ADLARI[a]} %{w}" for a, w in agirliklar.items()),
        butce=tl(butce) if butce else "belirtilmedi",
        sehirler=json.dumps(sehirler, ensure_ascii=False, indent=1),
    )
    veri, hata = llm_cagir(["Her şehir için açıklamayı yaz."], date.today(),
                           zaman_asimi=20, sistem_istemi=istem)
    if hata:
        log.warning("Şehir açıklamaları şablonda kaldı: %s", hata)
        return {}
    gecerli_idler = {s["id"] for s in satirlar}
    sonuc = {}
    for madde in veri.get("aciklamalar") or []:
        if not isinstance(madde, dict):
            continue
        try:
            oid = int(madde.get("id"))
        except (TypeError, ValueError):
            continue
        if oid in gecerli_idler and _llm_metni_gecerli(madde.get("metin")):
            sonuc[oid] = madde["metin"].strip()
    return sonuc
