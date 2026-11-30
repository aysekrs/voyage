"""VoyageAI - 6. hafta (Kişi B): seyahate bağlı rota ve AI ile rota değiştirme.

GET  /trips/{id}/itinerary                     -> son sürüm (ya da ?version=N) + sürüm listesi
POST /trips/{id}/itinerary                     -> rotayı oluştur / yeniden hesapla (yeni sürüm)
POST /trips/{id}/itinerary/istek               -> "müze yerine kafe" -> filtre -> yeni sürüm
POST /trips/{id}/itinerary/surum/{N}/geri-yukle -> eski bir sürümün filtresiyle yeni sürüm

Her değişiklik eski rotanın üstüne yazılmaz, yeni bir sürüm (version) olarak
kaydedilir; böylece kullanıcı eski rotaya geri dönebilir.

Rotayı herkes (seyahatin üyeleri) görür, sadece seyahatin sahibi değiştirir.
Şehir seçilmeden rota oluşturulamaz (A'nın "Bu şehri seç" adımı).
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Cookie, HTTPException, Path, Query, Request
from pydantic import BaseModel, Field

import rota_filtre as rf
from rota_istek import istegi_cevir
from rota_servisi import rota_uret

router = APIRouter(tags=["Rota (seyahat)"])

EN_FAZLA_GUN = 7          # itineraries.gun_sayisi CHECK (1-7)
VARSAYILAN_SAAT = rf.VARSAYILAN_GUNLUK_SAAT


def _main():
    import main
    return main


class RotaGirdisi(BaseModel):
    hours_per_day: int | None = Field(default=None, ge=1, le=12)


class IstekGirdisi(BaseModel):
    message: str = Field(min_length=2, max_length=500)


# ------------------------------------------------------------ yardımcılar

def _seyahat(db, trip_id: int, user_id: int, degistirecek: bool):
    satir = db.execute(
        """
        SELECT t.id, t.start_date, t.end_date, t.selected_destination_id,
               s.ad AS sehir, tm.role
        FROM trips t
        JOIN trip_members tm ON tm.trip_id = t.id AND tm.user_id = %s
        LEFT JOIN sehirler s ON s.sehir_id = t.selected_destination_id
        WHERE t.id = %s
        """,
        (user_id, trip_id),
    ).fetchone()
    if not satir:
        raise HTTPException(404, "Seyahat bulunamadı veya yetkiniz yok.")
    if degistirecek and satir["role"] != "owner":
        raise HTTPException(403, "Rotayı sadece seyahatin sahibi değiştirebilir.")
    return satir


def _gun_sayisi(trip) -> tuple[int, bool]:
    """Seyahatin gün sayısı (1-4 Aralık = 4 gün). 7'den uzunsa 7'ye kısalır."""
    if not trip["start_date"] or not trip["end_date"]:
        return 3, False
    gun = (trip["end_date"] - trip["start_date"]).days + 1
    return max(1, min(gun, EN_FAZLA_GUN)), gun > EN_FAZLA_GUN


def _son_surum(db, trip_id: int):
    return db.execute(
        """
        SELECT itinerary_id, version, sehir_id, gunluk_saat, user_request_filter
        FROM itineraries WHERE trip_id = %s
        ORDER BY version DESC LIMIT 1
        """,
        (trip_id,),
    ).fetchone()


def _filtre_oku(satir) -> dict:
    if not satir or not satir["user_request_filter"]:
        return rf.filtre_bos()
    try:
        return rf.filtre_temizle(json.loads(satir["user_request_filter"]))
    except (TypeError, ValueError):
        return rf.filtre_bos()


def _kaydet(db, trip, rota: dict, filtre: dict, istek: str | None, user_id: int) -> int:
    """Rotayı yeni sürüm olarak yazar, sürüm numarasını döner."""
    # Aynı anda iki istek gelirse sürüm numarası çakışmasın: seyahat satırını kilitle
    db.execute("SELECT id FROM trips WHERE id = %s FOR UPDATE", (trip["id"],))
    surum = db.execute(
        "SELECT COALESCE(MAX(version), 0) + 1 AS v FROM itineraries WHERE trip_id = %s",
        (trip["id"],),
    ).fetchone()["v"]
    kayit = db.execute(
        """
        INSERT INTO itineraries
            (trip_id, version, sehir_id, gun_sayisi, gunluk_saat, toplam_mesafe_km,
             toplam_yol_dk, algorithm, user_request, user_request_filter, created_by)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING itinerary_id
        """,
        (
            trip["id"], surum, rota["destination_id"], rota["days"], rota["hours_per_day"],
            rota["total_distance_km"], rota["total_travel_minutes"], rota["algorithm"],
            istek, None if rf.filtre_bos_mu(filtre) else json.dumps(filtre, ensure_ascii=False),
            user_id,
        ),
    ).fetchone()["itinerary_id"]
    for gun in rota["itinerary"]:
        for durak in gun["places"]:
            db.execute(
                """
                INSERT INTO itinerary_stops
                    (itinerary_id, yer_id, gun_no, sira, ziyaret_suresi,
                     onceki_duraktan_km, yol_suresi_dk)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (kayit, durak["place_id"], gun["day"], durak["order"], durak["visit_minutes"],
                 durak["distance_from_previous_km"], durak["travel_minutes"]),
            )
    return surum


def _rota_getir(db, trip_id: int, surum: int | None):
    """Kayıtlı rotayı rota_servisi'nin döndürdüğü biçimde verir (harita aynı bileşeni kullanır)."""
    kosul, parametre = ("AND i.version = %s", (trip_id, surum)) if surum else ("", (trip_id,))
    plan = db.execute(
        f"""
        SELECT i.itinerary_id, i.version, i.sehir_id, s.ad AS sehir, s.ulke,
               i.gun_sayisi, i.gunluk_saat, i.toplam_mesafe_km, i.toplam_yol_dk,
               i.algorithm, i.user_request, i.user_request_filter, i.olusturulma_tarihi
        FROM itineraries i
        JOIN sehirler s ON s.sehir_id = i.sehir_id
        WHERE i.trip_id = %s {kosul}
        ORDER BY i.version DESC LIMIT 1
        """,
        parametre,
    ).fetchone()
    if not plan:
        return None
    duraklar = db.execute(
        """
        SELECT st.gun_no, st.sira, st.yer_id, y.ad, y.kategori, y.enlem, y.boylam,
               st.ziyaret_suresi, st.onceki_duraktan_km, st.yol_suresi_dk
        FROM itinerary_stops st
        JOIN yerler y ON y.yer_id = st.yer_id
        WHERE st.itinerary_id = %s
        ORDER BY st.gun_no, st.sira
        """,
        (plan["itinerary_id"],),
    ).fetchall()
    gunler = [
        {"day": n, "places": [], "visit_minutes": 0, "travel_minutes": 0, "distance_km": 0.0}
        for n in range(1, plan["gun_sayisi"] + 1)
    ]
    for d in duraklar:
        gun = gunler[d["gun_no"] - 1]
        gun["places"].append({
            "order": d["sira"],
            "place_id": d["yer_id"],
            "name": d["ad"],
            "category": d["kategori"],
            "latitude": d["enlem"],
            "longitude": d["boylam"],
            "visit_minutes": d["ziyaret_suresi"],
            "distance_from_previous_km": d["onceki_duraktan_km"],
            "travel_minutes": d["yol_suresi_dk"] or 0,
        })
        gun["visit_minutes"] += d["ziyaret_suresi"]
        gun["travel_minutes"] += d["yol_suresi_dk"] or 0
        gun["distance_km"] += float(d["onceki_duraktan_km"] or 0)
    for gun in gunler:
        gun["distance_km"] = round(gun["distance_km"], 3)
        gun["total_minutes"] = gun["visit_minutes"] + gun["travel_minutes"]
    filtre = _filtre_oku(plan)
    return {
        "itinerary_id": plan["itinerary_id"],
        "version": plan["version"],
        "destination_id": plan["sehir_id"],
        "city": plan["sehir"],
        "country": plan["ulke"],
        "days": plan["gun_sayisi"],
        "hours_per_day": plan["gunluk_saat"],
        "total_distance_km": plan["toplam_mesafe_km"],
        "total_travel_minutes": plan["toplam_yol_dk"] or 0,
        "algorithm": plan["algorithm"],
        "user_request": plan["user_request"],
        "filter": filtre,
        "filter_summary": rf.filtre_ozeti(filtre),
        "created_at": plan["olusturulma_tarihi"].isoformat(),
        "routed_places": len(duraklar),
        "itinerary": gunler,
    }


def _surumler(db, trip_id: int):
    satirlar = db.execute(
        """
        SELECT i.version, i.user_request, i.user_request_filter, i.olusturulma_tarihi,
               i.sehir_id, s.ad AS sehir,
               (SELECT COUNT(*) FROM itinerary_stops st WHERE st.itinerary_id = i.itinerary_id) AS durak
        FROM itineraries i
        JOIN sehirler s ON s.sehir_id = i.sehir_id
        WHERE i.trip_id = %s
        ORDER BY i.version DESC
        """,
        (trip_id,),
    ).fetchall()
    return [
        {
            "version": s["version"],
            "user_request": s["user_request"],
            "filter_summary": rf.filtre_ozeti(_filtre_oku(s)),
            "city": s["sehir"],
            "destination_id": s["sehir_id"],
            "routed_places": s["durak"],
            "created_at": s["olusturulma_tarihi"].isoformat(),
        }
        for s in satirlar
    ]


def _yer_adlari(rota: dict) -> dict[int, str]:
    return {p["place_id"]: p["name"] for g in rota["itinerary"] for p in g["places"]}


def _liste(adlar: list[str], en_cok: int = 4) -> str:
    if len(adlar) <= en_cok:
        return ", ".join(adlar)
    return ", ".join(adlar[:en_cok]) + f" ve {len(adlar) - en_cok} yer daha"


def degisiklik_ozeti(eski: dict | None, yeni: dict) -> dict:
    """Eski ve yeni rotadaki yerleri karşılaştırır."""
    eski_adlar = _yer_adlari(eski) if eski else {}
    yeni_adlar = _yer_adlari(yeni)
    return {
        "removed": [ad for i, ad in eski_adlar.items() if i not in yeni_adlar],
        "added": [ad for i, ad in yeni_adlar.items() if i not in eski_adlar],
    }


def _eslesmeyen_kelimeler(filtre: dict, sehir_yerleri: list[tuple[str, str]]) -> list[str]:
    """Öne alınması istenen ama şehirde adında geçmeyen kelimeler ("kafe")."""
    return [k for k in filtre["oncelik_kelimeler"]
            if not any(rf.ad_eslesir(ad, [k]) for ad, _ in sehir_yerleri)]


def _sehir_yerleri(db, sehir_id: int) -> list[tuple[str, str]]:
    return [(r["ad"], r["kategori"] or "")
            for r in db.execute("SELECT ad, kategori FROM yerler WHERE sehir_id = %s ORDER BY yer_id",
                                (sehir_id,)).fetchall()]


def _hesapla_ve_kaydet(db, trip, user_id: int, filtre: dict, saat: int, istek: str | None):
    gun, kisaldi = _gun_sayisi(trip)
    rota = rota_uret(trip["selected_destination_id"], gun, saat, filtre=filtre)
    if rota["routed_places"] == 0:
        raise HTTPException(
            422,
            "Bu filtreyle rotaya girecek yer kalmadı. Daha az şey çıkararak tekrar dene."
            if not rf.filtre_bos_mu(filtre)
            else "Bu şehirde koordinatı ve ziyaret süresi olan yer yok; rota oluşturulamadı.",
        )
    surum = _kaydet(db, trip, rota, filtre, istek, user_id)
    rota["version"] = surum
    rota["filter_summary"] = rf.filtre_ozeti(filtre)
    rota["user_request"] = istek
    rota["shortened_to_7_days"] = kisaldi
    return rota


def _sehir_gerekli(trip):
    if not trip["selected_destination_id"]:
        raise HTTPException(409, "Rota için önce seyahatin şehrini seçmelisin.")


# ---------------------------------------------------- AI ile değiştirme (ortak)

def rota_istegini_uygula(db, trip_id: int, user_id: int, metin: str) -> dict:
    """Kullanıcı cümlesini rotaya uygular. Hem /itinerary/istek hem de asistan
    sohbeti (ai_routes.py) bunu çağırır. Dönen sözlükte 'reply' kullanıcıya
    gösterilecek cevaptır."""
    trip = _seyahat(db, trip_id, user_id, degistirecek=True)
    _sehir_gerekli(trip)

    onceki = _son_surum(db, trip_id)
    # Şehir değiştiyse eski filtre yeni şehre taşınmaz
    if onceki and onceki["sehir_id"] != trip["selected_destination_id"]:
        onceki = None
    eski_filtre = _filtre_oku(onceki)
    eski_saat = (onceki["gunluk_saat"] if onceki else None) or VARSAYILAN_SAAT
    eski_rota = _rota_getir(db, trip_id, onceki["version"]) if onceki else None

    sehir_yerleri = _sehir_yerleri(db, trip["selected_destination_id"])
    sonuc, kaynak = istegi_cevir(metin, trip["sehir"], sehir_yerleri, eski_filtre, eski_saat)
    if not sonuc["anlasildi"]:
        return {
            "changed": False,
            "source": kaynak,
            "reply": ("Rotada ne değiştirmek istediğini anlayamadım. Örneğin: "
                      "\"müze yerine kafe olsun\", \"Galata Kulesi'ni çıkar\", "
                      "\"daha sakin bir program\" ya da \"rotayı ilk haline döndür\"."),
        }

    yeni_filtre = rf.filtre_birlestir(eski_filtre, sonuc["filtre"], sifirla=sonuc["sifirla"])
    if sonuc["sifirla"]:
        saat = sonuc["filtre"]["gunluk_saat"] or VARSAYILAN_SAAT
        yeni_filtre["gunluk_saat"] = sonuc["filtre"]["gunluk_saat"]
    else:
        saat = yeni_filtre["gunluk_saat"] or eski_saat
        if sonuc["saat_degisim"]:
            saat = max(2, min(10, saat + sonuc["saat_degisim"]))
            yeni_filtre["gunluk_saat"] = saat

    rota = _hesapla_ve_kaydet(db, trip, user_id, yeni_filtre, saat, metin.strip())
    fark = degisiklik_ozeti(eski_rota, rota)

    parcalar = [f"Rotanı güncelledim (sürüm {rota['version']})."]
    if sonuc["sifirla"]:
        parcalar.append("Önceki değişiklikleri kaldırdım.")
    elif not rf.filtre_bos_mu(yeni_filtre):
        parcalar.append(rf.filtre_ozeti(yeni_filtre) + ".")
    bulunamayan = _eslesmeyen_kelimeler(yeni_filtre, sehir_yerleri)
    if bulunamayan:
        parcalar.append(
            f"{trip['sehir']} için kayıtlı yerlerde adında \"{', '.join(bulunamayan)}\" geçen yer yok"
            + ("; benzer kategorideki yerleri öne aldım." if yeni_filtre["oncelik_kategoriler"] else ".")
        )
    if fark["removed"]:
        parcalar.append("Çıkan: " + _liste(fark["removed"]) + ".")
    if fark["added"]:
        parcalar.append("Eklenen: " + _liste(fark["added"]) + ".")
    if eski_rota and not fark["removed"] and not fark["added"]:
        parcalar.append("Yerler aynı kaldı, sadece sıralama/günler yeniden hesaplandı.")

    return {
        "changed": True,
        "source": kaynak,
        "reply": " ".join(parcalar),
        "changes": fark,
        "itinerary": rota,
    }


# -------------------------------------------------------------- uç noktalar

@router.get("/trips/{trip_id}/itinerary")
def rotayi_getir(
    trip_id: int = Path(gt=0),
    version: int | None = Query(default=None, ge=1),
    voyage_session: str | None = Cookie(default=None),
):
    main = _main()
    payload, _ = main.current_user(voyage_session)
    with main.conn() as db:
        trip = _seyahat(db, trip_id, int(payload["sub"]), degistirecek=False)
        rota = _rota_getir(db, trip_id, version)
        if version and not rota:
            raise HTTPException(404, "Bu sürüm bulunamadı.")
        surumler = _surumler(db, trip_id)
    return {
        "trip_id": trip_id,
        "selected_destination_id": trip["selected_destination_id"],
        "city": trip["sehir"],
        "can_edit": trip["role"] == "owner",
        # Rota başka bir şehir için oluşturulmuşsa (şehir sonradan değişti) yeniden oluşturulmalı
        "outdated": bool(rota and rota["destination_id"] != trip["selected_destination_id"]),
        "itinerary": rota,
        "versions": surumler,
    }


@router.post("/trips/{trip_id}/itinerary", status_code=201)
def rotayi_olustur(
    data: RotaGirdisi | None = None,
    trip_id: int = Path(gt=0),
    voyage_session: str | None = Cookie(default=None),
):
    """İlk rota ya da yeniden hesaplama. Son sürümün filtresi korunur
    (şehir değiştiyse filtresiz başlar)."""
    main = _main()
    payload, _ = main.current_user(voyage_session)
    user_id = int(payload["sub"])
    with main.conn() as db:
        trip = _seyahat(db, trip_id, user_id, degistirecek=True)
        _sehir_gerekli(trip)
        onceki = _son_surum(db, trip_id)
        ayni_sehir = onceki and onceki["sehir_id"] == trip["selected_destination_id"]
        filtre = _filtre_oku(onceki) if ayni_sehir else rf.filtre_bos()
        saat = (data.hours_per_day if data else None) or filtre["gunluk_saat"] \
            or (onceki["gunluk_saat"] if ayni_sehir else None) or VARSAYILAN_SAAT
        if data and data.hours_per_day:
            filtre["gunluk_saat"] = data.hours_per_day
        rota = _hesapla_ve_kaydet(db, trip, user_id, filtre, saat, None)
    return {"itinerary": rota}


@router.post("/trips/{trip_id}/itinerary/istek")
def rota_istegi(
    data: IstekGirdisi,
    request: Request,
    trip_id: int = Path(gt=0),
    voyage_session: str | None = Cookie(default=None),
):
    main = _main()
    payload, email = main.current_user(voyage_session)
    main.enforce_rate_limit(request, "ai_rota", email, ip_limit=40, account_limit=20)
    with main.conn() as db:
        return rota_istegini_uygula(db, trip_id, int(payload["sub"]), data.message)


@router.post("/trips/{trip_id}/itinerary/surum/{version}/geri-yukle", status_code=201)
def surumu_geri_yukle(
    trip_id: int = Path(gt=0),
    version: int = Path(ge=1),
    voyage_session: str | None = Cookie(default=None),
):
    """Eski bir sürüme dön: o sürümün filtresiyle yeni bir sürüm oluşturulur
    (geçmiş silinmez)."""
    main = _main()
    payload, _ = main.current_user(voyage_session)
    user_id = int(payload["sub"])
    with main.conn() as db:
        trip = _seyahat(db, trip_id, user_id, degistirecek=True)
        _sehir_gerekli(trip)
        eski = db.execute(
            """SELECT version, sehir_id, gunluk_saat, user_request_filter
               FROM itineraries WHERE trip_id = %s AND version = %s""",
            (trip_id, version),
        ).fetchone()
        if not eski:
            raise HTTPException(404, "Bu sürüm bulunamadı.")
        if eski["sehir_id"] != trip["selected_destination_id"]:
            raise HTTPException(409, "Bu sürüm başka bir şehir için; şehri değiştirdiğin için geri yüklenemez.")
        filtre = _filtre_oku(eski)
        rota = _hesapla_ve_kaydet(db, trip, user_id, filtre, eski["gunluk_saat"],
                                  f"Sürüm {version} geri yüklendi")
    return {"itinerary": rota}
