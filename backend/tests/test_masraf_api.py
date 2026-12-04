"""8. hafta (Nazlıcan Akpınar): ortak masraf modülü, API üzerinden baştan sona.

Seyahat -> misafir ekle -> eşit ve özel bölünmüş masraflar -> bakiyeler ve
sadeleştirilmiş borçlar -> "ödendi" işareti -> silme kuralları -> seyahat silinince
masrafların da gitmesi. Hesap mantığının saf testleri test_masraf.py'de.

Gerçek veritabanını kullanır (backend/.env), internet gerekmez: kur servisi
yedek kurlarla çalıştırılır. Veritabanı yoksa atlanır.

Çalıştırma (backend klasöründe, Docker açıkken):
    py -m pytest tests/test_masraf_api.py -v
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
def ortam():
    import kur_servisi
    import main
    from fastapi.testclient import TestClient

    kur_servisi.servis.onbellegi_temizle()
    kur_servisi.servis._devre_acik_bitis = float("inf")

    istemci = TestClient(main.app)
    istemci.__enter__()
    with main.conn() as db:
        kisi = kullanici_ac(main, db, "masraf")
        db.commit()
        kalkis = havalimani_kodu(db)
    istemci.cookies.set("voyage_session", kisi["cerez"])

    baslangic = date.today() + timedelta(days=30)
    cevap = istemci.post("/trips", json={
        "title": "Masraf testi",
        "destination": None,
        "start_date": baslangic.isoformat(),
        "end_date": (baslangic + timedelta(days=2)).isoformat(),
        "origin_city": "İstanbul",
        "origin_airport_code": kalkis,
        "budget_try": 30000,
        "people_count": 3,
        "nature_weight": 25,
        "food_weight": 25,
        "history_weight": 25,
        "nightlife_weight": 25,
    })
    assert cevap.status_code == 201, cevap.text
    durum = {"istemci": istemci, "trip_id": cevap.json()["id"]}
    yield durum

    if durum.get("trip_id"):
        istemci.delete(f"/trips/{durum['trip_id']}")
    istemci.__exit__(None, None, None)
    gecici_kullanicilari_sil(main)
    kur_servisi.servis.onbellegi_temizle()


def _yol(ortam, ek=""):
    return f"/trips/{ortam['trip_id']}{ek}"


def test_1_bos_ozet_ve_kisi_sayisi_uyarisi(ortam):
    veri = ortam["istemci"].get(_yol(ortam, "/expenses")).json()
    assert veri["expenses"] == [] and veri["total_try"] == 0
    assert len(veri["members"]) == 1  # seyahati açan kişi
    assert veri["warning"], "3 kişilik seyahatte 1 üye varken uyarı gelmeli"
    ortam["ben"] = veri["my_member_id"]


def test_2_misafirler_eklenir_ayni_ad_reddedilir(ortam):
    i = ortam["istemci"]
    for ad in ("Ayşe", "Mehmet"):
        assert i.post(_yol(ortam, "/guests"), json={"display_name": ad}).status_code == 201
    assert i.post(_yol(ortam, "/guests"), json={"display_name": "ayşe"}).status_code == 409

    veri = i.get(_yol(ortam, "/expenses")).json()
    adlar = {u["name"]: u["id"] for u in veri["members"]}
    assert {"Ayşe", "Mehmet"} <= set(adlar)
    assert veri["warning"] is None, "3 kişi tamamlanınca uyarı kalkmalı"
    ortam["ayse"], ortam["mehmet"] = adlar["Ayşe"], adlar["Mehmet"]


def test_3_esit_bolunen_masraf_kurusu_kaybetmez(ortam):
    cevap = ortam["istemci"].post(_yol(ortam, "/expenses"), json={
        "description": "Akşam yemeği",
        "category": "yemek",
        "amount": 1000,
        "currency": "TRY",
        "paid_by_member_id": ortam["ben"],
        "split_mode": "esit",
        "member_ids": [ortam["ben"], ortam["ayse"], ortam["mehmet"]],
    })
    assert cevap.status_code == 201, cevap.text
    masraf = cevap.json()["expenses"][0]
    paylar = [p["share_try"] for p in masraf["shares"]]
    assert len(paylar) == 3
    assert round(sum(paylar), 2) == 1000.00, "1000 / 3 bölününce kuruş kaybolmamalı"
    assert max(paylar) - min(paylar) <= 0.01


def test_4_ozel_bolme_toplam_tutmazsa_reddedilir(ortam):
    cevap = ortam["istemci"].post(_yol(ortam, "/expenses"), json={
        "description": "Müze bileti",
        "category": "aktivite",
        "amount": 600,
        "paid_by_member_id": ortam["ayse"],
        "split_mode": "ozel",
        "shares": [{"member_id": ortam["ben"], "amount": 300}, {"member_id": ortam["mehmet"], "amount": 200}],
    })
    assert cevap.status_code == 422, "paylar toplamı (500) tutara (600) eşit değil"


def test_5_bakiyeler_sifirlanir_ve_borclar_sadelesir(ortam):
    cevap = ortam["istemci"].post(_yol(ortam, "/expenses"), json={
        "description": "Müze bileti",
        "category": "aktivite",
        "amount": 600,
        "paid_by_member_id": ortam["ayse"],
        "split_mode": "ozel",
        "shares": [{"member_id": ortam["ben"], "amount": 300}, {"member_id": ortam["mehmet"], "amount": 300}],
    })
    assert cevap.status_code == 201, cevap.text
    veri = cevap.json()
    assert veri["total_try"] == 1600.00

    netler = {b["member_id"]: b["net"] for b in veri["balances"]}
    assert abs(sum(netler.values())) < 0.02, "bakiyelerin toplamı sıfır olmalı"
    assert len(veri["transfers"]) <= len(veri["members"]) - 1, "en fazla n-1 transfer"
    for t in veri["transfers"]:
        assert t["amount_try"] > 0 and t["from_member_id"] != t["to_member_id"]
    ortam["transfer"] = veri["transfers"][0]


def test_6_odendi_isaretlenince_borc_azalir_geri_alinabilir(ortam):
    i, t = ortam["istemci"], ortam["transfer"]
    cevap = i.post(_yol(ortam, "/settlements"), json={
        "debtor_member_id": t["from_member_id"],
        "creditor_member_id": t["to_member_id"],
        "amount_try": t["amount_try"],
    })
    assert cevap.status_code == 201, cevap.text
    veri = cevap.json()
    assert len(veri["settlements"]) == 1
    kalan = [x for x in veri["transfers"]
             if (x["from_member_id"], x["to_member_id"]) == (t["from_member_id"], t["to_member_id"])]
    assert not kalan, "ödenen borç transfer listesinden düşmeli"

    odeme_id = veri["settlements"][0]["id"]
    assert i.delete(_yol(ortam, f"/settlements/{odeme_id}")).status_code == 200
    assert i.get(_yol(ortam, "/expenses")).json()["settlements"] == []


def test_7_masrafi_olan_misafir_cikarilamaz(ortam):
    cevap = ortam["istemci"].delete(_yol(ortam, f"/guests/{ortam['ayse']}"))
    assert cevap.status_code == 409, "masrafı olan kişi silinirse hesap bozulur"


def test_8_masraf_silinir(ortam):
    i = ortam["istemci"]
    masraflar = i.get(_yol(ortam, "/expenses")).json()["expenses"]
    assert i.delete(_yol(ortam, f"/expenses/{masraflar[0]['id']}")).status_code == 200
    assert len(i.get(_yol(ortam, "/expenses")).json()["expenses"]) == len(masraflar) - 1


def test_9_seyahat_silinince_masraflar_da_gider(ortam):
    i = ortam["istemci"]
    assert i.delete(_yol(ortam)).status_code in (200, 204)
    assert i.get(_yol(ortam, "/expenses")).status_code == 404
    ortam["trip_id"] = None
