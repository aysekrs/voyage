"""9. hafta (Ayşe Kıraş): fişten masraf okuma - LLM cevabının doğrulanması.

LLM'e gidilmez; LLM'in döndürebileceği iyi ve kötü cevaplar elle yazıldı.
"""
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import fis_okuma as fo  # noqa: E402

BUGUN = date(2026, 12, 13)


def test_duzgun_fis():
    sonuc = fo.fis_sonucunu_dogrula({
        "fis_mi": True, "aciklama": "Trattoria da Enzo", "tutar": 48.5,
        "para_birimi": "eur", "kategori": "yemek", "tarih": "2026-12-10",
    }, BUGUN)
    assert sonuc == {"description": "Trattoria da Enzo", "amount": 48.5, "currency": "EUR",
                     "category": "yemek", "expense_date": "2026-12-10"}


@pytest.mark.parametrize("yazi, beklenen", [
    ("1.234,50", 1234.5), ("1,234.50", 1234.5), ("123,5", 123.5), ("€ 18.90", 18.9), ("abc", None),
])
def test_metin_tutarlar(yazi, beklenen):
    sonuc = fo.fis_sonucunu_dogrula({"aciklama": "Fiş", "tutar": yazi}, BUGUN)
    assert sonuc["amount"] == beklenen


@pytest.mark.parametrize("para, beklenen", [("TL", "TRY"), ("₺", "TRY"), ("€", "EUR"), ("usd", "USD"), ("euro", "EUR"), ("12", None)])
def test_para_birimi(para, beklenen):
    assert fo.fis_sonucunu_dogrula({"aciklama": "x", "tutar": 10, "para_birimi": para}, BUGUN)["currency"] == beklenen


def test_gecersiz_alanlar_bos_kalir():
    sonuc = fo.fis_sonucunu_dogrula({
        "aciklama": "Market", "tutar": -5, "kategori": "kumarhane", "tarih": "2031-01-01",
    }, BUGUN)
    assert sonuc["amount"] is None
    assert sonuc["category"] == "diger"
    assert sonuc["expense_date"] is None, "gelecekteki tarih yanlış okunmuş sayılır"


def test_cok_eski_ya_da_bozuk_tarih():
    assert fo.fis_sonucunu_dogrula({"aciklama": "x", "tarih": "2019-05-01"}, BUGUN)["expense_date"] is None
    assert fo.fis_sonucunu_dogrula({"aciklama": "x", "tarih": "13/12/2026"}, BUGUN)["expense_date"] is None


def test_fis_degilse_hata():
    with pytest.raises(ValueError):
        fo.fis_sonucunu_dogrula({"fis_mi": False}, BUGUN)


def test_hicbir_sey_okunamazsa_hata():
    with pytest.raises(ValueError):
        fo.fis_sonucunu_dogrula({"fis_mi": True, "tutar": None, "aciklama": ""}, BUGUN)


def test_uzun_aciklama_kisaltilir():
    sonuc = fo.fis_sonucunu_dogrula({"aciklama": "A " * 300, "tutar": 1}, BUGUN)
    assert len(sonuc["description"]) <= 200
