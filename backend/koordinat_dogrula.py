"""veri/yeni_yerler.csv'deki yerlerin koordinatlarını OpenStreetMap'ten kontrol eder (Kişi B, veri).

Her yer, `osm_arama` sütunundaki yerel adıyla OpenStreetMap'in arama servisinde
(Nominatim) aranır. Arama önce yerin bulunduğu bölgeyle sınırlanır, böylece
başka şehirdeki aynı adlı yer seçilmez. Bulunan adaylar ad benzerliği, yer türü
ve uzaklığa göre puanlanır, en iyisi seçilir.

Veritabanına ve yeni_yerler.csv'ye DOKUNMAZ. Sonucu şu dosyaya yazar:
    veri/koordinat_kontrol.csv
        durum: AYNI (100 m'den az fark) / DUZELTILDI / SUPHELI / BULUNAMADI

Servisin kuralı gereği saniyede en fazla 1 istek atılır; 570 yer yaklaşık
15-25 dakika sürer. Cevaplar veri/osm_onbellek.json'a kaydedilir: yarıda
kesilirse tekrar çalıştırınca kaldığı yerden devam eder.

Kullanım (backend klasöründe, internet gerekir):
    python koordinat_dogrula.py
"""
import csv
import difflib
import json
import math
import time
from pathlib import Path

import httpx

from havalimani_arama import normalize

KLASOR = Path(__file__).resolve().parent
GIRDI = KLASOR / "veri" / "yeni_yerler.csv"
CIKTI = KLASOR / "veri" / "koordinat_kontrol.csv"
ONBELLEK = KLASOR / "veri" / "osm_onbellek.json"
SEHIRLER = KLASOR / "voyageai_sehirler.csv"

ADRES = "https://nominatim.openstreetmap.org/search"
BASLIK = {"User-Agent": "VoyageAI-bitirme-projesi/1.0 (Tekirdag Namik Kemal Universitesi ogrenci projesi)"}
ULKE_KODU = {
    "Almanya": "de", "Avusturya": "at", "Belçika": "be", "Fransa": "fr", "Hollanda": "nl",
    "İspanya": "es", "İsviçre": "ch", "İtalya": "it", "Mısır": "eg", "Portekiz": "pt", "Türkiye": "tr",
}
# Gezilecek yer olma ihtimali yüksek OSM türleri biraz öne alınır.
IYI_SINIFLAR = {"tourism", "historic", "leisure", "natural", "amenity", "building", "place",
                "man_made", "waterway", "highway", "railway", "aerialway", "shop", "craft"}
ARALIK_DERECE = 0.3    # tahmini konumun çevresinde ±0,3° (~30 km) içinde ara
AYNI_METRE = 100
SUPHELI_KM = 15


def metre(e1, b1, e2, b2):
    r = 6_371_000
    p1, p2 = math.radians(e1), math.radians(e2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b2 - b1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def benzerlik(aranan, aday):
    """0-1 arası ad benzerliği. Adaydaki bütün dillerdeki adlara bakılır."""
    hedef = normalize(aranan)
    adlar = {aday.get("name") or ""}
    adlar.update((aday.get("namedetails") or {}).values())
    adlar.add((aday.get("display_name") or "").split(",")[0])
    en_iyi = 0.0
    for ad in adlar:
        ad = normalize(ad)
        if not ad:
            continue
        oran = difflib.SequenceMatcher(None, hedef, ad).ratio()
        if hedef and (hedef in ad or ad in hedef):
            oran = max(oran, 0.85)
        en_iyi = max(en_iyi, oran)
    return en_iyi


class Arayici:
    def __init__(self):
        self.onbellek = json.loads(ONBELLEK.read_text(encoding="utf-8")) if ONBELLEK.exists() else {}
        self.istemci = httpx.Client(headers=BASLIK, timeout=30)
        self.son = 0.0

    def ara(self, **params):
        params = {"format": "jsonv2", "limit": 10, "namedetails": 1, **params}
        anahtar = json.dumps(params, sort_keys=True, ensure_ascii=False)
        if anahtar in self.onbellek:
            return self.onbellek[anahtar]
        for deneme in range(4):
            bekle = 1.1 - (time.time() - self.son)
            if bekle > 0:
                time.sleep(bekle)
            self.son = time.time()
            try:
                cevap = self.istemci.get(ADRES, params=params)
                if cevap.status_code == 429:
                    time.sleep(10 * (deneme + 1))
                    continue
                cevap.raise_for_status()
                sonuc = cevap.json()
                self.onbellek[anahtar] = sonuc
                return sonuc
            except httpx.HTTPError as hata:
                print(f"    bağlantı hatası ({hata}); tekrar deneniyor...")
                time.sleep(5 * (deneme + 1))
        return None

    def kaydet(self):
        ONBELLEK.write_text(json.dumps(self.onbellek, ensure_ascii=False), encoding="utf-8")


def en_iyi_aday(adaylar, satir, enlem, boylam):
    secilen, en_puan = None, -1e9
    for a in adaylar or []:
        e, b = float(a["lat"]), float(a["lon"])
        km = metre(enlem, boylam, e, b) / 1000
        benz = max(benzerlik(satir["osm_arama"], a), benzerlik(satir["ad"], a))
        puan = benz * 10 - km * 0.15 + (1 if a.get("category") in IYI_SINIFLAR else 0)
        if puan > en_puan:
            secilen, en_puan = {**a, "_km": km, "_benz": benz}, puan
    return secilen


def main():
    with open(SEHIRLER, encoding="utf-8-sig") as f:
        ulke = {s["ad"]: s["ulke"] for s in csv.DictReader(f)}
    with open(GIRDI, encoding="utf-8") as f:
        satirlar = list(csv.DictReader(f))

    arayici = Arayici()
    sonuclar = []
    try:
        for i, s in enumerate(satirlar, start=1):
            enlem, boylam = float(s["enlem"]), float(s["boylam"])
            kod = ULKE_KODU.get(ulke.get(s["sehir"], ""), "")
            kutu = f"{boylam - ARALIK_DERECE},{enlem + ARALIK_DERECE},{boylam + ARALIK_DERECE},{enlem - ARALIK_DERECE}"
            print(f"[{i}/{len(satirlar)}] {s['sehir']} / {s['ad']}  ->  {s['osm_arama']}")

            # 1) Yerel adla, bölgeyle sınırlı arama
            aday = en_iyi_aday(arayici.ara(q=s["osm_arama"], countrycodes=kod, viewbox=kutu, bounded=1), s, enlem, boylam)
            # 2) Bulunamazsa ya da adı pek uymuyorsa: "yerel ad, şehir" ile, sınırsız
            if not aday or aday["_benz"] < 0.6:
                ikinci = en_iyi_aday(arayici.ara(q=f"{s['osm_arama']}, {s['sehir']}", countrycodes=kod), s, enlem, boylam)
                if ikinci and ikinci["_km"] < SUPHELI_KM * 3 and (not aday or ikinci["_benz"] > aday["_benz"]):
                    aday = ikinci
            # 3) Hâlâ yoksa: Türkçe adla, bölgeyle sınırlı
            if not aday or aday["_benz"] < 0.6:
                ucuncu = en_iyi_aday(arayici.ara(q=s["ad"], countrycodes=kod, viewbox=kutu, bounded=1), s, enlem, boylam)
                if ucuncu and (not aday or ucuncu["_benz"] > aday["_benz"]):
                    aday = ucuncu

            kayit = {
                "sehir": s["sehir"], "ad": s["ad"], "osm_arama": s["osm_arama"],
                "eski_enlem": enlem, "eski_boylam": boylam,
                "yeni_enlem": "", "yeni_boylam": "", "fark_m": "", "osm_adi": "", "osm_turu": "",
                "benzerlik": "", "osm_linki": "", "durum": "BULUNAMADI",
            }
            if aday:
                e, b = round(float(aday["lat"]), 6), round(float(aday["lon"]), 6)
                fark = metre(enlem, boylam, e, b)
                if aday["_benz"] < 0.6 or aday["_km"] > SUPHELI_KM:
                    durum = "SUPHELI"
                elif fark < AYNI_METRE:
                    durum = "AYNI"
                else:
                    durum = "DUZELTILDI"
                kayit.update({
                    "yeni_enlem": e, "yeni_boylam": b, "fark_m": round(fark),
                    "osm_adi": aday.get("name") or aday.get("display_name", "").split(",")[0],
                    "osm_turu": f"{aday.get('category')}/{aday.get('type')}",
                    "benzerlik": round(aday["_benz"], 2),
                    "osm_linki": f"https://www.openstreetmap.org/{aday.get('osm_type')}/{aday.get('osm_id')}",
                    "durum": durum,
                })
            print(f"    {kayit['durum']}  {kayit['osm_adi']}  ({kayit['fark_m']} m fark)")
            sonuclar.append(kayit)
            if i % 20 == 0:
                arayici.kaydet()
    finally:
        arayici.kaydet()

    with open(CIKTI, "w", encoding="utf-8", newline="") as f:
        yazar = csv.DictWriter(f, fieldnames=list(sonuclar[0].keys()))
        yazar.writeheader()
        yazar.writerows(sonuclar)

    sayac = {}
    for k in sonuclar:
        sayac[k["durum"]] = sayac.get(k["durum"], 0) + 1
    print("\nBitti:", ", ".join(f"{d}: {n}" for d, n in sorted(sayac.items())))
    print(f"Sonuç dosyası: {CIKTI}")


if __name__ == "__main__":
    main()
