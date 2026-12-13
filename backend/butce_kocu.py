"""9. hafta (Ayşe Kıraş): Bütçe koçu.

Seçilen (ya da en üstteki) şehrin toplam maliyeti bütçeyi aşıyorsa, sadece
"bütçeyi aştın" demek yerine somut çözümler hesaplar:

  1. Kısalt:   kaç gece kısaltılırsa bütçeye girilir (gecelik konaklama +
               bir günlük yemek ve şehir içi ulaşım kadar tasarruf)
  2. Şehir:    bütçeye giren şehirler arasında ilgi alanlarına en uygun olanı
               ve tercih puanının ne kadar düştüğü
  3. Kalem:    maliyetin en büyük kalemi ve oranı (nereye bakmalı)
  4. Bütçe:    bütçenin ne kadar artması gerektiği

Hesabın hepsi burada, saf fonksiyonlarla yapılır (tests/test_butce_kocu.py).
LLM sadece sonucu doğal dille anlatır (llm_metin.py); anahtar yoksa şablon
metin kullanılır.

    GET /trips/{trip_id}/butce-kocu
"""
from __future__ import annotations

from math import ceil

from fastapi import APIRouter, Cookie, HTTPException, Path, Request

import cost_calculator as cc
import llm_metin
from cekirdek import conn, current_user, enforce_rate_limit, seyahat_uyeligi

router = APIRouter(tags=["Bütçe koçu"])

# Bütçeye giren bir şehir, tercih puanı en fazla bu kadar düşükse "benzer" sayılır
BENZER_TERCIH_FARKI = 10

KALEM_ADLARI = {
    "flight_cost": "uçuş",
    "accommodation_cost": "konaklama",
    "food_cost": "yemek",
    "activity_cost": "gezilecek yer ücretleri",
    "local_transport_cost": "şehir içi ulaşım",
}
KALEM_TAVSIYESI = {
    "flight_cost": "Uçuş en büyük kalem: farklı tarihlerde ya da başka bir havalimanından uçuş aramak en çok farkı yaratır.",
    "accommodation_cost": "Konaklama en büyük kalem: daha uygun bir otel ya da merkeze biraz uzak bir konum seçmek en çok farkı yaratır.",
    "food_cost": "Yemek en büyük kalem: bazı öğünleri yerel ve uygun mekânlarda yemek bütçeyi rahatlatır.",
    "activity_cost": "Gezilecek yer ücretleri en büyük kalem: ücretsiz yerlere ağırlık vermek ya da şehir kartı almak işe yarar.",
    "local_transport_cost": "Şehir içi ulaşım en büyük kalem: günlük ya da haftalık toplu taşıma kartı almak tasarruf sağlar.",
}


def _f(deger) -> float:
    return float(deger or 0)


def oneriler_hesapla(hedef: dict, secenekler: list[dict], butce: float,
                     gece: int, gun: int) -> dict:
    """hedef: bütçesi incelenecek trip_options satırı; secenekler: seyahatin
    bütün şehir önerileri. Saf fonksiyon: veritabanı ve LLM yok."""
    toplam = _f(hedef["total_cost"])
    if toplam <= butce:
        return {"durum": "yetiyor", "toplam": round(toplam, 2), "butce": butce,
                "asim": 0.0, "kalan": round(butce - toplam, 2), "oneriler": []}

    asim = round(toplam - butce, 2)
    oneriler: list[dict] = []

    # 1) Geceyi kısalt: bir gece az = bir gecelik konaklama + bir günlük yemek ve ulaşım
    if gece > 1 and gun > 0:
        bir_gece = _f(hedef["accommodation_cost"]) / gece + (
            _f(hedef["food_cost"]) + _f(hedef["local_transport_cost"])) / gun
        if bir_gece > 0:
            kac = min(ceil(asim / bir_gece), gece - 1)
            tasarruf = round(kac * bir_gece, 2)
            oneriler.append({
                "tur": "kisalt", "gece": kac, "kalan_gece": gece - kac,
                "tasarruf_try": tasarruf, "yeni_toplam": round(toplam - tasarruf, 2),
                "butceye_giriyor": toplam - tasarruf <= butce,
            })

    # 2) Bütçeye giren ve ilgi alanlarına en uygun başka bir şehir
    uygunlar = [s for s in secenekler
                if s["destination_id"] != hedef["destination_id"] and _f(s["total_cost"]) <= butce]
    if uygunlar:
        aday = max(uygunlar, key=lambda s: (_f(s["preference_score"]), -_f(s["total_cost"])))
        fark = round(_f(hedef["preference_score"]) - _f(aday["preference_score"]), 1)
        oneriler.append({
            "tur": "sehir", "option_id": aday.get("id"), "destination_id": aday["destination_id"],
            "sehir": aday["city"], "toplam": round(_f(aday["total_cost"]), 2),
            "tasarruf_try": round(toplam - _f(aday["total_cost"]), 2),
            "tercih_farki": fark, "benzer": fark <= BENZER_TERCIH_FARKI,
        })

    # 3) En büyük maliyet kalemi
    kalem = max(KALEM_ADLARI, key=lambda k: _f(hedef[k]))
    oneriler.append({
        "tur": "kalem", "kalem": kalem, "kalem_adi": KALEM_ADLARI[kalem],
        "tutar": round(_f(hedef[kalem]), 2),
        "oran": round(_f(hedef[kalem]) / toplam * 100) if toplam else 0,
        "tavsiye": KALEM_TAVSIYESI[kalem],
    })

    # 4) Bütçeyi artırmak
    oneriler.append({"tur": "butce", "gereken_artis": asim,
                     "yuzde": round(asim / butce * 100, 1) if butce else None})

    return {"durum": "asiyor", "toplam": round(toplam, 2), "butce": butce,
            "asim": asim, "kalan": round(butce - toplam, 2), "oneriler": oneriler}


def sablon_metin(sehir: str, sonuc: dict) -> str:
    """LLM yokken kullanılan, aynı bilgileri veren metin."""
    tl = llm_metin.tl
    if sonuc["durum"] == "yetiyor":
        return f"{sehir} bütçene sığıyor; hesaplanan toplamdan sonra {tl(sonuc['kalan'])} kalıyor."
    cumleler = [f"{sehir} için hesaplanan toplam bütçeni {tl(sonuc['asim'])} aşıyor."]
    for o in sonuc["oneriler"]:
        if o["tur"] == "kisalt":
            cumleler.append(
                f"Seyahati {o['gece']} gece kısaltırsan yaklaşık {tl(o['tasarruf_try'])} kazanırsın"
                + (" ve bütçene girersin." if o["butceye_giriyor"] else ".")
            )
        elif o["tur"] == "sehir":
            benzerlik = ("ilgi alanlarına da neredeyse aynı ölçüde uyuyor"
                         if o["benzer"] else f"ilgi uyumu {o['tercih_farki']:g} puan daha düşük")
            cumleler.append(f"Bütçene giren {o['sehir']} ({tl(o['toplam'])}) {benzerlik}.")
    return " ".join(cumleler)


SISTEM_ISTEMI = """Sen VoyageAI'nin bütçe koçusun. Kullanıcının seyahati bütçesini
aşıyor ya da bütçesine sığıyor. Sana verilen JSON'da hesaplanmış durum ve
öneriler var (tutarlar TL). Kullanıcıya önce durumu, sonra en işe yarar bir iki
öneriyi anlat. "kisalt" önerisi kaç gece kısaltılacağını, "sehir" önerisi bütçeye
giren başka bir şehri, "kalem" önerisi maliyetin en büyük kalemini, "butce"
önerisi gereken bütçe artışını anlatır."""


@router.get("/trips/{trip_id}/butce-kocu")
def butce_kocu(
    request: Request,
    trip_id: int = Path(gt=0),
    voyage_session: str | None = Cookie(default=None),
):
    payload, email = current_user(voyage_session)
    with conn() as db:
        seyahat_uyeligi(db, trip_id, int(payload["sub"]))
        trip = db.execute(
            "SELECT budget_try, start_date, end_date, selected_destination_id FROM trips WHERE id = %s",
            (trip_id,),
        ).fetchone()
        secenekler = db.execute(
            """
            SELECT o.id, o.destination_id, s.ad AS city, o.flight_cost, o.accommodation_cost,
                   o.food_cost, o.activity_cost, o.local_transport_cost, o.total_cost,
                   o.preference_score, o.overall_score
            FROM trip_options o JOIN sehirler s ON s.sehir_id = o.destination_id
            WHERE o.trip_id = %s
            ORDER BY o.overall_score DESC, o.total_cost ASC
            """,
            (trip_id,),
        ).fetchall()
    if not secenekler:
        raise HTTPException(409, "Önce şehir önerilerini hesapla.")
    if not trip["budget_try"]:
        raise HTTPException(422, "Seyahatin bütçesi girilmemiş.")

    # LLM çağrısı yapan bir uç nokta: art arda basılmasın
    enforce_rate_limit(request, "butce_kocu", email, ip_limit=30, account_limit=10)

    hedef = next((s for s in secenekler if s["destination_id"] == trip["selected_destination_id"]),
                 secenekler[0])
    sonuc = oneriler_hesapla(hedef, secenekler, _f(trip["budget_try"]),
                             cc.gece_sayisi(trip["start_date"], trip["end_date"]),
                             cc.gun_sayisi(trip["start_date"], trip["end_date"]))
    metin = llm_metin.anlat(SISTEM_ISTEMI, {"sehir": hedef["city"], **sonuc})
    return {
        "trip_id": trip_id,
        "sehir": hedef["city"],
        "destination_id": hedef["destination_id"],
        "secili_sehir_mi": hedef["destination_id"] == trip["selected_destination_id"],
        **sonuc,
        "metin": metin or sablon_metin(hedef["city"], sonuc),
        "metin_kaynagi": "llm" if metin else "sablon",
    }
