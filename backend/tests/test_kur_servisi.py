"""7. hafta (Ayşe Kıraş): kur servisi testleri.

Gerçek internete gidilmez: Frankfurter cevapları httpx.MockTransport ile
taklit edilir, saat ve bekleme de sahte olduğu için testler anında biter.

Çalıştırma (backend klasöründe):  py -m pytest tests/test_kur_servisi.py -v
"""
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

httpx = pytest.importorskip("httpx")

import kur_servisi as ks  # noqa: E402
from kur_servisi import KurBulunamadi, KurServisi  # noqa: E402


class SahteSaat:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class Ortam:
    """Sahte Frankfurter: cevaplar sırayla verilir, gelen istekler kaydedilir."""

    def __init__(self, *cevaplar):
        self.cevaplar = list(cevaplar)
        self.istekler = []
        self.uykular = []
        self.saat = SahteSaat()

    def _isle(self, istek):
        self.istekler.append(istek)
        cevap = self.cevaplar.pop(0) if len(self.cevaplar) > 1 else self.cevaplar[0]
        if isinstance(cevap, Exception):
            raise cevap
        return cevap

    def servis(self):
        return KurServisi(
            istemci_uret=lambda: httpx.Client(transport=httpx.MockTransport(self._isle)),
            saat=self.saat,
            uyku=self.uykular.append,
        )


def tamam(oran, tarih="2026-12-03"):
    return httpx.Response(200, json={"base": "EUR", "quote": "TRY", "rate": oran, "date": tarih})


# ---------------------------------------------------------------- temel

def test_ayni_para_birimi_aga_gitmez():
    o = Ortam(tamam(99))
    sonuc = o.servis().cevir("150", "try")
    assert sonuc.tutar == Decimal("150.00")
    assert sonuc.kaynak == "ayni"
    assert o.istekler == []


def test_canli_kur_ile_cevirir_ve_yuvarlar():
    o = Ortam(tamam(51.2345))
    sonuc = o.servis().cevir(Decimal("18.50"), "eur")
    assert sonuc.kaynak == "canli"
    assert sonuc.oran == Decimal("51.2345")
    assert sonuc.tutar == Decimal("947.84")  # 947.83825 -> 947.84
    assert sonuc.tarih == "2026-12-03"
    assert str(o.istekler[0].url).endswith("/v2/rate/EUR/TRY")


def test_ikinci_istek_onbellekten_gelir():
    o = Ortam(tamam(50))
    servis = o.servis()
    servis.oran("EUR")
    ikinci = servis.oran("EUR")
    assert ikinci.kaynak == "onbellek"
    assert len(o.istekler) == 1


def test_onbellek_suresi_dolunca_yeniden_sorulur():
    o = Ortam(tamam(50), tamam(51))
    servis = o.servis()
    assert servis.oran("EUR").oran == Decimal("50")
    o.saat.t += ks.GUNCEL_SURE_SN + 1
    assert servis.oran("EUR").oran == Decimal("51")
    assert len(o.istekler) == 2


def test_gecmis_tarih_parametre_olarak_gider_ve_ayri_saklanir():
    o = Ortam(tamam(40, "2026-06-01"), tamam(50))
    servis = o.servis()
    gecmis = servis.oran("EUR", tarih=date(2026, 6, 1))
    bugun = servis.oran("EUR")
    assert gecmis.oran == Decimal("40") and gecmis.tarih == "2026-06-01"
    assert bugun.oran == Decimal("50")
    assert o.istekler[0].url.params["date"] == "2026-06-01"
    assert "date" not in o.istekler[1].url.params


def test_gelecek_tarih_icin_bugunun_kuru_kullanilir():
    o = Ortam(tamam(50))
    o.servis().oran("EUR", tarih=date.today() + timedelta(days=40))
    assert "date" not in o.istekler[0].url.params


# ---------------------------------------------------------------- hata yönetimi

def test_gecici_hatada_tekrar_dener():
    o = Ortam(httpx.Response(503), tamam(52.5))
    sonuc = o.servis().oran("EUR")
    assert sonuc.kaynak == "canli" and sonuc.oran == Decimal("52.5")
    assert len(o.istekler) == 2
    assert o.uykular == [0.5]


def test_429_retry_after_en_fazla_2_saniye_beklenir():
    o = Ortam(httpx.Response(429, headers={"Retry-After": "30"}), tamam(52))
    o.servis().oran("EUR")
    assert o.uykular == [2.0]


def test_zaman_asiminda_yedek_kur_ve_devre_kesici():
    o = Ortam(httpx.ReadTimeout("yavaş"))
    servis = o.servis()
    sonuc = servis.oran("EUR")
    assert sonuc.kaynak == "yedek" and sonuc.oran == Decimal("52")
    assert len(o.istekler) == ks.DENEME_SAYISI
    assert o.uykular == [0.5, 1.0]

    # Devre kesik: 5 dakika boyunca ağa hiç gidilmez, kullanıcı beklemez
    servis.oran("USD")
    assert len(o.istekler) == ks.DENEME_SAYISI

    # Süre dolunca yeniden denenir
    o.cevaplar = [tamam(46)]
    o.saat.t += ks.DEVRE_KESIK_SN + 1
    assert servis.oran("USD").kaynak == "canli"


def test_yedek_kur_onbellege_yazilmaz():
    o = Ortam(httpx.ConnectError("bağlantı yok"))
    servis = o.servis()
    servis.oran("EUR")
    o.cevaplar = [tamam(53)]
    o.saat.t += ks.DEVRE_KESIK_SN + 1
    assert servis.oran("EUR").oran == Decimal("53")


def test_bozuk_cevapta_yedege_duser():
    o = Ortam(httpx.Response(200, json={"beklenmeyen": True}))
    assert o.servis().oran("EUR").kaynak == "yedek"
    assert len(o.istekler) == 1  # bozuk veride tekrar denemenin anlamı yok


def test_bilinmeyen_para_birimi():
    o = Ortam(httpx.Response(404, json={"message": "not found"}))
    with pytest.raises(KurBulunamadi):
        o.servis().oran("XYZ")


def test_api_bilmese_de_yedekte_olan_para_birimi_cevrilir():
    o = Ortam(httpx.Response(404))
    assert o.servis().oran("EGP").kaynak == "yedek"


@pytest.mark.parametrize("kod", ["EURO", "E1", "", "€", "eu r"])
def test_gecersiz_kod_reddedilir(kod):
    o = Ortam(tamam(1))
    with pytest.raises(KurBulunamadi):
        o.servis().oran(kod or "  ")
    assert o.istekler == []


@pytest.mark.parametrize("tutar", [None, "abc", float("nan")])
def test_gecersiz_tutar_reddedilir(tutar):
    o = Ortam(tamam(50))
    with pytest.raises(Exception):
        o.servis().cevir(tutar, "EUR")


def test_yarim_kurus_yukari_yuvarlanir():
    assert ks.yuvarla(Decimal("10.005")) == Decimal("10.01")
    assert ks.yuvarla(Decimal("10.004")) == Decimal("10.00")


def test_oneri_hesabi_icin_tl_kisayolu():
    o = Ortam(tamam(50))
    servis = o.servis()
    assert servis.tl(None, "EUR") == 0.0
    assert servis.tl("2", "EUR") == 100.0


# ---------------------------------------------------------------- veritabanı önbelleği

class SahteVeritabani:
    """api_cache tablosunun taklidi (süre kontrolü yok, yeter)."""

    def __init__(self, bozuk=False):
        self.tablo = {}
        self.bozuk = bozuk

    def __call__(self):
        return self

    def __enter__(self):
        if self.bozuk:
            raise RuntimeError("veritabanı kapalı")
        return self

    def __exit__(self, *a):
        return False

    def commit(self):
        pass

    def execute(self, sql, parametre):
        class Sonuc:
            def __init__(self, satir):
                self.satir = satir

            def fetchone(self):
                return self.satir

        if sql.strip().startswith("SELECT"):
            icerik = self.tablo.get(parametre[0])
            return Sonuc({"content": icerik} if icerik else None)
        self.tablo[parametre[0]] = parametre[1]
        return Sonuc(None)


def test_kur_veritabanina_yazilir_ve_yeniden_baslayinca_oradan_okunur():
    db = SahteVeritabani()
    o = Ortam(tamam(51.5))
    ilk = KurServisi(istemci_uret=lambda: httpx.Client(transport=httpx.MockTransport(o._isle)),
                     db_baglanti=db, saat=o.saat, uyku=o.uykular.append)
    ilk.oran("EUR")
    assert "kur:EUR:TRY:son" in db.tablo

    # Sunucu yeniden başladı: bellek boş ama veritabanında var, ağa gidilmez
    ikinci = KurServisi(istemci_uret=lambda: httpx.Client(transport=httpx.MockTransport(o._isle)),
                        db_baglanti=db, saat=o.saat, uyku=o.uykular.append)
    sonuc = ikinci.oran("EUR")
    assert sonuc.kaynak == "onbellek" and sonuc.oran == Decimal("51.5")
    assert len(o.istekler) == 1


def test_veritabani_kapaliysa_onbelleksiz_calisir():
    o = Ortam(tamam(51))
    servis = KurServisi(istemci_uret=lambda: httpx.Client(transport=httpx.MockTransport(o._isle)),
                        db_baglanti=SahteVeritabani(bozuk=True), saat=o.saat, uyku=o.uykular.append)
    assert servis.oran("EUR").kaynak == "canli"


def test_masraf_modulunun_kullandigi_kurcevirici_kur(monkeypatch):
    """Kişi B'nin expense_routes._kur_tl'i KurCevirici().kur(...) çağırıyor."""
    pytest.importorskip("fastapi")
    import trip_options

    o = Ortam(tamam(52.25))
    monkeypatch.setattr(ks, "servis", o.servis())
    assert trip_options.KurCevirici().kur("EUR") == 52.25
    assert trip_options.KurCevirici().kur("TRY") == 1.0
    with pytest.raises(Exception) as hata:
        o.cevaplar = [httpx.Response(404)]
        trip_options.KurCevirici().kur("XYZ")
    assert getattr(hata.value, "status_code", None) == 422
