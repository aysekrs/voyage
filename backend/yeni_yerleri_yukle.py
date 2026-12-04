"""Az gezilecek yeri olan şehirlere yeni yerler ekler (Kişi B, veri).

Kaynak: veri/yeni_yerler.csv
    sehir, ad, kategori, enlem, boylam, ziyaret_suresi (dk),
    fiyat_turu (ucretli / ucretsiz / arastirilacak), tutar, para_birimi, kaynak

Kurallar:
- Aynı şehirde aynı adlı bir yer varsa (büyük/küçük harf, Türkçe harf ve
  aksan farkı önemsiz) eklenmez.
- Aynı şehirde 75 metreden yakın başka bir yer varsa da eklenmez
  (aynı yer başka adla kayıtlı olabilir); bunlar listelenir.
- ucretli -> ortalama_ucret = tutar; ucretsiz -> 0;
  arastirilacak -> boş (hesapta ücretsiz sayılır).
- Eklenen satırlar veri_durumu = 'ek_yer_2026_12' ile işaretlenir; böylece
  gerekirse --geri-al ile topluca silinebilir.
- Ücretler ve süreler tahmindir (ziyaret_suresi_turu = 'TAHMIN');
  ücretli olanların kaynak sütununda "doğrulanmalı" notu vardır.

Kullanım (backend klasöründe):
    python yeni_yerleri_yukle.py            # önce ne yapacağını gösterir, sonra onay ister
    python yeni_yerleri_yukle.py --evet     # onay sormadan ekler
    python yeni_yerleri_yukle.py --geri-al  # bu betiğin eklediği yerleri siler
    python yeni_yerleri_yukle.py --koordinat-guncelle  # eklenmiş yerlerin konumunu CSV'ye göre düzeltir
"""
import csv
import math
import os
import sys
from collections import Counter
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

from havalimani_arama import normalize

KLASOR = Path(__file__).resolve().parent
load_dotenv(KLASOR / ".env")

ETIKET = "ek_yer_2026_12"
YAKIN_METRE = 75
KATEGORILER = {"tarih", "doğa", "yemek", "gece_hayati"}


def baglan():
    url = os.getenv("DATABASE_URL", "").replace("postgresql+psycopg://", "postgresql://")
    if not url:
        raise SystemExit(".env içinde DATABASE_URL yok.")
    return psycopg.connect(url, row_factory=dict_row)


def oku():
    with open(KLASOR / "veri" / "yeni_yerler.csv", encoding="utf-8") as f:
        satirlar = list(csv.DictReader(f))
    for s in satirlar:
        if s["kategori"] not in KATEGORILER:
            raise SystemExit(f"Geçersiz kategori: {s['sehir']} / {s['ad']} -> {s['kategori']}")
        if s["fiyat_turu"] not in ("ucretli", "ucretsiz", "arastirilacak"):
            raise SystemExit(f"Geçersiz fiyat_turu: {s['sehir']} / {s['ad']}")
    return satirlar


def metre(enlem1, boylam1, enlem2, boylam2):
    r = 6_371_000
    p1, p2 = math.radians(enlem1), math.radians(enlem2)
    dp, dl = p2 - p1, math.radians(boylam2 - boylam1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def plan_yap(db, satirlar):
    """Hangi satırların ekleneceğini, hangilerinin neden atlanacağını bulur."""
    sehirler = {normalize(s["ad"]): s for s in db.execute("SELECT sehir_id, ad FROM sehirler").fetchall()}
    yerler = db.execute("SELECT yer_id, sehir_id, ad, enlem, boylam FROM yerler").fetchall()
    sayi_once = Counter(y["sehir_id"] for y in yerler)

    eklenecek, atlanan = [], []
    for s in satirlar:
        sehir = sehirler.get(normalize(s["sehir"]))
        if not sehir:
            atlanan.append((s, "şehir veritabanında yok"))
            continue
        ayni_sehir = [y for y in yerler if y["sehir_id"] == sehir["sehir_id"]]
        enlem, boylam = float(s["enlem"]), float(s["boylam"])
        if any(normalize(y["ad"]) == normalize(s["ad"]) for y in ayni_sehir):
            atlanan.append((s, "aynı adla zaten var"))
            continue
        yakin = next(
            (y for y in ayni_sehir
             if y["enlem"] is not None and y["boylam"] is not None
             and metre(enlem, boylam, y["enlem"], y["boylam"]) < YAKIN_METRE),
            None,
        )
        if yakin:
            atlanan.append((s, f"çok yakında kayıtlı: {yakin['ad']}"))
            continue
        eklenecek.append((s, sehir))
        # Aynı dosyada birbirine çok yakın iki satır varsa ikincisi de atlansın.
        yerler.append({"yer_id": None, "sehir_id": sehir["sehir_id"], "ad": s["ad"],
                       "enlem": enlem, "boylam": boylam})
    return eklenecek, atlanan, sayi_once, sehirler


def ekle(db, eklenecek):
    db.execute("LOCK TABLE yerler IN EXCLUSIVE MODE")
    sonraki = db.execute("SELECT COALESCE(MAX(yer_id), 0) + 1 AS n FROM yerler").fetchone()["n"]
    for s, sehir in eklenecek:
        ucret = {"ucretli": float(s["tutar"] or 0), "ucretsiz": 0.0}.get(s["fiyat_turu"])
        db.execute(
            """
            INSERT INTO yerler (yer_id, sehir_id, ad, kategori, enlem, boylam, ziyaret_suresi,
                                ortalama_ucret, fiyat_para_birimi, fiyat_turu, resmi_kaynak,
                                veri_durumu, ziyaret_suresi_turu)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'TAHMIN')
            """,
            (
                sonraki, sehir["sehir_id"], s["ad"], s["kategori"],
                float(s["enlem"]), float(s["boylam"]), int(s["ziyaret_suresi"]),
                ucret, s["para_birimi"] or None, s["fiyat_turu"], s["kaynak"] or None, ETIKET,
            ),
        )
        sonraki += 1
    # yer_id bir sayaca (sequence) bağlıysa sayacı da ileri al ki uygulama yeni yer eklerken çakışmasın.
    sayac = db.execute("SELECT pg_get_serial_sequence('yerler', 'yer_id') AS ad").fetchone()["ad"]
    if sayac:
        db.execute("SELECT setval(%s, (SELECT MAX(yer_id) FROM yerler))", (sayac,))


def geri_al():
    with baglan() as db:
        n = db.execute("SELECT COUNT(*) AS n FROM yerler WHERE veri_durumu = %s", (ETIKET,)).fetchone()["n"]
        if not n:
            print("Bu betiğin eklediği yer yok.")
            return
        if input(f"{n} yer silinecek. Emin misin? (e/h): ").strip().lower() not in ("e", "evet"):
            print("Hiçbir şey silinmedi.")
            return
        try:
            db.execute("DELETE FROM yerler WHERE veri_durumu = %s", (ETIKET,))
        except psycopg.errors.ForeignKeyViolation:
            raise SystemExit("Silinemedi: bu yerlerden bazıları kayıtlı rotalarda kullanılıyor.")
        print(f"{n} yer silindi.")


def koordinat_guncelle():
    """Daha önce eklenmiş yerlerin konumunu CSV'deki (düzeltilmiş) değerlerle günceller."""
    satirlar = oku()
    with baglan() as db:
        kayitlar = db.execute(
            """SELECT y.yer_id, y.ad, y.enlem, y.boylam, s.ad AS sehir
               FROM yerler y JOIN sehirler s ON s.sehir_id = y.sehir_id
               WHERE y.veri_durumu = %s""",
            (ETIKET,),
        ).fetchall()
        bul = {(normalize(k["sehir"]), normalize(k["ad"])): k for k in kayitlar}
        csv_anahtarlari = {(normalize(s["sehir"]), normalize(s["ad"])) for s in satirlar}
        silinecek = [k for a, k in bul.items() if a not in csv_anahtarlari]
        degisecek = []
        for s in satirlar:
            k = bul.get((normalize(s["sehir"]), normalize(s["ad"])))
            if not k:
                continue
            enlem, boylam = float(s["enlem"]), float(s["boylam"])
            if k["enlem"] is None or metre(enlem, boylam, k["enlem"], k["boylam"]) >= 1:
                degisecek.append((k, enlem, boylam))
        print(f"Bu betiğin eklediği {len(kayitlar)} yerden {len(degisecek)} tanesinin konumu değişecek.")
        for k, enlem, boylam in degisecek[:15]:
            fark = metre(enlem, boylam, k["enlem"], k["boylam"]) if k["enlem"] is not None else 0
            print(f"  - {k['sehir']} / {k['ad']}: {fark:,.0f} m")
        if len(degisecek) > 15:
            print(f"  ... ve {len(degisecek) - 15} yer daha")
        if silinecek:
            print(f"\nCSV'den çıkarılmış {len(silinecek)} yer silinecek (konumu doğrulanamadı ya da başka bir yerin kopyası):")
            for k in silinecek:
                print(f"  - {k['sehir']} / {k['ad']}")
        if not degisecek and not silinecek:
            print("Değişecek bir şey yok.")
            return
        if "--evet" not in sys.argv and input("\nUygulansın mı? (e/h): ").strip().lower() not in ("e", "evet"):
            print("Hiçbir şey değişmedi.")
            return
        for k, enlem, boylam in degisecek:
            db.execute("UPDATE yerler SET enlem = %s, boylam = %s WHERE yer_id = %s", (enlem, boylam, k["yer_id"]))
        try:
            for k in silinecek:
                db.execute("DELETE FROM yerler WHERE yer_id = %s", (k["yer_id"],))
        except psycopg.errors.ForeignKeyViolation:
            raise SystemExit("Silinemedi: çıkarılan yerlerden biri kayıtlı bir rotada kullanılıyor. Hiçbir şey değişmedi.")
        print(f"{len(degisecek)} yerin konumu güncellendi, {len(silinecek)} yer silindi.")


def main():
    if "--geri-al" in sys.argv:
        geri_al()
        return
    if "--koordinat-guncelle" in sys.argv:
        koordinat_guncelle()
        return
    evet = "--evet" in sys.argv
    satirlar = oku()
    with baglan() as db:
        eklenecek, atlanan, sayi_once, sehirler = plan_yap(db, satirlar)
        ad_by_id = {s["sehir_id"]: s["ad"] for s in sehirler.values()}
        artis = Counter(sehir["sehir_id"] for _, sehir in eklenecek)

        print(f"CSV'de {len(satirlar)} yeni yer var.")
        print(f"  Eklenecek: {len(eklenecek)}   Atlanacak: {len(atlanan)}")
        if atlanan:
            print("\nAtlananlar:")
            for s, neden in atlanan:
                print(f"  - {s['sehir']} / {s['ad']}: {neden}")
        print("\nŞehir başına yer sayısı (önce -> sonra):")
        for sehir_id in sorted(artis, key=lambda i: sayi_once[i]):
            print(f"  {ad_by_id[sehir_id]:<16} {sayi_once[sehir_id]:>3} -> {sayi_once[sehir_id] + artis[sehir_id]}")

        if not eklenecek:
            return
        if not evet and input("\nVeritabanına eklensin mi? (e/h): ").strip().lower() not in ("e", "evet"):
            print("Hiçbir şey eklenmedi.")
            return
        ekle(db, eklenecek)
        print(f"{len(eklenecek)} yer eklendi.")


if __name__ == "__main__":
    main()
