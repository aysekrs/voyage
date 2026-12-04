"""Koordinat kontrolünün ikinci turu (Kişi B, veri).

İlk turda bulunamayan ya da yanlış eşleşen yerler için, veri/koordinat_ikinci_tur.csv'deki
daha hedefli aramaları OpenStreetMap'te (Nominatim) yapar. Her aramanın ilk 5 adayını,
tahmini konuma uzaklığıyla birlikte veri/koordinat_ikinci_tur_sonuc.csv'ye yazar.
Seçimi Claude elle yapar; bu betik hiçbir şeyi değiştirmez.

Kullanım (backend klasöründe, internet gerekir; ~2 dakika):
    python koordinat_ikinci_tur.py
"""
import csv
import time
from pathlib import Path

import httpx

from koordinat_dogrula import ADRES, BASLIK, metre

KLASOR = Path(__file__).resolve().parent
GIRDI = KLASOR / "veri" / "koordinat_ikinci_tur.csv"
CIKTI = KLASOR / "veri" / "koordinat_ikinci_tur_sonuc.csv"


def main():
    with open(GIRDI, encoding="utf-8") as f:
        aramalar = list(csv.DictReader(f))
    satirlar = []
    with httpx.Client(headers=BASLIK, timeout=30) as istemci:
        for i, a in enumerate(aramalar, start=1):
            e, b, r = float(a["enlem"]), float(a["boylam"]), float(a["yaricap_derece"])
            params = {
                "q": a["sorgu"], "format": "jsonv2", "limit": 5, "namedetails": 1,
                "countrycodes": a["ulke"], "viewbox": f"{b - r},{e + r},{b + r},{e - r}", "bounded": 1,
            }
            print(f"[{i}/{len(aramalar)}] {a['sehir']} / {a['ad']}  ->  {a['sorgu']}")
            sonuc = []
            for deneme in range(3):
                time.sleep(1.2)
                try:
                    cevap = istemci.get(ADRES, params=params)
                    if cevap.status_code == 429:
                        time.sleep(10)
                        continue
                    cevap.raise_for_status()
                    sonuc = cevap.json()
                    break
                except httpx.HTTPError as hata:
                    print(f"    bağlantı hatası ({hata}); tekrar deneniyor...")
                    time.sleep(5)
            if not sonuc:
                satirlar.append({**a, "sira": 0, "osm_adi": "", "osm_turu": "", "bulunan_enlem": "",
                                 "bulunan_boylam": "", "uzaklik_m": "", "osm_linki": ""})
            for sira, s in enumerate(sonuc, start=1):
                be, bb = float(s["lat"]), float(s["lon"])
                satirlar.append({
                    **a, "sira": sira,
                    "osm_adi": s.get("name") or s.get("display_name", "").split(",")[0],
                    "osm_turu": f"{s.get('category')}/{s.get('type')}",
                    "bulunan_enlem": round(be, 6), "bulunan_boylam": round(bb, 6),
                    "uzaklik_m": round(metre(e, b, be, bb)),
                    "osm_linki": f"https://www.openstreetmap.org/{s.get('osm_type')}/{s.get('osm_id')}",
                })
            print(f"    {len(sonuc)} aday")
    with open(CIKTI, "w", encoding="utf-8", newline="") as f:
        yazar = csv.DictWriter(f, fieldnames=list(satirlar[0].keys()))
        yazar.writeheader()
        yazar.writerows(satirlar)
    print(f"\nBitti. Sonuç: {CIKTI}")


if __name__ == "__main__":
    main()
