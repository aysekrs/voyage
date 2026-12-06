"""8. hafta (Nazlıcan Akpınar): AI asistanın onay kartı seyahati gerçekten oluşturuyor mu?

7. haftada A'nın POST /trips koduna (create_trip) hız sınırı için `request`
parametresi eklenince, asistanın onay ucu onu eski şekilde çağırdığı için
"Onayla ve seyahati oluştur" sessizce başarısız oluyordu. Bu test o yolu korur.

Gerçek veritabanını kullanır (backend/.env). Veritabanı yoksa atlanır.

Çalıştırma (backend klasöründe, Docker açıkken):
    python -m pytest tests/test_ai_onay_api.py -v
"""
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from veritabani_ortak import (  # noqa: E402
    gecici_kullanicilari_sil, havalimani_kodu, kullanici_ac, veritabani_var_mi,
)

pytestmark = pytest.mark.skipif(
    not veritabani_var_mi(),
    reason="Veritabanına ulaşılamadı (Docker açık mı, .env'de DATABASE_URL var mı?)",
)


@pytest.fixture(scope="module")
def istemci():
    import main
    from fastapi.testclient import TestClient

    api = TestClient(main.app)
    api.__enter__()
    with main.conn() as db:
        kisi = kullanici_ac(main, db, "aionay")
        db.commit()
        kod = havalimani_kodu(db)
    api.cookies.set("voyage_session", kisi["cerez"])
    api.kalkis = kod
    yield api
    api.__exit__(None, None, None)
    gecici_kullanicilari_sil(main)


def _kart(istemci, **degisen):
    gidis = date.today() + timedelta(days=60)
    kart = {
        "origin_city": "İstanbul",
        "origin_airport_code": istemci.kalkis,
        "destination": None,
        "start_date": gidis.isoformat(),
        "end_date": (gidis + timedelta(days=3)).isoformat(),
        "budget_try": 50000,
        "people_count": 2,
        "nature_weight": 0,
        "food_weight": 100,
        "history_weight": 0,
        "nightlife_weight": 0,
    }
    return kart | degisen


def test_onay_seyahati_olusturur_ve_listede_gorunur(istemci):
    cevap = istemci.post("/ai/onayla", json=_kart(istemci))
    assert cevap.status_code == 201, cevap.text
    seyahat = cevap.json()["trip"]
    assert seyahat["id"] > 0

    liste = istemci.get("/trips").json()
    liste = liste.get("trips", liste) if isinstance(liste, dict) else liste
    assert seyahat["id"] in [s["id"] for s in liste], "oluşan seyahat Seyahatlerim'de görünmeli"
    istemci.delete(f"/trips/{seyahat['id']}")


def test_eksik_kart_reddedilir(istemci):
    cevap = istemci.post("/ai/onayla", json=_kart(istemci, budget_try=None))
    assert cevap.status_code == 422
    assert "bütçe" in cevap.json()["detail"].lower()
