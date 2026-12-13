"""9. hafta (Ayşe Kıraş): bütçe koçunun hesapları (veritabanı ve LLM yok).

Örnekler elle hesaplandı; kod aynı sonucu vermeli.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import butce_kocu as bk  # noqa: E402


def secenek(did, sehir, toplam, tercih, ucus=0, otel=0, yemek=0, aktivite=0, ulasim=0):
    return {"id": did * 10, "destination_id": did, "city": sehir, "total_cost": toplam,
            "preference_score": tercih, "flight_cost": ucus, "accommodation_cost": otel,
            "food_cost": yemek, "activity_cost": aktivite, "local_transport_cost": ulasim}


# Roma: 4 gece / 5 gün, toplam 66.000 = uçuş 30.000 + otel 20.000 + yemek 10.000 + aktivite 3.000 + ulaşım 3.000
ROMA = secenek(1, "Roma", 66000, 80, ucus=30000, otel=20000, yemek=10000, aktivite=3000, ulasim=3000)
ATINA = secenek(2, "Atina", 52000, 74)
PORTO = secenek(3, "Porto", 48000, 60)
PARIS = secenek(4, "Paris", 90000, 85)


def test_butce_yetiyorsa_oneri_yok():
    sonuc = bk.oneriler_hesapla(ROMA, [ROMA], butce=70000, gece=4, gun=5)
    assert sonuc["durum"] == "yetiyor"
    assert sonuc["kalan"] == 4000
    assert sonuc["oneriler"] == []


def test_asim_ve_gece_kisaltma():
    # Bir gece = 20.000/4 + (10.000 + 3.000)/5 = 5.000 + 2.600 = 7.600 TL
    # Aşım 6.000 -> 1 gece yeter; yeni toplam 58.400
    sonuc = bk.oneriler_hesapla(ROMA, [ROMA, ATINA, PORTO, PARIS], butce=60000, gece=4, gun=5)
    assert sonuc["durum"] == "asiyor"
    assert sonuc["asim"] == 6000
    kisalt = next(o for o in sonuc["oneriler"] if o["tur"] == "kisalt")
    assert kisalt["gece"] == 1 and kisalt["kalan_gece"] == 3
    assert kisalt["tasarruf_try"] == 7600
    assert kisalt["yeni_toplam"] == 58400
    assert kisalt["butceye_giriyor"] is True


def test_kisaltma_en_az_bir_gece_birakir():
    # Aşım çok büyük: 4 gecenin en fazla 3'ü kısaltılabilir, yine de bütçeye girmez
    sonuc = bk.oneriler_hesapla(ROMA, [ROMA], butce=20000, gece=4, gun=5)
    kisalt = next(o for o in sonuc["oneriler"] if o["tur"] == "kisalt")
    assert kisalt["gece"] == 3
    assert kisalt["butceye_giriyor"] is False


def test_tek_gecelik_seyahat_kisaltilamaz():
    sonuc = bk.oneriler_hesapla(ROMA, [ROMA], butce=60000, gece=1, gun=2)
    assert not any(o["tur"] == "kisalt" for o in sonuc["oneriler"])


def test_butceye_giren_en_uygun_sehir():
    # Bütçe 60.000: Atina (74) ve Porto (60) giriyor, Paris girmiyor -> Atina
    sonuc = bk.oneriler_hesapla(ROMA, [ROMA, ATINA, PORTO, PARIS], butce=60000, gece=4, gun=5)
    sehir = next(o for o in sonuc["oneriler"] if o["tur"] == "sehir")
    assert sehir["sehir"] == "Atina"
    assert sehir["tasarruf_try"] == 14000
    assert sehir["tercih_farki"] == 6
    assert sehir["benzer"] is True


def test_benzer_degilse_isaretlenir():
    sonuc = bk.oneriler_hesapla(ROMA, [ROMA, PORTO], butce=60000, gece=4, gun=5)
    sehir = next(o for o in sonuc["oneriler"] if o["tur"] == "sehir")
    assert sehir["sehir"] == "Porto" and sehir["tercih_farki"] == 20
    assert sehir["benzer"] is False


def test_butceye_giren_sehir_yoksa_sehir_onerisi_yok():
    sonuc = bk.oneriler_hesapla(ROMA, [ROMA, PARIS], butce=60000, gece=4, gun=5)
    assert not any(o["tur"] == "sehir" for o in sonuc["oneriler"])


def test_en_buyuk_kalem_ve_gereken_artis():
    sonuc = bk.oneriler_hesapla(ROMA, [ROMA], butce=60000, gece=4, gun=5)
    kalem = next(o for o in sonuc["oneriler"] if o["tur"] == "kalem")
    assert kalem["kalem"] == "flight_cost" and kalem["oran"] == 45  # 30.000 / 66.000
    butce = next(o for o in sonuc["oneriler"] if o["tur"] == "butce")
    assert butce["gereken_artis"] == 6000 and butce["yuzde"] == 10


def test_sablon_metin_sayilari_icerir():
    sonuc = bk.oneriler_hesapla(ROMA, [ROMA, ATINA], butce=60000, gece=4, gun=5)
    metin = bk.sablon_metin("Roma", sonuc)
    assert "6.000 TL" in metin and "1 gece" in metin and "Atina" in metin
    assert "kalıyor" in bk.sablon_metin("Roma", bk.oneriler_hesapla(ROMA, [ROMA], 70000, 4, 5))
