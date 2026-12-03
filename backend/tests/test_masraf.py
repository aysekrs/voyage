"""7. hafta (Kişi B): ortak masraf hesabı testleri.

Çalıştırma (backend klasöründe):  python -m pytest tests/test_masraf.py -v
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from masraf_hesap import (  # noqa: E402
    bakiyeler, borclari_sadelestir, esit_bol, kurus, ozel_bol,
)

ALI, AYSE, CAN, DENIZ = 1, 2, 3, 4


# ----------------------------------------------------------- bölme

def test_esit_bolme_kurusu_kurusuna_tutar():
    paylar = esit_bol(100, [ALI, AYSE, CAN])
    assert paylar == {ALI: 33.34, AYSE: 33.33, CAN: 33.33}
    assert sum(kurus(p) for p in paylar.values()) == 10000


def test_esit_bolme_tek_kisi_ve_hatalar():
    assert esit_bol(59.99, [ALI]) == {ALI: 59.99}
    with pytest.raises(ValueError):
        esit_bol(10, [])
    with pytest.raises(ValueError):
        esit_bol(10, [ALI, ALI])


@pytest.mark.parametrize("tutar,kisi", [(0.01, 3), (1000, 7), (123.45, 4), (99999.99, 6)])
def test_esit_bolme_toplam_hep_dogru(tutar, kisi):
    paylar = esit_bol(tutar, list(range(1, kisi + 1)))
    assert sum(kurus(p) for p in paylar.values()) == kurus(tutar)
    assert max(kurus(p) for p in paylar.values()) - min(kurus(p) for p in paylar.values()) <= 1


def test_ozel_bolme_dovizde_girilir_tlye_oranla_cevrilir():
    # 60 EUR = 3120 TL (kur 52); Ali 40 EUR, Ayşe 20 EUR yedi
    paylar = ozel_bol(3120, 60, {ALI: 40, AYSE: 20})
    assert paylar == {ALI: 2080.0, AYSE: 1040.0}


def test_ozel_bolme_kurus_farki_en_buyuk_paya():
    # 10 USD = 456.78 TL; 3,33 + 3,33 + 3,34
    paylar = ozel_bol(456.78, 10, {ALI: 3.33, AYSE: 3.33, CAN: 3.34})
    assert sum(kurus(p) for p in paylar.values()) == kurus(456.78)


def test_ozel_bolme_toplam_tutmazsa_hata():
    with pytest.raises(ValueError, match="eşit olmalı"):
        ozel_bol(100, 100, {ALI: 50, AYSE: 40})
    with pytest.raises(ValueError):
        ozel_bol(100, 100, {ALI: 120, AYSE: -20})


# --------------------------------------------------------- bakiye

def test_bakiye_ornek_seyahat():
    # Ali otel 3000 (4 kişi), Ayşe yemek 600 (Ali, Ayşe, Can), Can müze 400 (Can, Deniz)
    masraflar = [
        {"paid_by_member_id": ALI, "amount_try": 3000},
        {"paid_by_member_id": AYSE, "amount_try": 600},
        {"paid_by_member_id": CAN, "amount_try": 400},
    ]
    paylar = [
        *({"member_id": m, "share_try": s} for m, s in esit_bol(3000, [ALI, AYSE, CAN, DENIZ]).items()),
        *({"member_id": m, "share_try": s} for m, s in esit_bol(600, [ALI, AYSE, CAN]).items()),
        *({"member_id": m, "share_try": s} for m, s in esit_bol(400, [CAN, DENIZ]).items()),
    ]
    b = bakiyeler([ALI, AYSE, CAN, DENIZ], masraflar, paylar)
    assert b[ALI]["net"] == 3000 - 750 - 200      # 2050 alacaklı
    assert b[AYSE]["net"] == 600 - 750 - 200      # -350
    assert b[CAN]["net"] == 400 - 750 - 200 - 200  # -750
    assert b[DENIZ]["net"] == -750 - 200           # -950
    assert sum(kurus(x["net"]) for x in b.values()) == 0


def test_hic_masraf_yoksa_herkes_sifir():
    b = bakiyeler([ALI, AYSE], [], [])
    assert b[ALI]["net"] == 0 and b[AYSE]["net"] == 0
    assert borclari_sadelestir({u: x["net"] for u, x in b.items()}) == []


def test_odeme_borcu_azaltir():
    masraflar = [{"paid_by_member_id": ALI, "amount_try": 200}]
    paylar = [{"member_id": ALI, "share_try": 100}, {"member_id": AYSE, "share_try": 100}]
    odemeler = [{"debtor_member_id": AYSE, "creditor_member_id": ALI, "amount_try": 60}]
    b = bakiyeler([ALI, AYSE], masraflar, paylar, odemeler)
    assert b[AYSE]["net"] == -40 and b[ALI]["net"] == 40
    tam = bakiyeler([ALI, AYSE], masraflar, paylar,
                    [{"debtor_member_id": AYSE, "creditor_member_id": ALI, "amount_try": 100}])
    assert tam[AYSE]["net"] == 0 and tam[ALI]["net"] == 0


# ------------------------------------------------- sadeleştirme

def test_sadelestirme_en_az_transfer_ve_toplamlar_tutar():
    netler = {ALI: 2050, AYSE: -350, CAN: -750, DENIZ: -950}
    transferler = borclari_sadelestir(netler)
    assert len(transferler) == 3  # 4 kişi -> en fazla 3 transfer
    assert all(t["to_member_id"] == ALI for t in transferler)
    assert sum(kurus(t["amount_try"]) for t in transferler) == kurus(2050)
    assert transferler[0] == {"from_member_id": DENIZ, "to_member_id": ALI, "amount_try": 950.0}


def test_sadelestirme_zincir_borcu_kisaltir():
    # Ayşe Ali'ye 100, Can Ayşe'ye 100 borçlu -> Can doğrudan Ali'ye öder
    transferler = borclari_sadelestir({ALI: 100, AYSE: 0, CAN: -100})
    assert transferler == [{"from_member_id": CAN, "to_member_id": ALI, "amount_try": 100.0}]


def test_sadelestirme_sonrasi_herkes_sifirlanir():
    netler = {ALI: 120.5, AYSE: -45.25, CAN: 300, DENIZ: -375.25}
    kalan = {u: kurus(n) for u, n in netler.items()}
    for t in borclari_sadelestir(netler):
        kalan[t["from_member_id"]] += kurus(t["amount_try"])
        kalan[t["to_member_id"]] -= kurus(t["amount_try"])
    assert all(v == 0 for v in kalan.values())
