"""8. hafta (Ayşe Kıraş): şehir ve yer verisinin tam kopyasını CSV'ye yazar.

Neden: repodaki voyageai_sehirler.csv / voyageai_yerler.csv eksik (275 yerin hiçbirinde
koordinat ve ziyaret süresi, 88 şehrin hiçbirinde puan ve günlük yemek maliyeti yok).
Asıl veri ekip üyelerinin veritabanlarında. Docker ile ya da internetteki sunucuda
sıfırdan kurulumda bu yüzden rota ve öneriler eksik çıkıyordu.

Bu betik, verisi tam olan bir veritabanından iki dosya üretir:
    veri/sehirler_tam.csv   (sehirler tablosunun bütün sütunları)
    veri/yerler_tam.csv     (yerler tablosunun bütün sütunları)
kurulum.py boş veritabanına önce bu dosyaları yükler (şehir ve yer numaraları korunur).
Kullanıcı, seyahat ya da masraf bilgisi içermez.

Kullanım (backend klasöründe, verisi tam olan bilgisayarda):
    python veri_disari_aktar.py
Sonra iki CSV dosyasını commit'leyin.
"""
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

KLASOR = Path(__file__).resolve().parent
TABLOLAR = (("sehirler", "sehir_id"), ("yerler", "yer_id"))


def main() -> None:
    load_dotenv(KLASOR / ".env")
    url = os.getenv("DATABASE_URL", "").replace("postgresql+psycopg://", "postgresql://")
    if not url:
        raise SystemExit("backend/.env içinde DATABASE_URL yok.")

    (KLASOR / "veri").mkdir(exist_ok=True)
    with psycopg.connect(url) as db:
        for tablo, anahtar in TABLOLAR:
            sayi = db.execute(f"SELECT COUNT(*) FROM {tablo}").fetchone()[0]
            yol = KLASOR / "veri" / f"{tablo}_tam.csv"
            with db.cursor() as cur, open(yol, "wb") as dosya:
                with cur.copy(
                    f"COPY (SELECT * FROM {tablo} ORDER BY {anahtar}) "
                    "TO STDOUT WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')"
                ) as kopya:
                    for parca in kopya:
                        dosya.write(parca)
            print(f"{tablo}: {sayi} satır -> {yol.relative_to(KLASOR)}")

        eksik = db.execute(
            "SELECT COUNT(*) FROM yerler WHERE enlem IS NULL OR boylam IS NULL"
        ).fetchone()[0]
        if eksik:
            print(f"Not: {eksik} yerin koordinatı boş (haritada ve rotada görünmezler).")


if __name__ == "__main__":
    main()
