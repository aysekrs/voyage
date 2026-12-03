"""7. hafta (Ayşe Kıraş): baştan sona test.

Bir kullanıcının yolculuğu, sitenin kullandığı API üzerinden adım adım:
seyahat oluştur (şehirsiz) -> öneriler hesaplanır -> maliyet kontrolü ->
şehir seçilir -> rota oluşur -> uçuş kaydedilir -> öneriler "eski" olur ->
yeniden hesaplanınca kaydedilen uçuş kullanılır -> özet -> silme.

Gerçek veritabanını kullanır (backend/.env), internet gerekmez: kur servisi
yedek kurlarla çalıştırılır. Veritabanı yoksa atlanır.

Çalıştırma (backend klasöründe, Docker açıkken):
    py -m pytest tests/test_uctan_uca.py -v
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

KALEMLER = ("flight_cost", "accommodation_cost", "food_cost", "activity_cost", "local_transport_cost")


@pytest.fixture(scope="module")
def yolculuk():
    """Testler sırayla aynı seyahat üzerinde ilerler; durum bu sözlükte taşınır."""
    import kur_servisi
    import main
    from fastapi.testclient import TestClient

    # İnternete gitme: devre kesik, yedek kurlar kullanılır
    kur_servisi.servis.onbellegi_temizle()
    kur_servisi.servis._devre_acik_bitis = float("inf")

    istemci = TestClient(main.app)
    istemci.__enter__()
    with main.conn() as db:
        kisi = kullanici_ac(main, db, "yolcu")
        db.commit()
        kalkis = havalimani_kodu(db)
    istemci.cookies.set("voyage_session", kisi["cerez"])

    durum = {"istemci": istemci, "kalkis": kalkis}
    yield durum

    if durum.get("trip_id"):
        istemci.delete(f"/trips/{durum['trip_id']}")
    istemci.__exit__(None, None, None)
    gecici_kullanicilari_sil(main)
    kur_servisi.servis.onbellegi_temizle()


def test_1_sehirsiz_seyahat_taslak_olarak_olusur(yolculuk):
    baslangic = date.today() + timedelta(days=45)
    cevap = yolculuk["istemci"].post("/trips", json={
        "title": "Uçtan uca test",
        "destination": None,
        "start_date": baslangic.isoformat(),
        "end_date": (baslangic + timedelta(days=3)).isoformat(),
        "origin_city": "İstanbul",
        "origin_airport_code": yolculuk["kalkis"],
        "budget_try": 60000,
        "people_count": 2,
        "nature_weight": 10,
        "food_weight": 30,
        "history_weight": 50,
        "nightlife_weight": 10,
    })
    assert cevap.status_code == 201, cevap.text
    seyahat = cevap.json()
    assert seyahat["status"] == "taslak"
    assert seyahat["selected_destination_id"] is None
    yolculuk["trip_id"] = seyahat["id"]


def test_2_oneriler_hesaplanir_ve_maliyet_tutarli(yolculuk):
    t = yolculuk["trip_id"]
    cevap = yolculuk["istemci"].post(f"/trips/{t}/options")
    assert cevap.status_code == 200, cevap.text
    veri = cevap.json()
    oneriler = veri["options"]
    assert len(oneriler) >= 3, "en az birkaç şehir önerilmeli"
    assert veri["stale"] is False

    for o in oneriler:
        parcalar = sum(float(o[k]) for k in KALEMLER)
        assert abs(parcalar - float(o["total_cost"])) < 0.05, f"{o['city']}: toplam parçalara eşit değil"
        assert abs(60000 - float(o["total_cost"]) - float(o["remaining_budget"])) < 0.05
        assert 0 <= float(o["overall_score"]) <= 100
        # Kayıtlı uçuş/otel yok: fiyatlar tahmini
        assert o["flight_source"] == "tahmini"
        assert o["accommodation_source"] == "tahmini"
        assert float(o["flight_cost"]) > 0 and float(o["accommodation_cost"]) > 0

    puanlar = [float(o["overall_score"]) for o in oneriler]
    assert puanlar == sorted(puanlar, reverse=True), "öneriler genel puana göre sıralı gelmeli"
    yolculuk["secilen"] = oneriler[0]


def test_3_sehir_secilince_planlandi_olur(yolculuk):
    t, o = yolculuk["trip_id"], yolculuk["secilen"]
    cevap = yolculuk["istemci"].post(f"/trips/{t}/options/{o['id']}/select")
    assert cevap.status_code == 200, cevap.text
    seyahat = yolculuk["istemci"].get(f"/trips/{t}").json()
    assert seyahat["selected_destination_id"] == o["destination_id"]
    assert seyahat["status"] == "planlandı"


def test_4_rota_gun_sayisi_kadar_olusur(yolculuk):
    t = yolculuk["trip_id"]
    cevap = yolculuk["istemci"].post(f"/trips/{t}/itinerary", json={"hours_per_day": 8})
    assert cevap.status_code == 201, cevap.text
    gunler = cevap.json()["itinerary"]["itinerary"]
    assert len(gunler) == 4  # 3 gece = 4 gün
    assert sum(len(g["places"]) for g in gunler) > 0, "rotada en az bir yer olmalı"


def test_5_ucus_kaydedilince_oneriler_eskir(yolculuk):
    t, o = yolculuk["trip_id"], yolculuk["secilen"]
    for yon, fiyat in (("outbound", "1000.00"), ("return", "1200.00")):
        cevap = yolculuk["istemci"].post(f"/trips/{t}/flights", json={
            "destination_id": o["destination_id"], "direction": yon, "airline": "Test Havayolu",
            "price_per_person": fiyat, "currency": "TRY", "data_source": "mock",
        })
        assert cevap.status_code == 201, cevap.text
    assert yolculuk["istemci"].get(f"/trips/{t}/options").json()["stale"] is True


def test_6_yeniden_hesapta_kaydedilen_ucus_kullanilir(yolculuk):
    t, o = yolculuk["trip_id"], yolculuk["secilen"]
    oneriler = yolculuk["istemci"].post(f"/trips/{t}/options").json()["options"]
    ayni = next(x for x in oneriler if x["destination_id"] == o["destination_id"])
    assert ayni["flight_source"] == "kayitli"
    assert float(ayni["flight_cost"]) == pytest.approx((1000 + 1200) * 2)
    assert ayni["is_selected"] is True, "seçim yeniden hesaplamada korunmalı"


def test_7_ozet_her_seyi_bir_arada_verir(yolculuk):
    t = yolculuk["trip_id"]
    ozet = yolculuk["istemci"].get(f"/trips/{t}/summary").json()
    assert ozet["trip"]["status"] == "planlandı"
    assert ozet["option"] is not None
    assert {u["direction"] for u in ozet["flights"]} == {"outbound", "return"}
    assert len(ozet["members"]) == 1


def test_7b_hesabi_olmayan_arkadas_misafir_olarak_eklenir(yolculuk):
    """Kişi B'nin masraf modülü: hesabı olmayan arkadaş sadece adıyla eklenir.
    (Bazı veritabanlarındaki eski role kuralı 'guest'i reddediyordu.)"""
    t = yolculuk["trip_id"]
    cevap = yolculuk["istemci"].post(f"/trips/{t}/guests", json={"display_name": "Burak"})
    assert cevap.status_code == 201, cevap.text
    uyeler = yolculuk["istemci"].get(f"/trips/{t}/members").json()["members"]
    misafir = [u for u in uyeler if u["is_guest"]]
    assert [u["display_name"] for u in misafir] == ["Burak"]
    assert misafir[0]["role"] == "guest" and misafir[0]["user_id"] is None


def test_8_seyahat_silinince_her_sey_gider(yolculuk):
    t = yolculuk["trip_id"]
    assert yolculuk["istemci"].delete(f"/trips/{t}").status_code in (200, 204)
    assert yolculuk["istemci"].get(f"/trips/{t}").status_code == 404
    assert yolculuk["istemci"].get(f"/trips/{t}/options").status_code == 404
    yolculuk["trip_id"] = None
