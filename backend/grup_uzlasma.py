"""9. hafta (Ayşe Kıraş): Grup uzlaştırıcı.

Grup seyahatinde herkes aynı şeyi istemez: biri müze, biri gece hayatı, biri
deniz ister. Her üye kendi ilgi ağırlıklarını girer (ya da kişilik testiyle
bulur); sistem şehirleri iki yöntemle sıralar:

  * Ortalama (çoğunluğun memnuniyeti): üyelerin tercih puanlarının ortalaması.
    Toplam memnuniyeti en yükseğe çıkarır ama bir kişiyi tamamen
    mutsuz eden bir şehir de kazanabilir.
  * En az mutsuzluk (adil seçim): her üyenin bir şehirden memnuniyeti =
    o şehirdeki tercih puanı / o üyenin en sevdiği şehirdeki puanı (%).
    Şehrin grup puanı, en az memnun üyenin yüzdesidir. Kimse geride
    bırakılmasın diye önerilen şehir bu yöntemle seçilir.

İki yöntemde de bütçe uyumu, tek kişilik önerideki gibi %40 ağırlıkla eklenir
(cost_calculator.genel_puan). Hesap saf fonksiyonlarla yapılır
(tests/test_grup_uzlasma.py); LLM sadece sonucu anlatır.

    GET /trips/{trip_id}/grup-tercihleri   -> üyeler ve tercihleri
    PUT /trips/{trip_id}/grup-tercihleri   -> bir üyenin tercihini kaydet
    GET /trips/{trip_id}/grup-uzlasma      -> uzlaşma sonucu

Yetki: herkes kendi tercihini girer; seyahat sahibi misafirlerin ve diğer
üyelerin tercihini de girebilir.
"""
from __future__ import annotations

from fastapi import APIRouter, Cookie, HTTPException, Path, Request
from pydantic import BaseModel, Field, model_validator

import cost_calculator as cc
import llm_metin
from cekirdek import conn, current_user, enforce_rate_limit, seyahat_uyeligi

router = APIRouter(tags=["Grup uzlaştırıcı"])

ALANLAR = cc.ILGI_ALANLARI  # nature, food, history, nightlife
LISTELENECEK_SEHIR = 5


# ---------------------------------------------------------------- hesap

def uzlas(uyeler: list[dict], sehirler: list[dict]) -> dict:
    """uyeler: [{"member_id", "ad", "agirliklar": {nature, food, history, nightlife}}]
    sehirler: [{"destination_id", "city", "puanlar": {...}, "budget_fit_score", "total_cost"}]
    En az iki üye ve bir şehir olmalı."""
    if len(uyeler) < 2:
        raise ValueError("Uzlaşma için en az iki kişinin tercihi gerekli.")
    if not sehirler:
        raise ValueError("Şehir yok.")

    # Her üyenin her şehirdeki tercih puanı
    puan = {
        u["member_id"]: {s["destination_id"]: cc.tercih_puani(u["agirliklar"], s["puanlar"]) for s in sehirler}
        for u in uyeler
    }
    en_iyi = {mid: max(p.values()) for mid, p in puan.items()}

    satirlar = []
    for s in sehirler:
        did = s["destination_id"]
        uye_sonuclari = []
        for u in uyeler:
            p = puan[u["member_id"]][did]
            tepe = en_iyi[u["member_id"]]
            uye_sonuclari.append({
                "member_id": u["member_id"], "ad": u["ad"], "puan": p,
                "memnuniyet": round(p / tepe * 100) if tepe > 0 else 100,
            })
        ortalama = round(sum(x["puan"] for x in uye_sonuclari) / len(uye_sonuclari), 1)
        en_dusuk = min(x["memnuniyet"] for x in uye_sonuclari)
        uyum = float(s["budget_fit_score"] or 0)
        satirlar.append({
            "destination_id": did, "city": s["city"], "total_cost": float(s["total_cost"] or 0),
            "budget_fit_score": uyum,
            "ortalama_puan": ortalama,
            "en_dusuk_memnuniyet": en_dusuk,
            "ortalama_genel": cc.genel_puan(ortalama, uyum),
            "adil_genel": cc.genel_puan(en_dusuk, uyum),
            "uyeler": uye_sonuclari,
        })

    adil = sorted(satirlar, key=lambda r: (-r["adil_genel"], -r["ortalama_genel"], r["total_cost"]))
    ortalama_sira = sorted(satirlar, key=lambda r: (-r["ortalama_genel"], -r["adil_genel"], r["total_cost"]))
    onerilen, ortalamaya_gore = adil[0], ortalama_sira[0]
    en_mutsuz = min(onerilen["uyeler"], key=lambda x: x["memnuniyet"])
    return {
        "onerilen": onerilen,
        "ortalamaya_gore": ortalamaya_gore,
        "ayni_sehir": onerilen["destination_id"] == ortalamaya_gore["destination_id"],
        "en_az_memnun": en_mutsuz,
        "ortalama_kazananda_en_az_memnun": min(ortalamaya_gore["uyeler"], key=lambda x: x["memnuniyet"]),
        "siralama": adil[:LISTELENECEK_SEHIR],
    }


def sablon_metin(sonuc: dict) -> str:
    o = sonuc["onerilen"]
    en_mutlu = max(o["uyeler"], key=lambda x: x["memnuniyet"])
    metin = (f"Grubun için en adil seçim {o['city']}: herkes bu şehirden en az %{o['en_dusuk_memnuniyet']} "
             f"memnun. En çok {en_mutlu['ad']} (%{en_mutlu['memnuniyet']}), en az "
             f"{sonuc['en_az_memnun']['ad']} (%{sonuc['en_az_memnun']['memnuniyet']}) memnun kalıyor.")
    if not sonuc["ayni_sehir"]:
        a = sonuc["ortalamaya_gore"]
        k = sonuc["ortalama_kazananda_en_az_memnun"]
        metin += (f" Sadece ortalamaya baksaydık {a['city']} çıkardı, ama orada {k['ad']} "
                  f"%{k['memnuniyet']} memnun kalırdı.")
    return metin


SISTEM_ISTEMI = """Sen VoyageAI'nin grup seyahati arabulucususun. Bir grubun üyeleri
farklı şeyler istiyor. Sana verilen JSON'da önerilen şehir (en az mutsuzluk
yöntemiyle, yani en az memnun kişinin memnuniyetini en yükseğe çıkaran şehir),
her üyenin o şehirden yüzde kaç memnun kalacağı ve sadece ortalamaya bakılsaydı
hangi şehrin çıkacağı var. Önerilen şehri neden seçtiğini üyelerin adlarını
kullanarak anlat; ortalamaya göre başka bir şehir çıkıyorsa farkı bir cümleyle
belirt. Memnuniyet değerlerini yüzde olarak yaz."""


# ---------------------------------------------------------------- veritabanı

def _uyeler(db, trip_id: int):
    return db.execute(
        """
        SELECT tm.id AS member_id, tm.user_id, tm.role,
               COALESCE(tm.display_name, split_part(u.email, '@', 1), 'Misafir') AS ad,
               (tm.user_id IS NULL) AS is_guest,
               p.nature_weight, p.food_weight, p.history_weight, p.nightlife_weight, p.persona
        FROM trip_members tm
        LEFT JOIN users u ON u.id = tm.user_id
        LEFT JOIN trip_member_preferences p ON p.member_id = tm.id
        WHERE tm.trip_id = %s
        ORDER BY (tm.role = 'owner') DESC, tm.id
        """,
        (trip_id,),
    ).fetchall()


def _sehir_puanlari(r) -> dict:
    """Şehrin 4 ilgi puanı; girilmemişse yer kategorilerinden (trip_options ile aynı kural)."""
    kayitli = {"nature": r["doga_puani"], "food": r["yemek_puani"],
               "history": r["tarih_puani"], "nightlife": r["gece_hayati_puani"]}
    if all(v is not None for v in kayitli.values()):
        return {k: float(v) for k, v in kayitli.items()}
    return cc.kategori_sayilarindan_puan({"nature": r["doga_sayisi"], "food": r["yemek_sayisi"],
                                          "history": r["tarih_sayisi"], "nightlife": r["gece_sayisi"]})


def _sehirler(db, trip_id: int):
    satirlar = db.execute(
        """
        SELECT o.destination_id, s.ad AS city, o.total_cost, o.budget_fit_score,
               s.doga_puani, s.yemek_puani, s.tarih_puani, s.gece_hayati_puani,
               COUNT(*) FILTER (WHERE y.kategori = 'doğa') AS doga_sayisi,
               COUNT(*) FILTER (WHERE y.kategori = 'yemek') AS yemek_sayisi,
               COUNT(*) FILTER (WHERE y.kategori = 'tarih') AS tarih_sayisi,
               COUNT(*) FILTER (WHERE y.kategori = 'gece_hayati') AS gece_sayisi
        FROM trip_options o
        JOIN sehirler s ON s.sehir_id = o.destination_id
        LEFT JOIN yerler y ON y.sehir_id = s.sehir_id AND y.fiyat_turu IS DISTINCT FROM 'kapali'
        WHERE o.trip_id = %s
        GROUP BY o.id, s.sehir_id
        """,
        (trip_id,),
    ).fetchall()
    return [{**r, "puanlar": _sehir_puanlari(r)} for r in satirlar]


def _agirliklar(satir) -> dict | None:
    if satir["nature_weight"] is None:
        return None
    return {"nature": satir["nature_weight"], "food": satir["food_weight"],
            "history": satir["history_weight"], "nightlife": satir["nightlife_weight"]}


# ---------------------------------------------------------------- uç noktalar

class TercihGirdisi(BaseModel):
    member_id: int = Field(gt=0)
    nature_weight: int = Field(ge=0, le=100)
    food_weight: int = Field(ge=0, le=100)
    history_weight: int = Field(ge=0, le=100)
    nightlife_weight: int = Field(ge=0, le=100)
    persona: str | None = Field(default=None, max_length=60)

    @model_validator(mode="after")
    def _toplam(self):
        if self.nature_weight + self.food_weight + self.history_weight + self.nightlife_weight != 100:
            raise ValueError("Dört ilgi ağırlığının toplamı 100 olmalıdır.")
        return self


@router.get("/trips/{trip_id}/grup-tercihleri")
def grup_tercihleri(
    trip_id: int = Path(gt=0),
    voyage_session: str | None = Cookie(default=None),
):
    payload, _ = current_user(voyage_session)
    with conn() as db:
        ben = seyahat_uyeligi(db, trip_id, int(payload["sub"]))
        uyeler = _uyeler(db, trip_id)
    return {
        "my_member_id": ben["member_id"],
        "my_role": ben["role"],
        "members": [{
            "member_id": u["member_id"], "ad": u["ad"], "role": u["role"], "is_guest": u["is_guest"],
            "agirliklar": _agirliklar(u), "persona": u["persona"],
            "duzenleyebilirim": ben["role"] == "owner" or u["member_id"] == ben["member_id"],
        } for u in uyeler],
    }


@router.put("/trips/{trip_id}/grup-tercihleri")
def tercih_kaydet(
    data: TercihGirdisi,
    trip_id: int = Path(gt=0),
    voyage_session: str | None = Cookie(default=None),
):
    payload, _ = current_user(voyage_session)
    with conn() as db:
        ben = seyahat_uyeligi(db, trip_id, int(payload["sub"]))
        hedef = db.execute(
            "SELECT id FROM trip_members WHERE id = %s AND trip_id = %s", (data.member_id, trip_id)
        ).fetchone()
        if not hedef:
            raise HTTPException(404, "Bu seyahatte böyle bir kişi yok.")
        if ben["role"] != "owner" and data.member_id != ben["member_id"]:
            raise HTTPException(403, "Sadece kendi tercihini girebilirsin.")
        db.execute(
            """
            INSERT INTO trip_member_preferences
                (member_id, nature_weight, food_weight, history_weight, nightlife_weight, persona)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (member_id) DO UPDATE SET
                nature_weight = EXCLUDED.nature_weight, food_weight = EXCLUDED.food_weight,
                history_weight = EXCLUDED.history_weight, nightlife_weight = EXCLUDED.nightlife_weight,
                persona = EXCLUDED.persona, updated_at = NOW()
            """,
            (data.member_id, data.nature_weight, data.food_weight, data.history_weight,
             data.nightlife_weight, (data.persona or "").strip() or None),
        )
    return {"member_id": data.member_id, "kaydedildi": True}


@router.get("/trips/{trip_id}/grup-uzlasma")
def grup_uzlasma(
    request: Request,
    trip_id: int = Path(gt=0),
    voyage_session: str | None = Cookie(default=None),
):
    payload, email = current_user(voyage_session)
    with conn() as db:
        seyahat_uyeligi(db, trip_id, int(payload["sub"]))
        uyeler = _uyeler(db, trip_id)
        sehirler = _sehirler(db, trip_id)
    if not sehirler:
        raise HTTPException(409, "Önce şehir önerilerini hesapla.")
    tercihli = [{"member_id": u["member_id"], "ad": u["ad"], "agirliklar": _agirliklar(u)}
                for u in uyeler if _agirliklar(u)]
    eksik = [u["ad"] for u in uyeler if not _agirliklar(u)]
    if len(tercihli) < 2:
        raise HTTPException(409, "Uzlaşma için en az iki kişinin tercihini gir.")

    enforce_rate_limit(request, "grup_uzlasma", email, ip_limit=30, account_limit=10)
    sonuc = uzlas(tercihli, sehirler)
    metin = llm_metin.anlat(SISTEM_ISTEMI, {
        "onerilen": {"sehir": sonuc["onerilen"]["city"],
                     "uyeler": [{"ad": x["ad"], "memnuniyet_yuzde": x["memnuniyet"]}
                                for x in sonuc["onerilen"]["uyeler"]]},
        "ortalamaya_gore_sehir": sonuc["ortalamaya_gore"]["city"],
        "ayni_sehir": sonuc["ayni_sehir"],
        "ortalama_kazananda_en_az_memnun": {
            "ad": sonuc["ortalama_kazananda_en_az_memnun"]["ad"],
            "memnuniyet_yuzde": sonuc["ortalama_kazananda_en_az_memnun"]["memnuniyet"]},
    })
    return {
        "trip_id": trip_id,
        **sonuc,
        "tercihi_olmayanlar": eksik,
        "metin": metin or sablon_metin(sonuc),
        "metin_kaynagi": "llm" if metin else "sablon",
    }
