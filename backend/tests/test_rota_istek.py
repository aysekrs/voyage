"""6. hafta (Kişi B): rota filtresi, istek çözümleyici ve şehir açıklaması testleri.

Çalıştırma (backend klasöründe):  python -m pytest tests -v
Veritabanı ve internet gerekmez; LLM sahte fonksiyonla taklit edilir.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import rota_istek  # noqa: E402
from ai_test_cumleleri import MEVCUT_SAAT, ROTA_TESTLERI, SEHIR, YERLER, karsilastir  # noqa: E402
from rota_filtre import (  # noqa: E402
    ad_eslesir, filtre_birlestir, filtre_bos, filtre_ozeti, filtre_temizle, yerleri_sec,
)
from rota_istek import istegi_cevir, kural_tabanli_cevir, rota_istegi_mi  # noqa: E402
from rota_planlayici import rota_hesapla  # noqa: E402
from sonuc_aciklama import sablon_aciklama, tl  # noqa: E402

YER_ADLARI = [ad for ad, _ in YERLER]


# ------------------------------------------------ 20 örnek cümle (kural tabanlı)

@pytest.mark.parametrize("cumle,beklenen", ROTA_TESTLERI, ids=[c for c, _ in ROTA_TESTLERI])
def test_ornek_cumleler_kural_tabanli(cumle, beklenen):
    sonuc = kural_tabanli_cevir(cumle, YER_ADLARI)
    gecti, sorunlar = karsilastir(sonuc, beklenen)
    assert gecti, sorunlar


@pytest.mark.parametrize("cumle,beklenen", ROTA_TESTLERI, ids=[c for c, _ in ROTA_TESTLERI])
def test_sohbette_rota_istegi_taninir(cumle, beklenen):
    # Seyahat sayfasındaki asistan: hava durumu sorusu rotaya gitmemeli
    assert rota_istegi_mi(cumle) is (beklenen.get("anlasildi") is not False)


def test_seyahat_planlama_cumlesi_rota_istegi_sayilmaz():
    assert not rota_istegi_mi("İzmir'den 2 kişi 15-20 Temmuz arası 40 bin TL bütçeyle")


# ----------------------------------------------------------- filtre

def test_esanlamlilar_yabanci_adlari_bulur():
    assert ad_eslesir("Louvre Museum", ["müze"])
    assert ad_eslesir("Musée d'Orsay", ["müze"])
    assert ad_eslesir("İstanbul Arkeoloji Müzeleri", ["müze"])
    assert ad_eslesir("Mandabatmaz Kahve", ["kafe"])
    assert not ad_eslesir("Galata Kulesi", ["müze"])


def test_filtre_temizle_uydurma_degerleri_atar():
    f = filtre_temizle({"cikar_kategoriler": ["tarih", "uzay"], "oncelik_kelimeler": ["a", "kafe"],
                        "gunluk_saat": 40})
    assert f["cikar_kategoriler"] == ["tarih"]
    assert f["oncelik_kelimeler"] == ["kafe"]
    assert f["gunluk_saat"] is None


def test_birlestir_onceki_istegi_korur_celiskide_yeni_kazanir():
    f = filtre_birlestir(filtre_bos(), {"cikar_kelimeler": ["müze"], "oncelik_kategoriler": ["yemek"]})
    f = filtre_birlestir(f, {"oncelik_kategoriler": ["gece_hayati"]})
    assert f["cikar_kelimeler"] == ["müze"]
    assert f["oncelik_kategoriler"] == ["yemek", "gece_hayati"]
    f = filtre_birlestir(f, {"oncelik_kelimeler": ["müze"]})  # "müze de olsun"
    assert f["cikar_kelimeler"] == []
    assert filtre_birlestir(f, {}, sifirla=True) == filtre_bos()


def test_acikca_istenen_yer_cikarilan_kelimeye_ragmen_kalir():
    yerler = [{"ad": "Pera Müzesi", "kategori": "tarih", "ziyaret_suresi": 60},
              {"ad": "Arkeoloji Müzesi", "kategori": "tarih", "ziyaret_suresi": 60}]
    kalan, cikan = yerleri_sec(yerler, {"cikar_kelimeler": ["müze"], "oncelik_kelimeler": ["pera müzesi"]}, 600)
    assert [y["ad"] for y in kalan] == ["Pera Müzesi"]
    assert [y["ad"] for y in cikan] == ["Arkeoloji Müzesi"]


def test_oncelikli_yerler_kapasiteye_once_girer():
    yerler = [{"ad": f"Müze {i}", "kategori": "tarih", "ziyaret_suresi": 120} for i in range(5)]
    yerler += [{"ad": "Kafe", "kategori": "yemek", "ziyaret_suresi": 30}]
    secilen, _ = yerleri_sec(yerler, {"oncelik_kategoriler": ["yemek"]}, 300)  # 300 dk * %80 = 240
    assert secilen[0]["ad"] == "Kafe"
    assert sum(y["ziyaret_suresi"] for y in secilen) <= 240


def test_filtre_ozeti():
    assert filtre_ozeti({"cikar_kelimeler": ["müze"], "oncelik_kategoriler": ["yemek"]}) == \
        "Çıkarılan: müze · Öncelik: yeme-içme"
    assert filtre_ozeti(None) == "Filtre yok"


# ------------------------------------------------------ filtreli rota

def _yerler():
    koordinat = [(41.0086, 28.9802), (41.0115, 28.9834), (41.0117, 28.9814), (41.0317, 28.9747),
                 (41.0256, 28.9742), (41.0161, 28.9640), (41.0130, 28.9810), (41.1087, 29.0526),
                 (41.0338, 28.9772), (40.9905, 29.0254), (41.0360, 28.9820), (41.0347, 28.9778)]
    return [{"id": i, "ad": ad, "kategori": kat, "lat": k[0], "lon": k[1], "ziyaret_suresi": 60,
             "coordinate_status": "ANA_TABLO"}
            for i, ((ad, kat), k) in enumerate(zip(YERLER, koordinat), 1)]


def test_rota_hesapla_filtreyi_uygular():
    rota = rota_hesapla({"ad": SEHIR, "ulke": "Türkiye"}, _yerler(), {}, 1, 2, 5,
                        filtre={"cikar_kelimeler": ["müze"]})
    adlar = [p["name"] for g in rota["itinerary"] for p in g["places"]]
    assert not any("Müze" in ad for ad in adlar)
    assert rota["excluded"]["filtered_out"] == 2
    assert {y["name"] for y in rota["filtered_out_places"]} == {"İstanbul Arkeoloji Müzeleri", "Pera Müzesi"}


def test_rota_hesapla_gunluk_saati_filtreden_alir():
    rota = rota_hesapla({"ad": SEHIR, "ulke": "Türkiye"}, _yerler(), {}, 1, 2, 5,
                        filtre={"gunluk_saat": 2})
    assert rota["hours_per_day"] == 2
    assert all(g["total_minutes"] <= 120 for g in rota["itinerary"])


def test_filtresiz_rota_eskisiyle_ayni():
    a = rota_hesapla({"ad": SEHIR, "ulke": "Türkiye"}, _yerler(), {}, 1, 3, 5)
    b = rota_hesapla({"ad": SEHIR, "ulke": "Türkiye"}, _yerler(), {}, 1, 3, 5, filtre=None)
    assert a["itinerary"] == b["itinerary"]
    assert a["excluded"]["filtered_out"] == 0


# ------------------------------------------------------------- LLM yolu

def test_llm_cevabi_dogrulanir(monkeypatch):
    monkeypatch.setattr(rota_istek, "llm_ayarli", lambda: True)
    monkeypatch.setattr(rota_istek, "llm_cagir", lambda *a, **k: ({
        "cikar_kategoriler": ["uzay"], "oncelik_kategoriler": ["yemek"],
        "cikar_kelimeler": ["müze"], "oncelik_kelimeler": ["kafe"],
        "gunluk_saat": 99, "sifirla": False, "anlasildi": True}, None))
    sonuc, kaynak = istegi_cevir("müze yerine kafe", SEHIR, YERLER, None, MEVCUT_SAAT)
    assert kaynak == "llm"
    assert sonuc["filtre"]["cikar_kategoriler"] == []      # uydurma kategori atıldı
    assert sonuc["filtre"]["gunluk_saat"] is None           # 99 saat geçersiz
    assert sonuc["filtre"]["cikar_kelimeler"] == ["müze"]


def test_llm_hata_verirse_kurallar_calisir(monkeypatch):
    monkeypatch.setattr(rota_istek, "llm_ayarli", lambda: True)
    monkeypatch.setattr(rota_istek, "llm_cagir", lambda *a, **k: (None, "HTTP 503"))
    sonuc, kaynak = istegi_cevir("Müze yerine kafe olsun", SEHIR, YERLER, None, MEVCUT_SAAT)
    assert kaynak == "kural"
    assert sonuc["filtre"]["cikar_kelimeler"] == ["müze"]


def test_llm_anlamadiysa_ama_kural_anladiysa_kural_kullanilir(monkeypatch):
    monkeypatch.setattr(rota_istek, "llm_ayarli", lambda: True)
    monkeypatch.setattr(rota_istek, "llm_cagir", lambda *a, **k: ({"anlasildi": False}, None))
    sonuc, kaynak = istegi_cevir("Camileri istemiyorum", SEHIR, YERLER, None, MEVCUT_SAAT)
    assert kaynak == "kural"
    assert sonuc["filtre"]["cikar_kelimeler"] == ["cami"]


# ---------------------------------------------------- şehir açıklaması

def test_sablon_aciklama_butce_icinde():
    metin = sablon_aciklama("Atina", {"nature": 10, "food": 20, "history": 60, "nightlife": 10},
                            {"nature": 20, "food": 40, "history": 90, "nightlife": 30},
                            33750, 6250, 81.4, 1, 6)
    assert "tarih/kültür (%60) Atina şehrinin en güçlü yanı" in metin
    assert "₺33.750" in metin and "₺6.250 altında" in metin
    assert "6 şehir arasında 1. sırada" in metin


def test_sablon_aciklama_butce_asimi_ve_zayif_alan():
    metin = sablon_aciklama("Nevşehir", {"nature": 10, "food": 10, "history": 10, "nightlife": 70},
                            {"nature": 80, "food": 10, "history": 50, "nightlife": 5},
                            41370, -1370, 40, 5, 6)
    assert "gece hayatı (%70) burada zayıf" in metin
    assert "öne çıkan yanı doğa" in metin
    assert "bütçeni ₺1.370 aşıyor" in metin


def test_tl_bicimi():
    assert tl(1234567.4) == "₺1.234.567"
