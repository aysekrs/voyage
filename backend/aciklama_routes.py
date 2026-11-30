"""VoyageAI - 6. hafta (Kişi B): şehir açıklamalarının veritabanı ve uç nokta kısmı.

* sablonlari_yaz(): öneriler hesaplanınca trip_options.py çağırır.
* POST /trips/{id}/options/aciklama: ilk şehirlerin açıklamasını LLM ile yeniler.
Açıklama metinleri sonuc_aciklama.py'de üretilir.
"""
from __future__ import annotations

from fastapi import APIRouter, Cookie, HTTPException, Path

from sonuc_aciklama import LLM_SEHIR_SAYISI, llm_aciklamalari, sablon_aciklama

router = APIRouter(tags=["Trip options"])


def _secenekler(db, trip_id: int):
    """Seyahatin önerileri + şehirlerin dört ilgi puanı (boşsa yer kategorilerinden)."""
    return db.execute(
        """
        SELECT o.id, o.destination_id, o.total_cost, o.remaining_budget,
               o.preference_score, o.budget_fit_score, o.overall_score,
               o.flight_cost, o.accommodation_cost, o.food_cost, o.activity_cost,
               o.local_transport_cost,
               s.ad, s.ulke, s.doga_puani, s.yemek_puani, s.tarih_puani, s.gece_hayati_puani,
               COUNT(*) FILTER (WHERE y.kategori = 'doğa') AS doga_sayisi,
               COUNT(*) FILTER (WHERE y.kategori = 'yemek') AS yemek_sayisi,
               COUNT(*) FILTER (WHERE y.kategori = 'tarih') AS tarih_sayisi,
               COUNT(*) FILTER (WHERE y.kategori = 'gece_hayati') AS gece_sayisi
        FROM trip_options o
        JOIN sehirler s ON s.sehir_id = o.destination_id
        LEFT JOIN yerler y ON y.sehir_id = s.sehir_id
        WHERE o.trip_id = %s
        GROUP BY o.id, s.sehir_id
        ORDER BY o.overall_score DESC, o.total_cost ASC
        """,
        (trip_id,),
    ).fetchall()


def _agirliklar(db, trip_id: int) -> dict:
    tp = db.execute(
        """SELECT nature_weight, food_weight, history_weight, nightlife_weight
           FROM trip_preferences WHERE trip_id = %s""",
        (trip_id,),
    ).fetchone() or {}
    return {
        "nature": tp.get("nature_weight") or 0,
        "food": tp.get("food_weight") or 0,
        "history": tp.get("history_weight") or 0,
        "nightlife": tp.get("nightlife_weight") or 0,
    }


def _puanlar(satir) -> dict:
    from trip_options import _sehir_puanlari  # A'nın puan kuralı aynen kullanılsın
    return _sehir_puanlari(satir)


def sablonlari_yaz(db, trip_id: int) -> None:
    """trip_options hesaplandıktan hemen sonra çağrılır (trip_options.py)."""
    agirliklar = _agirliklar(db, trip_id)
    satirlar = _secenekler(db, trip_id)
    for sira, s in enumerate(satirlar, 1):
        metin = sablon_aciklama(
            s["ad"], agirliklar, _puanlar(s), s["total_cost"], s["remaining_budget"],
            s["overall_score"], sira, len(satirlar),
        )
        db.execute(
            "UPDATE trip_options SET ai_explanation = %s, ai_explanation_source = 'kural' WHERE id = %s",
            (metin, s["id"]),
        )


@router.post("/trips/{trip_id}/options/aciklama")
def aciklamalari_iyilestir(
    trip_id: int = Path(gt=0),
    voyage_session: str | None = Cookie(default=None),
):
    """İlk LLM_SEHIR_SAYISI şehrin açıklamasını LLM ile yeniden yazar."""
    import main
    payload, _ = main.current_user(voyage_session)
    with main.conn() as db:
        sahip = db.execute(
            """SELECT t.budget_try FROM trips t
               JOIN trip_members tm ON tm.trip_id = t.id AND tm.user_id = %s AND tm.role = 'owner'
               WHERE t.id = %s""",
            (int(payload["sub"]), trip_id),
        ).fetchone()
        if not sahip:
            raise HTTPException(404, "Seyahat bulunamadı veya yetkiniz yok.")
        agirliklar = _agirliklar(db, trip_id)
        satirlar = _secenekler(db, trip_id)[:LLM_SEHIR_SAYISI]

    # LLM çağrısı uzun sürebilir: veritabanı bağlantısı açık beklemesin
    yeni = llm_aciklamalari(agirliklar, sahip["budget_try"], satirlar, _puanlar)

    if yeni:
        with main.conn() as db:
            for oid, metin in yeni.items():
                db.execute(
                    """UPDATE trip_options SET ai_explanation = %s, ai_explanation_source = 'llm'
                       WHERE id = %s AND trip_id = %s""",
                    (metin, oid, trip_id),
                )
    return {
        "source": "llm" if yeni else "kural",
        "explanations": [{"id": oid, "ai_explanation": m, "ai_explanation_source": "llm"}
                         for oid, m in yeni.items()],
    }
