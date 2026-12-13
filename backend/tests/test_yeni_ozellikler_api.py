"""9. hafta (Ayşe Kıraş): bütçe koçu, grup uzlaştırıcı ve fiş okuma uç noktaları.

Gerçek veritabanını kullanır (backend/.env); veritabanı yoksa atlanır.
LLM anahtarı olmadan da çalışır: metinler şablondan gelir.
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
    import main
    from fastapi.testclient import TestClient

    sahip = TestClient(main.app)
    sahip.__enter__()
    katilimci = TestClient(main.app)
    with main.conn() as db:
        k_sahip = kullanici_ac(main, db, "ozellik-sahip")
        k_katilimci = kullanici_ac(main, db, "ozellik-katilimci")
        db.commit()
        kalkis = havalimani_kodu(db)
    sahip.cookies.set("voyage_session", k_sahip["cerez"])
    katilimci.cookies.set("voyage_session", k_katilimci["cerez"])

    baslangic = date.today() + timedelta(days=40)
    seyahat = sahip.post("/trips", json={
        "title": "Grup testi", "destination": None,
        "start_date": baslangic.isoformat(), "end_date": (baslangic + timedelta(days=3)).isoformat(),
        "origin_city": "İstanbul", "origin_airport_code": kalkis,
        # Bilerek çok düşük bütçe: bütün şehirler bütçeyi aşsın
        "budget_try": 1000, "people_count": 3,
        "nature_weight": 25, "food_weight": 25, "history_weight": 25, "nightlife_weight": 25,
    }).json()
    t = seyahat["id"]
    assert sahip.post(f"/trips/{t}/members", json={"email": k_katilimci["email"]}).status_code == 201
    assert sahip.post(f"/trips/{t}/guests", json={"display_name": "Ali"}).status_code in (200, 201)

    yield {"sahip": sahip, "katilimci": katilimci, "t": t, "main": main}

    sahip.delete(f"/trips/{t}")
    sahip.__exit__(None, None, None)
    gecici_kullanicilari_sil(main)


def _uyeler(istemci, t):
    cevap = istemci.get(f"/trips/{t}/grup-tercihleri")
    assert cevap.status_code == 200, cevap.text
    return cevap.json()


def _tercih(member_id, doga=0, yemek=0, tarih=0, gece=0, persona=None):
    return {"member_id": member_id, "nature_weight": doga, "food_weight": yemek,
            "history_weight": tarih, "nightlife_weight": gece, "persona": persona}


# ---------------------------------------------------------------- öneriler hesaplanmadan

def test_oneriler_yokken_409(ortam):
    s, t = ortam["sahip"], ortam["t"]
    assert s.get(f"/trips/{t}/butce-kocu").status_code == 409
    assert s.get(f"/trips/{t}/grup-uzlasma").status_code == 409


# ---------------------------------------------------------------- grup tercihleri

def test_herkes_listede_ve_yetkiler_dogru(ortam):
    veri = _uyeler(ortam["sahip"], ortam["t"])
    assert veri["my_role"] == "owner"
    assert len(veri["members"]) == 3  # sahip, katılımcı, misafir Ali
    assert all(u["duzenleyebilirim"] for u in veri["members"]), "sahip herkesinkini girebilir"
    assert all(u["agirliklar"] is None for u in veri["members"])

    k = _uyeler(ortam["katilimci"], ortam["t"])
    benim = [u for u in k["members"] if u["duzenleyebilirim"]]
    assert [u["member_id"] for u in benim] == [k["my_member_id"]], "katılımcı sadece kendininkini"


def test_tercih_kaydetme_kurallari(ortam):
    s, kt, t = ortam["sahip"], ortam["katilimci"], ortam["t"]
    uyeler = {u["role"] if not u["is_guest"] else "misafir": u for u in _uyeler(s, t)["members"]}
    sahip_id = uyeler["owner"]["member_id"]
    katilimci_id = next(u["member_id"] for u in _uyeler(s, t)["members"]
                        if u["role"] != "owner" and not u["is_guest"])
    misafir_id = uyeler["misafir"]["member_id"]

    # Toplam 100 değilse 422
    assert s.put(f"/trips/{t}/grup-tercihleri", json=_tercih(sahip_id, tarih=50)).status_code == 422
    # Sahip kendi ve misafirin tercihini girer
    assert s.put(f"/trips/{t}/grup-tercihleri", json=_tercih(sahip_id, tarih=100, persona="Kültür Kâşifi")).status_code == 200
    assert s.put(f"/trips/{t}/grup-tercihleri", json=_tercih(misafir_id, doga=100)).status_code == 200
    # Katılımcı kendi tercihini girer, sahibinkini değiştiremez
    assert kt.put(f"/trips/{t}/grup-tercihleri", json=_tercih(katilimci_id, gece=100)).status_code == 200
    assert kt.put(f"/trips/{t}/grup-tercihleri", json=_tercih(sahip_id, gece=100)).status_code == 403
    # Güncelleme üzerine yazar
    assert s.put(f"/trips/{t}/grup-tercihleri", json=_tercih(sahip_id, tarih=80, yemek=20)).status_code == 200

    tercihler = {u["member_id"]: u for u in _uyeler(s, t)["members"]}
    assert tercihler[sahip_id]["agirliklar"] == {"nature": 0, "food": 20, "history": 80, "nightlife": 0}
    assert tercihler[sahip_id]["persona"] is None
    assert tercihler[katilimci_id]["agirliklar"]["nightlife"] == 100


# ---------------------------------------------------------------- öneriler hesaplandıktan sonra

def test_oneriler_hesaplanir(ortam):
    cevap = ortam["sahip"].post(f"/trips/{ortam['t']}/options")
    assert cevap.status_code == 200, cevap.text
    assert cevap.json()["options"]


def test_grup_uzlasma(ortam):
    cevap = ortam["katilimci"].get(f"/trips/{ortam['t']}/grup-uzlasma")
    assert cevap.status_code == 200, cevap.text
    sonuc = cevap.json()
    assert len(sonuc["onerilen"]["uyeler"]) == 3
    assert sonuc["tercihi_olmayanlar"] == []
    assert sonuc["metin"]
    # Önerilen şehir, en az memnun kişinin memnuniyetine göre en iyisi olmalı
    en_iyi = max(s["adil_genel"] for s in sonuc["siralama"])
    assert sonuc["onerilen"]["adil_genel"] == en_iyi
    for u in sonuc["onerilen"]["uyeler"]:
        assert 0 <= u["memnuniyet"] <= 100


def test_butce_kocu(ortam):
    cevap = ortam["sahip"].get(f"/trips/{ortam['t']}/butce-kocu")
    assert cevap.status_code == 200, cevap.text
    sonuc = cevap.json()
    assert sonuc["durum"] == "asiyor" and sonuc["asim"] > 0
    turler = {o["tur"] for o in sonuc["oneriler"]}
    assert {"kisalt", "kalem", "butce"} <= turler
    kisalt = next(o for o in sonuc["oneriler"] if o["tur"] == "kisalt")
    assert kisalt["gece"] == 2, "3 gecelik seyahatten en fazla 2 gece kısaltılır"
    assert sonuc["metin"]


def test_fis_okuma_llm_yoksa_503(ortam):
    import ai_cikarim
    if ai_cikarim.llm_ayarli():
        pytest.skip("LLM ayarlı; bu test anahtarsız ortam için")
    cevap = ortam["katilimci"].post(f"/trips/{ortam['t']}/expenses/fis-oku",
                                    json={"gorsel": "data:image/jpeg;base64," + "A" * 40})
    assert cevap.status_code == 503
