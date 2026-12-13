"""9. hafta (Ayşe Kıraş): grup uzlaştırıcının hesabı (veritabanı ve LLM yok)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import grup_uzlasma as gu  # noqa: E402


def uye(mid, ad, doga=0, yemek=0, tarih=0, gece=0):
    return {"member_id": mid, "ad": ad,
            "agirliklar": {"nature": doga, "food": yemek, "history": tarih, "nightlife": gece}}


def sehir(did, ad, doga, yemek, tarih, gece, uyum=100, toplam=50000):
    return {"destination_id": did, "city": ad, "total_cost": toplam, "budget_fit_score": uyum,
            "puanlar": {"nature": doga, "food": yemek, "history": tarih, "nightlife": gece}}


AYSE = uye(1, "Ayşe", tarih=100)
NAZLI = uye(2, "Nazlı", gece=100)
ALI = uye(3, "Ali", gece=100)

# Tarihçi ve gece hayatçısı için üç şehir:
#   Roma:     tarih 100, gece 40  -> Ayşe 100, Nazlı 40
#   Berlin:   tarih 60,  gece 100 -> Ayşe 60,  Nazlı 100
#   Barselona: tarih 70, gece 80  -> Ayşe 70,  Nazlı 80
ROMA = sehir(1, "Roma", 0, 0, 100, 40)
BERLIN = sehir(2, "Berlin", 0, 0, 60, 100)
BARSELONA = sehir(3, "Barselona", 0, 0, 70, 80)


def test_memnuniyet_kisinin_en_iyi_sehrine_gore():
    sonuc = gu.uzlas([AYSE, NAZLI], [ROMA, BERLIN, BARSELONA])
    roma = next(s for s in sonuc["siralama"] if s["city"] == "Roma")
    ayse, nazli = roma["uyeler"]
    assert ayse["puan"] == 100 and ayse["memnuniyet"] == 100
    assert nazli["puan"] == 40 and nazli["memnuniyet"] == 40  # en iyisi Berlin (100)


def test_adil_secim_kimseyi_geride_birakmaz():
    # Ortalama: Roma 70, Berlin 80, Barselona 75 -> Berlin
    # En düşük memnuniyet: Roma 40, Berlin 60, Barselona 70 -> Barselona
    sonuc = gu.uzlas([AYSE, NAZLI], [ROMA, BERLIN, BARSELONA])
    assert sonuc["onerilen"]["city"] == "Barselona"
    assert sonuc["onerilen"]["en_dusuk_memnuniyet"] == 70
    assert sonuc["ortalamaya_gore"]["city"] == "Berlin"
    assert sonuc["ayni_sehir"] is False
    assert sonuc["ortalama_kazananda_en_az_memnun"]["ad"] == "Ayşe"
    assert sonuc["ortalama_kazananda_en_az_memnun"]["memnuniyet"] == 60


def test_cogunluk_ortalamayi_kazanir_ama_adil_secim_dengeler():
    # İki gece hayatçısı + bir tarihçi: ortalama Berlin'i ister,
    # adil seçim yine Barselona (en az memnun Ayşe %70).
    sonuc = gu.uzlas([AYSE, NAZLI, ALI], [ROMA, BERLIN, BARSELONA])
    assert sonuc["ortalamaya_gore"]["city"] == "Berlin"
    assert sonuc["onerilen"]["city"] == "Barselona"


def test_herkes_ayni_seyi_isterse_yontemler_ayni_sehri_secer():
    sonuc = gu.uzlas([AYSE, uye(4, "Zeynep", tarih=100)], [ROMA, BERLIN, BARSELONA])
    assert sonuc["onerilen"]["city"] == sonuc["ortalamaya_gore"]["city"] == "Roma"
    assert sonuc["ayni_sehir"] is True


def test_butce_uyumu_hesaba_katilir():
    # Barselona bütçeyi çok aşıyor (uyum 0): genel = 0,6 x 70 + 0,4 x 0 = 42
    # Berlin: 0,6 x 60 + 0,4 x 100 = 76 -> adil seçim Berlin olur
    pahali = sehir(3, "Barselona", 0, 0, 70, 80, uyum=0)
    sonuc = gu.uzlas([AYSE, NAZLI], [ROMA, BERLIN, pahali])
    assert sonuc["onerilen"]["city"] == "Berlin"
    assert sonuc["onerilen"]["adil_genel"] == 76


def test_tek_kisiyle_uzlasma_olmaz():
    with pytest.raises(ValueError):
        gu.uzlas([AYSE], [ROMA])


def test_sablon_metin():
    metin = gu.sablon_metin(gu.uzlas([AYSE, NAZLI], [ROMA, BERLIN, BARSELONA]))
    assert "Barselona" in metin and "%70" in metin and "Berlin" in metin


def test_tercih_toplami_100_olmali():
    with pytest.raises(ValueError):
        gu.TercihGirdisi(member_id=1, nature_weight=50, food_weight=50, history_weight=10, nightlife_weight=0)
    assert gu.TercihGirdisi(member_id=1, nature_weight=40, food_weight=30,
                            history_weight=20, nightlife_weight=10).member_id == 1
