"""7. hafta (Ayşe Kıraş): başkasının seyahatine erişim testleri.

İki geçici kullanıcı açılır: "sahip" bir seyahat oluşturur, "yabancı" ise
seyahat numarasını bilse bile hiçbir uç noktadan o seyahati göremez,
değiştiremez, silemez. Oturumsuz ve sahte oturumlu istekler de reddedilir.

Bu testler gerçek veritabanını kullanır (backend/.env'deki DATABASE_URL).
Veritabanına ulaşılamazsa testler atlanır (skip). Test bitince geçici
kullanıcılar ve seyahat silinir.

Çalıştırma (backend klasöründe, Docker açıkken):
    py -m pytest tests/test_erisim.py -v
"""
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from veritabani_ortak import (  # noqa: E402
    havalimani_kodu, kullanici_ac, gecici_kullanicilari_sil, veritabani_var_mi,
)

pytestmark = pytest.mark.skipif(
    not veritabani_var_mi(),
    reason="Veritabanına ulaşılamadı (Docker açık mı, .env'de DATABASE_URL var mı?)",
)


@pytest.fixture(scope="module")
def ortam():
    import main
    from fastapi.testclient import TestClient

    istemci = TestClient(main.app)
    istemci.__enter__()  # lifespan (JWT_SECRET kontrolü) çalışsın
    with main.conn() as db:
        sahip = kullanici_ac(main, db, "sahip")
        yabanci = kullanici_ac(main, db, "yabanci")
        katilimci = kullanici_ac(main, db, "katilimci")
        db.commit()
        sehir = db.execute("SELECT ad FROM sehirler ORDER BY sehir_id LIMIT 1").fetchone()
        havalimani = havalimani_kodu(db)

    baslangic = date.today() + timedelta(days=30)
    govde = {
        "title": "Erişim testi seyahati",
        "destination": sehir["ad"] if sehir else None,
        "start_date": baslangic.isoformat(),
        "end_date": (baslangic + timedelta(days=3)).isoformat(),
        "origin_city": "İstanbul",
        "origin_airport_code": havalimani,
        "budget_try": 40000,
        "people_count": 2,
        "nature_weight": 25,
        "food_weight": 25,
        "history_weight": 25,
        "nightlife_weight": 25,
    }
    cevap = istemci.post("/trips", json=govde, headers={"cookie": f"voyage_session={sahip['cerez']}"})
    assert cevap.status_code == 201, cevap.text
    seyahat = cevap.json()
    eklendi = istemci.post(
        f"/trips/{seyahat['id']}/members",
        json={"email": katilimci["email"]},
        headers={"cookie": f"voyage_session={sahip['cerez']}"},
    )
    assert eklendi.status_code == 201, eklendi.text

    yield {
        "main": main,
        "istemci": istemci,
        "sahip": sahip,
        "yabanci": yabanci,
        "katilimci": katilimci,
        "seyahat": seyahat,
        "govde": govde,
    }

    # Temizlik: seyahat (bağlı kayıtlar CASCADE) ve geçici kullanıcılar
    with main.conn() as db:
        db.execute("DELETE FROM trips WHERE id = %s", (seyahat["id"],))
        db.commit()
    gecici_kullanicilari_sil(main)
    istemci.__exit__(None, None, None)


def _istek(ortam, kim, yontem, yol, govde=None):
    baslik = {"cookie": f"voyage_session={ortam[kim]['cerez']}"} if kim else {}
    return ortam["istemci"].request(yontem, yol, json=govde, headers=baslik)


def _seyahat_uc_noktalari(ortam):
    """Seyahate bağlı bütün uç noktalar, geçerli gövdeleriyle.

    Gövdeler geçerli olmalı: yoksa FastAPI 422 döner ve yetki kontrolüne
    hiç gelinmez, test bir şey kanıtlamamış olur."""
    t = ortam["seyahat"]["id"]
    sehir_id = ortam["seyahat"].get("selected_destination_id") or 1
    return [
        ("GET", f"/trips/{t}", None),
        ("PUT", f"/trips/{t}", {**ortam["govde"], "title": "ELE GEÇİRİLDİ"}),
        ("DELETE", f"/trips/{t}", None),
        ("POST", f"/trips/{t}/flights", {
            "destination_id": sehir_id, "direction": "outbound", "airline": "X",
            "price_per_person": "100.00", "currency": "TRY", "data_source": "mock",
        }),
        ("POST", f"/trips/{t}/accommodations", {
            "destination_id": sehir_id, "hotel_name": "X Otel", "nightly_price": "100.00",
            "currency": "TRY", "data_source": "mock",
        }),
        ("GET", f"/trips/{t}/options", None),
        ("POST", f"/trips/{t}/options", None),
        ("POST", f"/trips/{t}/options/1/select", None),
        ("POST", f"/trips/{t}/options/aciklama", None),
        ("PATCH", f"/trips/{t}/status", {"status": "tamamlandı"}),
        ("GET", f"/trips/{t}/members", None),
        ("POST", f"/trips/{t}/members", {"email": ortam["yabanci"]["email"]}),
        ("DELETE", f"/trips/{t}/members/{ortam['sahip']['id']}", None),
        ("GET", f"/trips/{t}/summary", None),
        ("GET", f"/trips/{t}/itinerary", None),
        ("POST", f"/trips/{t}/itinerary", {"hours_per_day": 8}),
        ("POST", f"/trips/{t}/itinerary/istek", {"message": "müzeyi çıkar"}),
        ("POST", f"/trips/{t}/itinerary/surum/1/geri-yukle", None),
        # 7. hafta (Kişi B): ortak masraf
        ("GET", f"/trips/{t}/expenses", None),
        ("POST", f"/trips/{t}/expenses", MASRAF),
        ("PUT", f"/trips/{t}/expenses/1", MASRAF),
        ("DELETE", f"/trips/{t}/expenses/1", None),
        ("POST", f"/trips/{t}/guests", {"display_name": "Ali"}),
        ("DELETE", f"/trips/{t}/guests/1", None),
        ("POST", f"/trips/{t}/settlements", {"debtor_member_id": 1, "creditor_member_id": 2, "amount_try": 5}),
        ("DELETE", f"/trips/{t}/settlements/1", None),
        # 9. hafta (Ayşe): bütçe koçu, grup uzlaştırıcı, fiş okuma
        ("GET", f"/trips/{t}/butce-kocu", None),
        ("GET", f"/trips/{t}/grup-tercihleri", None),
        # Olmayan bir üye: katılımcı kendi tercihini girebilir ama başkasınınkini (burada
        # seyahatte olmayan birinin) giremez; yabancı ve oturumsuz zaten reddedilir.
        ("PUT", f"/trips/{t}/grup-tercihleri", {
            "member_id": 999999999, "nature_weight": 25, "food_weight": 25,
            "history_weight": 25, "nightlife_weight": 25,
        }),
        ("GET", f"/trips/{t}/grup-uzlasma", None),
        ("POST", f"/trips/{t}/expenses/fis-oku", {"gorsel": "data:image/jpeg;base64," + "A" * 40}),
    ]


MASRAF = {
    "description": "Test masrafı", "category": "yemek", "amount": 10, "currency": "TRY",
    "paid_by_member_id": 1, "split_mode": "esit", "member_ids": [1],
}
# Katılımcının yapması NORMAL olan değişiklikler (ortak masraf, misafir, ödeme)
KATILIMCI_YAPABILIR = {
    ("POST", "/expenses"), ("POST", "/guests"), ("POST", "/settlements"),
    # 9. hafta: fiş okuma bir şey kaydetmez, masraf formunu doldurur
    ("POST", "/fis-oku"),
}
UC_NOKTA_SAYISI = 31


# ---------------------------------------------------------------- testler

def test_sahip_kendi_seyahatini_gorur(ortam):
    cevap = _istek(ortam, "sahip", "GET", f"/trips/{ortam['seyahat']['id']}")
    assert cevap.status_code == 200
    assert cevap.json()["title"] == "Erişim testi seyahati"


def test_uygulamadaki_tum_seyahat_uc_noktalari_listede(ortam):
    """Yeni bir seyahat uç noktası eklenip bu teste yazılmazsa test kırmızı yanar."""
    import re

    listedeki = [(m, yol) for m, yol, _ in _seyahat_uc_noktalari(ortam)]
    eksik = []
    for r in ortam["main"].app.routes:
        sablon = getattr(r, "path", "")
        if "{trip_id}" not in sablon:
            continue
        kalip = re.compile("^" + re.sub(r"\\{[^}]+\\}", r"\\d+", re.escape(sablon)) + "$")
        for m in getattr(r, "methods", ()):
            if m != "HEAD" and not any(m == lm and kalip.match(ly) for lm, ly in listedeki):
                eksik.append(f"{m} {sablon}")
    assert not eksik, f"Erişim testine eklenmemiş uç noktalar: {sorted(eksik)}"
    assert len(listedeki) == UC_NOKTA_SAYISI


@pytest.mark.parametrize("sira", range(UC_NOKTA_SAYISI))
def test_yabanci_hicbir_uc_noktaya_erisemez(ortam, sira):
    uc_noktalari = _seyahat_uc_noktalari(ortam)
    if sira >= len(uc_noktalari):
        pytest.skip("liste kısaldı")
    yontem, yol, govde = uc_noktalari[sira]
    cevap = _istek(ortam, "yabanci", yontem, yol, govde)
    assert cevap.status_code in (403, 404), (
        f"{yontem} {yol} yabancıya {cevap.status_code} döndü: {cevap.text[:200]}"
    )


@pytest.mark.parametrize("sira", range(UC_NOKTA_SAYISI))
def test_oturumsuz_istek_reddedilir(ortam, sira):
    uc_noktalari = _seyahat_uc_noktalari(ortam)
    if sira >= len(uc_noktalari):
        pytest.skip("liste kısaldı")
    yontem, yol, govde = uc_noktalari[sira]
    cevap = _istek(ortam, None, yontem, yol, govde)
    assert cevap.status_code == 401, f"{yontem} {yol} oturumsuz {cevap.status_code} döndü"


# Katılımcı seyahati görür ama değiştiremez
DEGISTIREN = {"PUT", "DELETE", "POST", "PATCH"}


def test_katilimci_seyahati_gorebilir(ortam):
    t = ortam["seyahat"]["id"]
    assert _istek(ortam, "katilimci", "GET", f"/trips/{t}").status_code == 200
    assert _istek(ortam, "katilimci", "GET", f"/trips/{t}/summary").status_code == 200


@pytest.mark.parametrize("sira", range(UC_NOKTA_SAYISI))
def test_katilimci_seyahati_degistiremez(ortam, sira):
    uc_noktalari = _seyahat_uc_noktalari(ortam)
    if sira >= len(uc_noktalari):
        pytest.skip("liste kısaldı")
    yontem, yol, govde = uc_noktalari[sira]
    if yontem not in DEGISTIREN:
        pytest.skip("okuma isteği")
    if any(yontem == m and yol.endswith(son) for m, son in KATILIMCI_YAPABILIR):
        pytest.skip("katılımcının yapabildiği bir işlem (ortak masraf)")
    cevap = _istek(ortam, "katilimci", yontem, yol, govde)
    assert cevap.status_code in (403, 404), (
        f"{yontem} {yol} katılımcıya {cevap.status_code} döndü: {cevap.text[:200]}"
    )


def test_sahte_imzali_oturum_reddedilir(ortam):
    import jwt

    main = ortam["main"]
    sahte = jwt.encode(
        {
            "sub": str(ortam["sahip"]["id"]), "jti": "x", "sv": ortam["sahip"]["session_version"],
            "iss": main.JWT_ISSUER, "aud": main.JWT_AUDIENCE,
            "iat": datetime.now(timezone.utc), "nbf": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        },
        "baska-bir-gizli-anahtar-ile-imzalanmis-sahte-oturum",
        algorithm="HS256",
    )
    cevap = ortam["istemci"].get(
        f"/trips/{ortam['seyahat']['id']}", headers={"cookie": f"voyage_session={sahte}"}
    )
    assert cevap.status_code == 401


def test_yabancinin_listesinde_ve_panelinde_gorunmez(ortam):
    t = ortam["seyahat"]["id"]
    liste = _istek(ortam, "yabanci", "GET", "/trips").json()["trips"]
    assert all(s["id"] != t for s in liste)
    panel = _istek(ortam, "yabanci", "GET", "/dashboard").json()
    assert panel["stats"]["total"] == 0


def test_asistan_baskasinin_seyahatinin_rotasini_degistiremez(ortam):
    cevap = _istek(ortam, "yabanci", "POST", "/ai/chat", {
        "message": "rotadan müzeyi çıkar", "trip_id": ortam["seyahat"]["id"],
    })
    assert cevap.status_code in (403, 404)


def test_saldiri_denemelerinden_sonra_seyahat_degismedi(ortam):
    cevap = _istek(ortam, "sahip", "GET", f"/trips/{ortam['seyahat']['id']}")
    assert cevap.status_code == 200, "Seyahat silinmiş olmamalı"
    veri = cevap.json()
    assert veri["title"] == "Erişim testi seyahati"
    uyeler = _istek(ortam, "sahip", "GET", f"/trips/{ortam['seyahat']['id']}/members").json()
    epostalar = {u["email"] for u in uyeler["members"]}
    assert epostalar == {ortam["sahip"]["email"], ortam["katilimci"]["email"]}
