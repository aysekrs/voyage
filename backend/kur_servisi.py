"""Kur servisi (7. hafta, Ayşe Kıraş).

Bir tutarı başka para biriminden TL'ye (ya da herhangi iki para birimi
arasında) çevirir. Öneri hesabı ve Kişi B'nin masraf modülü bunu kullanır.

Kişi B için kullanım (masraf kaydederken amount_try doldurmak):

    from kur_servisi import servis

    sonuc = servis.cevir(Decimal("18.50"), "EUR", tarih=masraf_tarihi)
    sonuc.tutar        # Decimal('...')  -> expenses.amount_try
    sonuc.oran         # 1 EUR kaç TL
    sonuc.kaynak       # 'canli' | 'onbellek' | 'yedek' | 'ayni'
    sonuc.tarih        # kurun tarihi (Frankfurter'in döndürdüğü), yoksa None

Nasıl çalışır:
1. Aynı para birimiyse oran 1 (ağa gidilmez).
2. Önce bellek önbelleği, sonra veritabanındaki api_cache tablosu bakılır.
   Geçmiş bir tarihin kuru değişmediği için 30 gün, "bugünün" kuru 6 saat saklanır.
3. Yoksa Frankfurter API'ye sorulur (zaman aşımı 5 sn). 429 / 5xx / zaman
   aşımında en fazla 2 kez daha denenir (bekleme 0,5 sn, 1 sn; 429'da
   Retry-After en fazla 2 sn).
4. Yine olmazsa sabit yedek kurlar kullanılır (kaynak = 'yedek') ve 5 dakika
   boyunca ağa hiç gidilmez (devre kesici): servis çökmüşse her istekte
   kullanıcıyı 5 sn bekletmeyelim.
5. Yedek listede de olmayan para biriminde KurBulunamadi hatası atılır.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Callable

import httpx

log = logging.getLogger("voyageai.kur")

API_ADRESI = "https://api.frankfurter.dev/v2/rate/{kaynak}/{hedef}"
ZAMAN_ASIMI = httpx.Timeout(5.0, connect=3.0)
DENEME_SAYISI = 3                 # ilk istek + 2 tekrar
BEKLEME_SN = (0.5, 1.0)           # tekrarlar arası bekleme
EN_FAZLA_RETRY_AFTER = 2.0
GUNCEL_SURE_SN = 6 * 3600         # bugünün kuru
GECMIS_SURE_SN = 30 * 24 * 3600   # geçmiş tarihin kuru
DEVRE_KESIK_SN = 5 * 60           # hata sonrası ağa gitmeme süresi

# Frankfurter'a ulaşılamazsa kullanılan temsili kurlar (1 birim = kaç TL).
# Öneri hesabında kullanılan bütün şehirlerin para birimleri burada olmalı.
YEDEK_KURLAR_TL: dict[str, Decimal] = {
    "TRY": Decimal("1"),
    "USD": Decimal("45"),
    "EUR": Decimal("52"),
    "GBP": Decimal("60"),
    "CHF": Decimal("55"),
    "EGP": Decimal("0.9"),
}

_KOD = re.compile(r"^[A-Z]{3}$")


class KurBulunamadi(ValueError):
    """Para birimi tanınmıyor ya da çevrilemiyor."""


@dataclass(frozen=True)
class KurSonucu:
    oran: Decimal          # 1 kaynak birimi = oran hedef birimi
    kaynak: str            # 'canli' | 'onbellek' | 'yedek' | 'ayni'
    tarih: str | None      # kurun ait olduğu gün (biliniyorsa)


@dataclass(frozen=True)
class CeviriSonucu:
    tutar: Decimal         # hedef para biriminde, 2 basamağa yuvarlanmış
    oran: Decimal
    kaynak: str
    tarih: str | None


def kod_duzelt(para_birimi: str | None) -> str:
    """'eur ' -> 'EUR'. Boşsa TRY. Geçersizse KurBulunamadi."""
    kod = (para_birimi or "TRY").strip().upper()
    if not _KOD.match(kod):
        raise KurBulunamadi(f"Geçersiz para birimi: {para_birimi!r}")
    return kod


def yuvarla(tutar: Decimal) -> Decimal:
    return tutar.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class KurServisi:
    def __init__(
        self,
        istemci_uret: Callable[[], httpx.Client] | None = None,
        db_baglanti: Callable | None = None,
        saat: Callable[[], float] = time.monotonic,
        uyku: Callable[[float], None] = time.sleep,
    ):
        # Testlerde sahte istemci / saat verilebilir
        self._istemci_uret = istemci_uret or (lambda: httpx.Client(timeout=ZAMAN_ASIMI))
        self._db = db_baglanti
        self._saat = saat
        self._uyku = uyku
        self._bellek: dict[str, tuple[float, KurSonucu]] = {}
        self._devre_acik_bitis = 0.0
        self._kilit = threading.Lock()

    # ------------------------------------------------------------ dış arayüz

    def oran(self, kaynak: str | None, hedef: str | None = "TRY",
             tarih: date | None = None) -> KurSonucu:
        k, h = kod_duzelt(kaynak), kod_duzelt(hedef)
        if k == h:
            return KurSonucu(Decimal("1"), "ayni", tarih.isoformat() if tarih else None)
        if tarih and tarih > date.today():
            tarih = None  # gelecekteki bir tarih için bugünün kuru

        anahtar = f"kur:{k}:{h}:{tarih.isoformat() if tarih else 'son'}"
        sure = GECMIS_SURE_SN if tarih and tarih < date.today() else GUNCEL_SURE_SN

        onbellekte = self._bellekten(anahtar) or self._veritabanindan(anahtar)
        if onbellekte:
            return onbellekte

        canli = self._frankfurter(k, h, tarih)
        if canli:
            self._bellege_yaz(anahtar, canli, sure)
            self._veritabanina_yaz(anahtar, canli, sure)
            return canli

        return self._yedek(k, h)

    def cevir(self, tutar, kaynak: str | None, hedef: str | None = "TRY",
              tarih: date | None = None) -> CeviriSonucu:
        """tutar (str, int, float ya da Decimal) -> hedef para biriminde."""
        if tutar is None:
            raise ValueError("Tutar boş olamaz.")
        miktar = Decimal(str(tutar))
        if not miktar.is_finite():
            raise ValueError("Geçersiz tutar.")
        sonuc = self.oran(kaynak, hedef, tarih)
        return CeviriSonucu(yuvarla(miktar * sonuc.oran), sonuc.oran, sonuc.kaynak, sonuc.tarih)

    def tl(self, tutar, para_birimi: str | None, tarih: date | None = None) -> float:
        """Öneri hesabı için kısa yol: TL karşılığı float olarak (tutar yoksa 0)."""
        if tutar is None:
            return 0.0
        return float(self.cevir(tutar, para_birimi, "TRY", tarih).tutar)

    def onbellegi_temizle(self) -> None:
        with self._kilit:
            self._bellek.clear()
            self._devre_acik_bitis = 0.0

    # ------------------------------------------------------------ önbellek

    def _bellekten(self, anahtar: str) -> KurSonucu | None:
        with self._kilit:
            kayit = self._bellek.get(anahtar)
        if kayit and kayit[0] > self._saat():
            s = kayit[1]
            return KurSonucu(s.oran, "onbellek", s.tarih)
        return None

    def _bellege_yaz(self, anahtar: str, sonuc: KurSonucu, sure: float) -> None:
        with self._kilit:
            self._bellek[anahtar] = (self._saat() + sure, sonuc)

    def _veritabanindan(self, anahtar: str) -> KurSonucu | None:
        if not self._db:
            return None
        try:
            with self._db() as db:
                satir = db.execute(
                    "SELECT content FROM api_cache WHERE key = %s AND expires_at > NOW()",
                    (anahtar,),
                ).fetchone()
        except Exception as hata:  # tablo yoksa ya da DB kapalıysa önbelleksiz devam
            log.warning("api_cache okunamadı: %s", hata)
            return None
        if not satir:
            return None
        veri = json.loads(satir["content"])
        sonuc = KurSonucu(Decimal(str(veri["oran"])), "onbellek", veri.get("tarih"))
        self._bellege_yaz(anahtar, sonuc, 600)  # 10 dk bellekte de tut
        return sonuc

    def _veritabanina_yaz(self, anahtar: str, sonuc: KurSonucu, sure: float) -> None:
        if not self._db:
            return
        try:
            with self._db() as db:
                db.execute(
                    """
                    INSERT INTO api_cache (key, content, expires_at)
                    VALUES (%s, %s, NOW() + (%s * INTERVAL '1 second'))
                    ON CONFLICT (key) DO UPDATE
                    SET content = EXCLUDED.content, expires_at = EXCLUDED.expires_at
                    """,
                    (anahtar, json.dumps({"oran": str(sonuc.oran), "tarih": sonuc.tarih}), int(sure)),
                )
                db.commit()
        except Exception as hata:
            log.warning("api_cache yazılamadı: %s", hata)

    # ------------------------------------------------------------ dış API

    def _frankfurter(self, kaynak: str, hedef: str, tarih: date | None) -> KurSonucu | None:
        if self._saat() < self._devre_acik_bitis:
            return None  # yakın zamanda hata aldık, ağa gitme
        adres = API_ADRESI.format(kaynak=kaynak, hedef=hedef)
        parametre = {"date": tarih.isoformat()} if tarih else None

        for deneme in range(DENEME_SAYISI):
            bekle = BEKLEME_SN[min(deneme, len(BEKLEME_SN) - 1)]
            try:
                with self._istemci_uret() as istemci:
                    cevap = istemci.get(adres, params=parametre)
                if cevap.status_code == 429 or cevap.status_code >= 500:
                    if cevap.status_code == 429:
                        bekle = self._retry_after(cevap, bekle)
                    raise httpx.HTTPStatusError("geçici hata", request=cevap.request, response=cevap)
                if cevap.status_code == 404:
                    return None  # Frankfurter bu para birimini bilmiyor; yedeğe bak
                cevap.raise_for_status()
                veri = cevap.json()
                oran = Decimal(str(veri["rate"]))
                if oran <= 0:
                    raise ValueError("oran sıfır ya da negatif")
                return KurSonucu(oran, "canli", veri.get("date"))
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError) as hata:
                gecici = not isinstance(hata, httpx.HTTPStatusError) or (
                    hata.response.status_code == 429 or hata.response.status_code >= 500
                )
                log.warning("Frankfurter %s/%s deneme %d başarısız: %s",
                            kaynak, hedef, deneme + 1, hata)
                if gecici and deneme + 1 < DENEME_SAYISI:
                    self._uyku(bekle)
                    continue
                break
            except (ValueError, KeyError, TypeError) as hata:
                log.warning("Frankfurter cevabı okunamadı: %s", hata)
                break

        with self._kilit:
            self._devre_acik_bitis = self._saat() + DEVRE_KESIK_SN
        return None

    @staticmethod
    def _retry_after(cevap: httpx.Response, varsayilan: float) -> float:
        try:
            return min(float(cevap.headers.get("Retry-After", varsayilan)), EN_FAZLA_RETRY_AFTER)
        except ValueError:
            return varsayilan

    @staticmethod
    def _yedek(kaynak: str, hedef: str) -> KurSonucu:
        if kaynak not in YEDEK_KURLAR_TL or hedef not in YEDEK_KURLAR_TL:
            raise KurBulunamadi(f"{kaynak} -> {hedef} kuru alınamadı.")
        oran = YEDEK_KURLAR_TL[kaynak] / YEDEK_KURLAR_TL[hedef]
        return KurSonucu(oran.quantize(Decimal("0.000001")), "yedek", None)


def _main_baglanti():
    import main  # döngüsel içe aktarmayı önlemek için geç yüklenir
    return main.conn()


# Uygulama genelinde tek servis: önbellek bütün isteklerce paylaşılır.
servis = KurServisi(db_baglanti=_main_baglanti)
