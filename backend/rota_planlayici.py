"""VoyageAI - yerleri günlere bölme ve yol süresi tahmini (hafta 3-4).

Bu dosya veritabanına bağlanmaz; sadece hesap yapar. Bu yüzden
tests/test_rota.py ile veritabanı olmadan test edilebilir.

Yöntem:
1. Bütün yerler Nearest Neighbor + 2-opt ile tek bir tura dizilir.
   Böylece birbirine yakın yerler turda art arda gelir.
2. Tur sırayla günlere doldurulur: ziyaret süresi + yol süresi günlük
   limiti aşınca bir sonraki güne geçilir. Her gün haritada tek bir
   bölgeye düşer; şehrin iki ucu aynı güne karışmaz.
3. Her günün kendi içindeki sırası tekrar NN + 2-opt ile iyileştirilir.
"""
from rota_algoritmasi import haversine, nearest_neighbor, rota_mesafesi, rota_olustur
from rota_filtre import filtre_temizle, yerleri_sec

# Kuş uçuşu mesafe gerçek yoldan kısadır; şehir içi ortalama sapma payı.
YOL_KATSAYISI = 1.3
# Bu mesafeye kadar yürünür, üstünde toplu taşıma/taksi varsayılır.
YURUME_SINIRI_KM = 1.5
YURUME_HIZI_KMSA = 4.5
TOPLU_TASIMA_HIZI_KMSA = 18.0
TOPLU_TASIMA_BEKLEME_DK = 10

ALGORITMA = "nearest_neighbor + 2-opt (bolgesel gun bolme)"
UYARI = ("Mesafeler kus ucusudur. Yol sureleri tahminidir (1.5 km'ye kadar yuruyus, "
         "ustu toplu tasima); gercek yol tarifi degildir.")


def yol_suresi_dk(kus_ucusu_km: float) -> int:
    """İki durak arası tahmini yol süresi (dakika). Gerçek yol tarifi değildir."""
    if kus_ucusu_km <= 0:
        return 0
    if kus_ucusu_km <= YURUME_SINIRI_KM:
        return max(1, round(_yurume_dk(kus_ucusu_km)))
    toplu_tasima = TOPLU_TASIMA_BEKLEME_DK + kus_ucusu_km * YOL_KATSAYISI / TOPLU_TASIMA_HIZI_KMSA * 60
    # Sınırın hemen üstü, sınırdaki yürüyüşten kısa sürmesin (süre mesafeyle azalmamalı).
    return round(max(toplu_tasima, _yurume_dk(YURUME_SINIRI_KM)))


def _yurume_dk(kus_ucusu_km: float) -> float:
    return kus_ucusu_km * YOL_KATSAYISI / YURUME_HIZI_KMSA * 60


def _mesafe(a: dict, b: dict) -> float:
    return haversine(a["lat"], a["lon"], b["lat"], b["lon"])


def gunlere_bol(yerler: list[dict], gun_sayisi: int, gunluk_dk: int) -> tuple[list[list[dict]], list[dict]]:
    """Yerleri günlere böler.

    yerler: her biri en az {"id", "lat", "lon", "ziyaret_suresi"} içeren sözlükler.
    Döner: (gunler, sigmayanlar). gunler uzunluğu her zaman gun_sayisi'dır.
    """
    gunler: list[list[dict]] = [[] for _ in range(gun_sayisi)]
    if not yerler or gun_sayisi <= 0:
        return gunler, list(yerler)

    tur = rota_olustur(list(yerler))["rota"]

    # Her şey rahat sığıyorsa yükü günlere dengeli dağıt (ilk günler dolup
    # son günler boş kalmasın). Sığmıyorsa hedef = günlük limit.
    tur_toplam_dk = gun_toplam_dk(tur)
    hedef_dk = min(gunluk_dk, -(-tur_toplam_dk * 11 // (10 * gun_sayisi)))

    sigmayanlar: list[dict] = []
    gun_no = 0
    kullanilan_dk = 0
    for yer in tur:
        sure = yer["ziyaret_suresi"]
        if sure > gunluk_dk:
            # Tek başına bir güne bile sığmıyor.
            sigmayanlar.append(yer)
            continue

        while True:
            bugun = gunler[gun_no]
            son_gun = gun_no == gun_sayisi - 1
            yol = yol_suresi_dk(_mesafe(bugun[-1], yer)) if bugun else 0
            sinir = gunluk_dk if son_gun else hedef_dk
            if kullanilan_dk + yol + sure <= sinir or (not bugun and sure <= gunluk_dk):
                bugun.append(yer)
                kullanilan_dk += yol + sure
                break
            if son_gun:
                # Son gün doldu: bu yeri atla, sıradaki (belki daha kısa) yerleri dene.
                sigmayanlar.append(yer)
                break
            gun_no += 1
            kullanilan_dk = 0

    # Gün içi sırayı iyileştir; 2-opt yol süresini artırmaz ama
    # yine de limit aşılırsa sondaki yeri çıkar (güvenlik).
    for i, gun in enumerate(gunler):
        sirali = rota_olustur(gun)["rota"]
        while sirali and gun_toplam_dk(sirali) > gunluk_dk:
            sigmayanlar.append(sirali.pop())
        gunler[i] = sirali

    # 8. hafta: tur sırayla doldurulunca bir yer o güne sığmazsa sonraki güne
    # geçiliyor ve önceki günde boş saat kalıyordu (ör. Paris, 4 gün x 7 saat:
    # günler 3-4 saatte kalırken 17 yer dışarıda). Dışarıda kalanları boş yeri
    # olan günlere, en az yol süresi ekleyen yere yerleştir.
    # Sıra iyileşince yol kısalıp yeni boşluk açılabilir: değişmeyene kadar tekrarla
    for _ in range(5):
        onceki = len(sigmayanlar)
        sigmayanlar = bosluklari_doldur(gunler, sigmayanlar, gunluk_dk)
        if len(sigmayanlar) == onceki:
            break
    return gunler, sigmayanlar


def bosluklari_doldur(gunler: list[list[dict]], sigmayanlar: list[dict], gunluk_dk: int) -> list[dict]:
    """Sığmayan yerleri günlük limiti aşmadan günlere ekler (en ucuz ekleme).
    gunler yerinde değişir; hâlâ sığmayanları döndürür. Kısa ziyaretler önce
    denenir, böylece aynı boşluğa daha çok yer girer."""
    kalanlar = []
    for yer in sorted(sigmayanlar, key=lambda y: y["ziyaret_suresi"]):
        en_iyi = None  # (eklenen_dk, gün_toplamı, gün_no, sıra)
        for gun_no, gun in enumerate(gunler):
            onceki_toplam = gun_toplam_dk(gun)
            if onceki_toplam + yer["ziyaret_suresi"] > gunluk_dk:
                continue
            for sira in range(len(gun) + 1):
                yeni_toplam = gun_toplam_dk(gun[:sira] + [yer] + gun[sira:])
                if yeni_toplam > gunluk_dk:
                    continue
                aday = (yeni_toplam - onceki_toplam, onceki_toplam, gun_no, sira)
                if en_iyi is None or aday < en_iyi:
                    en_iyi = aday
        if en_iyi is None:
            kalanlar.append(yer)
            continue
        _, _, gun_no, sira = en_iyi
        gunler[gun_no].insert(sira, yer)

    # Eklemelerden sonra gün içi sırayı yeniden iyileştir (limiti aşarsa eski sıra kalır)
    for i, gun in enumerate(gunler):
        sirali = rota_olustur(gun)["rota"]
        if gun_toplam_dk(sirali) <= gun_toplam_dk(gun):
            gunler[i] = sirali
    return kalanlar


def gun_toplam_dk(gun: list[dict]) -> int:
    """Bir günün ziyaret + yol süresi toplamı (dakika)."""
    toplam = sum(y["ziyaret_suresi"] for y in gun)
    for onceki, sonraki in zip(gun, gun[1:]):
        toplam += yol_suresi_dk(_mesafe(onceki, sonraki))
    return toplam


def rota_hesapla(sehir: dict, uygun_yerler: list[dict], sayac: dict, destination_id: int,
                 days: int, hours_per_day: int, filtre: dict | None = None,
                 include_candidates: bool = False) -> dict:
    """Uygun yerlerden (koordinatı ve süresi olan) API cevabını üretir.
    6. hafta: filtre verilirse önce yerler süzülür (rota_filtre.py).
    Veritabanına bağlanmaz; rota_servisi.rota_uret() yerleri okuyup bunu çağırır."""
    filtre = filtre_temizle(filtre)
    if filtre["gunluk_saat"]:
        hours_per_day = filtre["gunluk_saat"]
    gunluk_limit = hours_per_day * 60

    secilen, filtrelenen = yerleri_sec(uygun_yerler, filtre, days * gunluk_limit)
    gun_listesi, sigmayan_yerler = gunlere_bol(secilen, days, gunluk_limit)
    # Öncelik yüzünden seçilmeyen (kapasiteye sığmayan) yerler de "sığmayan" sayılır
    secilen_idler = {y["id"] for y in secilen}
    filtrelenen_idler = {y["id"] for y in filtrelenen}
    sigmayan_yerler += [y for y in uygun_yerler
                        if y["id"] not in secilen_idler and y["id"] not in filtrelenen_idler]

    gunler = []
    toplam_mesafe = 0.0
    toplam_yol_dk = 0
    for gun_no, sirali_yerler in enumerate(gun_listesi, 1):
        nn_mesafe = rota_mesafesi(nearest_neighbor(sirali_yerler)) if sirali_yerler else 0.0
        duraklar = []
        onceki = None
        gun_mesafe = 0.0
        gun_yol_dk = 0
        for sira, yer in enumerate(sirali_yerler, 1):
            mesafe_km = 0.0
            if onceki is not None:
                mesafe_km = haversine(onceki["lat"], onceki["lon"], yer["lat"], yer["lon"])
            yol_dk = yol_suresi_dk(mesafe_km)
            gun_mesafe += mesafe_km
            gun_yol_dk += yol_dk
            duraklar.append({
                "order": sira,
                "place_id": yer["id"],
                "name": yer["ad"],
                "category": yer["kategori"],
                "latitude": yer["lat"],
                "longitude": yer["lon"],
                "visit_minutes": yer["ziyaret_suresi"],
                "distance_from_previous_km": round(mesafe_km, 3),
                "travel_minutes": yol_dk,
                "coordinate_status": yer["coordinate_status"],
            })
            onceki = yer

        ziyaret_dk = sum(y["ziyaret_suresi"] for y in sirali_yerler)
        gunler.append({
            "day": gun_no,
            "places": duraklar,
            "visit_minutes": ziyaret_dk,
            "travel_minutes": gun_yol_dk,
            "total_minutes": ziyaret_dk + gun_yol_dk,
            "distance_km": round(gun_mesafe, 3),
            "distance_before_2opt_km": round(max(nn_mesafe, gun_mesafe), 3),
        })
        toplam_mesafe += gun_mesafe
        toplam_yol_dk += gun_yol_dk

    return {
        "destination_id": destination_id,
        "city": sehir["ad"],
        "country": sehir["ulke"],
        "days": days,
        "hours_per_day": hours_per_day,
        "algorithm": ALGORITMA,
        "distance_type": "straight_line",
        "coordinate_source": "yerler + koordinat_adaylari (TEST)" if include_candidates else "yerler",
        "test_mode": include_candidates,
        "candidate_places_available": sayac.get("aday", 0),
        "total_distance_km": round(toplam_mesafe, 3),
        "total_travel_minutes": toplam_yol_dk,
        "routed_places": sum(len(g["places"]) for g in gunler),
        "filter": filtre,
        "excluded": {
            "missing_or_invalid_coordinates": sayac.get("koordinatsiz", 0),
            "missing_visit_duration": sayac.get("suresiz", 0),
            "not_fitting_in_days": len(sigmayan_yerler),
            "filtered_out": len(filtrelenen),
        },
        "not_fitting_places": [
            {"place_id": y["id"], "name": y["ad"], "visit_minutes": y["ziyaret_suresi"]}
            for y in sigmayan_yerler
        ],
        "filtered_out_places": [
            {"place_id": y["id"], "name": y["ad"], "category": y["kategori"]}
            for y in filtrelenen
        ],
        "itinerary": gunler,
        "warning": ("TEST MODU: Bazi koordinatlar dogrulanmamis adaylardir. "
                    "Gercek ziyaret/giris noktasi olarak kullanmayin. " if include_candidates else "")
                   + UYARI,
    }
