"""8. hafta (Ayşe Kıraş): boş bir veritabanını tek komutla kullanıma hazırlar.

Docker'da backend her açıldığında bu betik çalışır (docker-baslat.sh). Elle de
çalıştırılabilir:   python kurulum.py          (demo verisi için: --demo)

Adımlar (hepsi tekrar çalıştırılabilir; var olan veriye dokunmaz):
 1. Veritabanı açılana kadar bekle (Docker'da Postgres backend'den geç açılabilir)
 2. sehirler / yerler tabloları yoksa oluştur (city_models.py'deki tanımla).
    Bu iki tablo migration'larda oluşturulmuyor; eskiden Kişi B'nin veritabanı
    yedeğinden geliyordu. Migration'lar onlara sadece sütun ekliyor.
 3. yerel_veritabani_hazirla.py: trips / trip_members / preferences ilk halleri
 4. alembic upgrade head: bütün migration'lar (havalimanları dahil)
 5. sehirler boşsa veriyi yükle: 88 şehir + yerler (voyageai_seed.py),
    yeni yerler (yeni_yerleri_yukle.py), giriş ücretleri (ucretleri_yukle.py)
 6. --demo verildiyse (ya da DEMO_VERI=true) demo kullanıcı ve seyahatler
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parent


def adim(yazi: str) -> None:
    print(f"\n=== {yazi}", flush=True)


def calistir(*komut: str) -> None:
    print("$", " ".join(komut), flush=True)
    subprocess.run([sys.executable, *komut], cwd=BACKEND, check=True)


def psycopg_adresi() -> str:
    url = os.environ.get("DATABASE_URL", "")
    if not url:
        sys.exit("DATABASE_URL tanımlı değil (backend/.env ya da docker-compose).")
    return url.replace("postgresql+psycopg://", "postgresql://")


def veritabanini_bekle(url: str, sure_sn: int = 60) -> None:
    import psycopg

    bitis = time.monotonic() + sure_sn
    while True:
        try:
            with psycopg.connect(url, connect_timeout=3) as db:
                db.execute("SELECT 1")
            print("Veritabanı hazır.")
            return
        except psycopg.OperationalError as hata:
            if time.monotonic() > bitis:
                sys.exit(f"Veritabanına {sure_sn} sn içinde bağlanılamadı: {hata}")
            print("Veritabanı bekleniyor…", flush=True)
            time.sleep(2)


def sehir_tablolarini_olustur() -> None:
    from city_models import Sehir, Yer  # noqa: F401  (tabloları Base'e kaydeder)
    from database import Base, engine

    Base.metadata.create_all(engine, tables=[Sehir.__table__, Yer.__table__])


def sehir_sayisi(url: str) -> int:
    import psycopg

    with psycopg.connect(url) as db:
        return db.execute("SELECT COUNT(*) FROM sehirler").fetchone()[0]


def main() -> None:
    from dotenv import load_dotenv

    load_dotenv(BACKEND / ".env")  # docker-compose'daki değerler önceliklidir
    url = psycopg_adresi()

    adim("1/6 Veritabanı bekleniyor")
    veritabanini_bekle(url)

    adim("2/6 Şehir ve yer tabloları")
    sehir_tablolarini_olustur()

    adim("3/6 Seyahat tablolarının ilk hali")
    calistir("yerel_veritabani_hazirla.py")

    adim("4/6 Migration'lar")
    calistir("-m", "alembic", "upgrade", "head")

    adim("5/6 Şehir ve yer verisi")
    if sehir_sayisi(url) == 0:
        calistir("voyageai_seed.py")
        calistir("yeni_yerleri_yukle.py", "--evet")
        calistir("ucretleri_yukle.py", "--evet")
    else:
        print("Şehirler zaten yüklü, atlandı.")

    adim("6/6 Demo verisi")
    if "--demo" in sys.argv or os.environ.get("DEMO_VERI", "").lower() == "true":
        calistir("demo_veri.py")
    else:
        print("İstenmedi (DEMO_VERI=true ile açılır).")

    print("\nKurulum tamam.", flush=True)


if __name__ == "__main__":
    main()
