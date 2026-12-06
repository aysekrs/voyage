"""VoyageAI - Kişi B: şehir için günlük gezi rotası.

GET /destinations/{id}/route  -> rotayı hesaplar (kaydetmez)

Hafta 3-4: Nearest Neighbor + 2-opt, bölgeye göre gün bölme, yol süresi tahmini
(rota_planlayici.py).
Hafta 6: rota_uret() bir filtre alabilir ("müze yerine kafe" -> rota_filtre.py).
Seyahate bağlı, kaydedilen ve sürümlenen rota için bkz. itinerary_routes.py.
"""
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError

from database import SessionLocal
from city_models import Sehir, Yer
from rota_planlayici import rota_hesapla

router = APIRouter()

@router.get("/destinations/{destination_id}/route")
def get_destination_route(
    destination_id: int,
    # Annotated kullanılıyor: fonksiyon Python'dan doğrudan çağrılınca
    # (trip_options.py) varsayılanlar gerçek değerler olsun, Query nesnesi değil.
    days: Annotated[int, Query(ge=1, le=7)] = 3,
    hours_per_day: Annotated[int, Query(ge=1, le=12)] = 5,
    include_candidates: Annotated[bool, Query(description="Yalnizca test: aday koordinatlari kullan")] = False,
):
    return rota_uret(destination_id, days, hours_per_day, include_candidates=include_candidates)


def _yerleri_oku(destination_id: int, include_candidates: bool):
    db = SessionLocal()
    try:
        sehir = db.get(Sehir, destination_id)
        if sehir is None:
            raise HTTPException(status_code=404, detail="Sehir bulunamadi.")
        yerler = db.execute(
            select(Yer).where(Yer.sehir_id == destination_id).order_by(Yer.yer_id)
        ).scalars().all()

        adaylar = {}
        if include_candidates:
            # Yalnizca koordinat adayi oku; veritabanina YAZMA.
            try:
                rows = db.execute(text("""
                    SELECT k.yer_id, k.enlem, k.boylam
                    FROM koordinat_adaylari k
                    JOIN yerler y ON y.yer_id = k.yer_id
                    WHERE y.sehir_id = :sehir_id
                      AND k.enlem BETWEEN -90 AND 90
                      AND k.boylam BETWEEN -180 AND 180
                """), {"sehir_id": destination_id}).all()
            except SQLAlchemyError:
                raise HTTPException(400, "Bu veritabaninda koordinat_adaylari tablosu yok.")
            adaylar = {row.yer_id: (row.enlem, row.boylam) for row in rows}

        sayac = {"koordinatsiz": 0, "suresiz": 0, "aday": 0}
        uygun = []
        for yer in yerler:
            if yer.fiyat_turu == "kapali":
                continue  # kalıcı olarak kapanmış yer (ör. Paris AP-HP müzesi)
            lat, lon = yer.enlem, yer.boylam
            gecerli = lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180
            aday_mi = False
            if not gecerli and include_candidates and yer.yer_id in adaylar:
                lat, lon = adaylar[yer.yer_id]
                aday_mi = gecerli = True
            if not gecerli:
                sayac["koordinatsiz"] += 1
                continue
            if yer.ziyaret_suresi is None or yer.ziyaret_suresi <= 0:
                sayac["suresiz"] += 1
                continue
            sayac["aday"] += aday_mi
            uygun.append({
                "id": yer.yer_id,
                "ad": yer.ad,
                "kategori": yer.kategori,
                "lat": lat,
                "lon": lon,
                "ziyaret_suresi": yer.ziyaret_suresi,
                "coordinate_status": "ADAY_DOGRULANMADI" if aday_mi else "ANA_TABLO",
            })
        return {"ad": sehir.ad, "ulke": sehir.ulke}, uygun, sayac
    finally:
        db.close()


def rota_uret(destination_id: int, days: int, hours_per_day: int,
              filtre: dict | None = None, include_candidates: bool = False) -> dict:
    """Rotayı hesaplar. filtre verilirse (bkz. rota_filtre.py) önce yerler süzülür."""
    sehir, uygun_yerler, sayac = _yerleri_oku(destination_id, include_candidates)
    return rota_hesapla(sehir, uygun_yerler, sayac, destination_id, days, hours_per_day,
                        filtre, include_candidates)
