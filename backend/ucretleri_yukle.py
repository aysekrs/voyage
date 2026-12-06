"""Gezilecek yerlerin giriş ücretlerini veritabanına yazar (Kişi B, veri).

Kaynak: veri/yer_ucretleri.csv
    yer_id, sehir, ad, fiyat_turu, tutar, para_birimi, kaynak, kontrol_tarihi, not

fiyat_turu:
    ucretli       -> ortalama_ucret = tutar, fiyat_para_birimi = para_birimi
    ucretsiz      -> ortalama_ucret = 0 (kamuya açık alan: meydan, park, sokak...)
    kapali        -> yer kalıcı olarak kapanmış: rotaya ve yer listesine girmez
    arastirilacak -> dokunulmaz (fiyatı henüz bulunmadı; hesapta ücretsiz sayılır)

Yazılan sütunlar: ortalama_ucret, fiyat_para_birimi, fiyat_turu, resmi_kaynak,
fiyat_kontrol_tarihi. Yer, önce yer_id ile bulunur; id'deki adla CSV'deki ad
uyuşmazsa (başka bir veritabanı) şehir + ad ile aranır. Bulunamayanlar listelenir.

Fiyat kuralı: yetişkin tam bilet. Türkiye'deki yerlerde T.C. vatandaşı fiyatı (TL),
diğer ülkelerde yerin kendi para birimindeki resmi fiyat. Hesapta TL'ye A'nın
kur servisiyle çevrilir.

Kullanım (backend klasöründe):
    python ucretleri_yukle.py            # önce ne yapacağını gösterir, sonra onay ister
    python ucretleri_yukle.py --evet     # onay sormadan yazar
"""
import csv
import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

from havalimani_arama import normalize

KLASOR = Path(__file__).resolve().parent
load_dotenv(KLASOR / ".env")


def baglan():
    url = os.getenv("DATABASE_URL", "").replace("postgresql+psycopg://", "postgresql://")
    if not url:
        raise SystemExit(".env içinde DATABASE_URL yok.")
    return psycopg.connect(url, row_factory=dict_row)


def oku():
    with open(KLASOR / "veri" / "yer_ucretleri.csv", encoding="utf-8") as f:
        return [s for s in csv.DictReader(f) if s["fiyat_turu"] in ("ucretli", "ucretsiz", "kapali")]


def bul(db, satir, yerler_id, yerler_ad):
    yer = yerler_id.get(int(satir["yer_id"]))
    if yer and normalize(yer["ad"]) == normalize(satir["ad"]):
        return yer
    return yerler_ad.get((normalize(satir["sehir"]), normalize(satir["ad"])))


def main():
    evet = "--evet" in sys.argv
    satirlar = oku()
    with baglan() as db:
        kayitlar = db.execute(
            "SELECT y.yer_id, y.ad, s.ad AS sehir FROM yerler y JOIN sehirler s ON s.sehir_id = y.sehir_id"
        ).fetchall()
        yerler_id = {k["yer_id"]: k for k in kayitlar}
        yerler_ad = {(normalize(k["sehir"]), normalize(k["ad"])): k for k in kayitlar}

        eslesen, bulunamayan = [], []
        for s in satirlar:
            yer = bul(db, s, yerler_id, yerler_ad)
            (eslesen if yer else bulunamayan).append((s, yer))

        tur = {t: sum(1 for s, _ in eslesen if s["fiyat_turu"] == t) for t in ("ucretli", "ucretsiz", "kapali")}
        print(f"CSV'de bilgisi belli {len(satirlar)} yer var.")
        print(f"  Veritabanında bulunan: {len(eslesen)} ({tur['ucretli']} ücretli, "
              f"{tur['ucretsiz']} ücretsiz, {tur['kapali']} kapalı)")
        if bulunamayan:
            print(f"  Bulunamayan: {len(bulunamayan)}")
            for s, _ in bulunamayan[:20]:
                print(f"    - {s['sehir']} / {s['ad']}")
        if not eslesen:
            return
        if not evet and input("Veritabanına yazılsın mı? (e/h): ").strip().lower() not in ("e", "evet"):
            print("Hiçbir şey yazılmadı.")
            return

        for s, yer in eslesen:
            ucretli_mi = s["fiyat_turu"] == "ucretli"
            db.execute(
                """
                UPDATE yerler
                SET ortalama_ucret = %s, fiyat_para_birimi = %s, fiyat_turu = %s,
                    resmi_kaynak = COALESCE(NULLIF(%s, ''), resmi_kaynak),
                    fiyat_kontrol_tarihi = %s
                WHERE yer_id = %s
                """,
                (
                    float(s["tutar"]) if ucretli_mi else 0,
                    s["para_birimi"] or None if ucretli_mi else None,
                    s["fiyat_turu"],
                    s["kaynak"],
                    s["kontrol_tarihi"] or None,
                    yer["yer_id"],
                ),
            )
        print(f"{len(eslesen)} yerin ücret bilgisi yazıldı.")


if __name__ == "__main__":
    main()
