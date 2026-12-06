"""8. hafta (Ayşe Kıraş): eksik API testleri.

Önceki haftalarda yazılan ama sadece elle denenen uç noktalar: favori şehirler,
katılımcı ekleme/çıkarma kuralları, seyahat durumunu elle değiştirme, panel
sayıları ve yazdırılabilir özet. Gerçek veritabanını kullanır (backend/.env);
veritabanı yoksa atlanır. Geçici kullanıcılar ve seyahatler test sonunda silinir.

Çalıştırma (backend klasöründe):  python -m pytest tests/test_seyahat_api.py -v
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


def _govde(kalkis, sehir=None, gun_sonra=30, gece=3):
    baslangic = date.today() + timedelta(days=gun_sonra)
    return {
        "title": "API testi",
        "destination": sehir,
        "start_date": baslangic.isoformat(),
        "end_date": (baslangic + timedelta(days=gece)).isoformat(),
        "origin_city": "İstanbul",
        "origin_airport_code": kalkis,
        "budget_try": 30000,
        "people_count": 2,
        "nature_weight": 25, "food_weight": 25, "history_weight": 25, "nightlife_weight": 25,
    }


@pytest.fixture(scope="module")
def ortam():
    import main
    from fastapi.testclient import TestClient

    sahip_istemci = TestClient(main.app)
    sahip_istemci.__enter__()
    diger_istemci = TestClient(main.app)
    with main.conn() as db:
        sahip = kullanici_ac(main, db, "api-sahip")
        diger = kullanici_ac(main, db, "api-diger")
        db.commit()
        kalkis = havalimani_kodu(db)
        sehir = db.execute(
            "SELECT sehir_id, ad FROM sehirler WHERE havalimani_kodu IS DISTINCT FROM %s "
            "ORDER BY sehir_id LIMIT 1", (kalkis,)
        ).fetchone()
    sahip_istemci.cookies.set("voyage_session", sahip["cerez"])
    diger_istemci.cookies.set("voyage_session", diger["cerez"])

    yield {"sahip": sahip_istemci, "diger": diger_istemci, "sahip_k": sahip, "diger_k": diger,
           "kalkis": kalkis, "sehir": sehir}

    for istemci in (sahip_istemci, diger_istemci):
        for s in istemci.get("/trips").json().get("trips", []):
            istemci.delete(f"/trips/{s['id']}")
    sahip_istemci.__exit__(None, None, None)
    gecici_kullanicilari_sil(main)


# ---------------------------------------------------------------- favoriler

def test_favori_ekle_listele_cikar(ortam):
    s, sehir_id = ortam["sahip"], ortam["sehir"]["sehir_id"]
    assert s.get("/favorites").json() == []
    assert s.post(f"/favorites/{sehir_id}").status_code == 201
    assert s.post(f"/favorites/{sehir_id}").status_code == 201, "iki kez eklemek hata vermemeli"
    liste = s.get("/favorites").json()
    assert [f["destination_id"] for f in liste] == [sehir_id], "aynı şehir iki kez listelenmemeli"
    assert liste[0]["city"] == ortam["sehir"]["ad"]
    assert ortam["diger"].get("/favorites").json() == [], "favoriler kişiye özel"
    assert s.delete(f"/favorites/{sehir_id}").status_code == 200
    assert s.get("/favorites").json() == []


def test_olmayan_sehir_favoriye_eklenemez(ortam):
    assert ortam["sahip"].post("/favorites/999999").status_code == 404


def test_oturumsuz_favori_yok(ortam):
    import main
    from fastapi.testclient import TestClient

    assert TestClient(main.app).get("/favorites").status_code == 401


# ---------------------------------------------------------------- durum

def test_sehirsiz_seyahat_planlandi_yapilamaz(ortam):
    s = ortam["sahip"]
    seyahat = s.post("/trips", json=_govde(ortam["kalkis"])).json()
    assert seyahat["status"] == "taslak"
    cevap = s.patch(f"/trips/{seyahat['id']}/status", json={"status": "planlandı"})
    assert cevap.status_code in (400, 409, 422)


def test_sehirli_seyahat_planlandi_baslar_ve_elle_degisir(ortam):
    s = ortam["sahip"]
    seyahat = s.post("/trips", json=_govde(ortam["kalkis"], ortam["sehir"]["ad"])).json()
    assert seyahat["status"] == "planlandı"
    cevap = s.patch(f"/trips/{seyahat['id']}/status", json={"status": "taslak"})
    assert cevap.status_code == 200
    assert s.get(f"/trips/{seyahat['id']}").json()["status"] == "taslak"
    gecersiz = s.patch(f"/trips/{seyahat['id']}/status", json={"status": "uçuyor"})
    assert gecersiz.status_code == 422


# ---------------------------------------------------------------- panel

def test_panel_sayilari(ortam):
    import main
    from fastapi.testclient import TestClient

    # Yeni bir kullanıcının panelini temiz başlat
    with main.conn() as db:
        kisi = kullanici_ac(main, db, "panel")
        db.commit()
    istemci = TestClient(main.app)
    istemci.cookies.set("voyage_session", kisi["cerez"])
    bos = istemci.get("/dashboard").json()
    assert bos["stats"]["total"] == 0 and bos["next_trip"] is None

    yakin = istemci.post("/trips", json=_govde(ortam["kalkis"], ortam["sehir"]["ad"], gun_sonra=10)).json()
    istemci.post("/trips", json=_govde(ortam["kalkis"], None, gun_sonra=60))
    panel = istemci.get("/dashboard").json()
    assert panel["stats"]["total"] == 2
    assert panel["stats"]["draft"] == 1 and panel["stats"]["planned"] == 1
    assert panel["next_trip"]["id"] == yakin["id"], "en yakın tarihli seyahat sıradaki olmalı"
    for s in istemci.get("/trips").json()["trips"]:
        istemci.delete(f"/trips/{s['id']}")


# ---------------------------------------------------------------- katılımcılar

def test_katilimci_kurallari(ortam):
    s, d = ortam["sahip"], ortam["diger"]
    seyahat = s.post("/trips", json=_govde(ortam["kalkis"], ortam["sehir"]["ad"])).json()
    t = seyahat["id"]

    assert s.post(f"/trips/{t}/members", json={"email": "kimse-yok@example.test"}).status_code == 404
    eklendi = s.post(f"/trips/{t}/members", json={"email": ortam["diger_k"]["email"].upper()})
    assert eklendi.status_code == 201, "e-posta büyük/küçük harf duyarsız olmalı"
    assert s.post(f"/trips/{t}/members", json={"email": ortam["diger_k"]["email"]}).status_code == 409

    # Eklenen kişi seyahati kendi listesinde görür
    assert any(x["id"] == t for x in d.get("/trips").json()["trips"])
    uyeler = d.get(f"/trips/{t}/members").json()
    assert uyeler["my_role"] == "member" and len(uyeler["members"]) == 2

    # Sahip çıkarılamaz
    assert s.delete(f"/trips/{t}/members/{ortam['sahip_k']['id']}").status_code == 422
    # Katılımcı kendisi ayrılabilir, sonra seyahati göremez
    assert d.delete(f"/trips/{t}/members/{ortam['diger_k']['id']}").status_code == 200
    assert d.get(f"/trips/{t}").status_code == 404


# ---------------------------------------------------------------- özet

def test_ozet_sehirsiz_seyahatte_de_calisir(ortam):
    s = ortam["sahip"]
    seyahat = s.post("/trips", json=_govde(ortam["kalkis"])).json()
    ozet = s.get(f"/trips/{seyahat['id']}/summary").json()
    assert ozet["trip"]["title"] == "API testi"
    assert ozet["option"] is None and ozet["flights"] == [] and ozet["accommodation"] is None
    assert [m["role"] for m in ozet["members"]] == ["owner"]
