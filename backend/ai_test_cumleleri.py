"""VoyageAI - 6. hafta (Kişi B): AI rota isteği için 20 örnek cümle ve beklenen sonuçlar.

İki yerde kullanılır:
* tests/test_rota_istek.py  -> kural tabanlı çözümleyici bu cümleleri doğru anlıyor mu (pytest)
* ai_test.py                -> aynı cümleler gerçek LLM ile de denenir, sonuç tablosu yazılır

Beklenen değerler "en az bunlar olmalı" anlamındadır: LLM ek bir kelime
eklese de beklenenler varsa test geçer. "olmamali" altındakiler kesinlikle
olmamalıdır (örn. "daha az tarih" tarihi tamamen çıkarmamalı).
"saat": isteğin sonunda günde kaç saat gezileceği (şu anki rota günde 5 saat).
"""
from __future__ import annotations

from havalimani_arama import normalize

SEHIR = "İstanbul"
MEVCUT_SAAT = 5
YERLER = [
    ("Ayasofya", "tarih"), ("Topkapı Sarayı", "tarih"), ("İstanbul Arkeoloji Müzeleri", "tarih"),
    ("Pera Müzesi", "tarih"), ("Galata Kulesi", "tarih"), ("Süleymaniye Camii", "tarih"),
    ("Gülhane Parkı", "doğa"), ("Emirgan Korusu", "doğa"), ("Mandabatmaz Kahve", "yemek"),
    ("Kadıköy Çarşısı", "yemek"), ("Kronotrop Kafe", "yemek"), ("Nevizade Sokak", "gece_hayati"),
]

ROTA_TESTLERI = [
    ("Müze yerine kafe olsun", {"cikar_kelimeler": ["müze"], "oncelik_kategoriler": ["yemek"]}),
    ("Müzeleri rotadan çıkar", {"cikar_kelimeler": ["müze"], "olmamali": {"cikar_kategoriler": ["tarih"]}}),
    ("Camileri istemiyorum", {"cikar_kelimeler": ["cami"]}),
    ("Galata Kulesi'ni çıkar", {"cikar_kelimeler": ["galata kulesi"]}),
    ("Topkapı Sarayı mutlaka olsun", {"oncelik_kelimeler": ["topkapı sarayı"]}),
    ("Daha çok doğa istiyorum", {"oncelik_kategoriler": ["doğa"]}),
    ("Gece hayatı da ekle", {"oncelik_kategoriler": ["gece_hayati"]}),
    ("Tarihi yerleri istemiyorum, yeme içme ağırlıklı olsun",
     {"cikar_kategoriler": ["tarih"], "oncelik_kategoriler": ["yemek"]}),
    ("Daha sakin bir program istiyorum, çok yoruluyoruz", {"saat": 3}),
    ("Günde 4 saat gezelim", {"saat": 4}),
    ("Daha yoğun bir rota yap, daha fazla yer görelim", {"saat": 7}),
    ("Rotayı ilk haline döndür", {"sifirla": True}),
    ("Park ve bahçe ekle", {"oncelik_kelimeler": ["park"]}),
    ("Gece hayatı olmasın", {"cikar_kategoriler": ["gece_hayati"]}),
    ("Ayasofya yerine Süleymaniye Camii olsun",
     {"cikar_kelimeler": ["ayasofya"], "oncelik_kelimeler": ["süleymaniye camii"]}),
    ("Müzeleri çıkar ama Pera Müzesi kalsın",
     {"cikar_kelimeler": ["müze"], "oncelik_kelimeler": ["pera müzesi"]}),
    ("Biraz daha az tarih, daha çok yemek", {"oncelik_kategoriler": ["yemek"],
                                            "olmamali": {"cikar_kategoriler": ["tarih"]}}),
    ("Kahve molası için kafe ekle", {"oncelik_kelimeler": ["kafe"]}),
    ("Alışveriş için çarşı da olsun", {"oncelik_kelimeler": ["çarşı"]}),
    ("Yarın hava nasıl olacak?", {"anlasildi": False}),
]


def etkin_saat(sonuc: dict, mevcut: int = MEVCUT_SAAT) -> int:
    """İstekten sonra günde kaç saat gezilecek (itinerary_routes'taki kuralın aynısı)."""
    saat = sonuc["filtre"].get("gunluk_saat") or mevcut
    if sonuc.get("saat_degisim"):
        saat = max(2, min(10, saat + sonuc["saat_degisim"]))
    return saat


def _kelime_var(beklenen: str, liste: list[str]) -> bool:
    b = normalize(beklenen)
    # LLM "camii" ya da "müzeler" yazabilir: kök eşleşmesi yeter
    return any(b in normalize(k) or normalize(k) in b for k in liste if len(normalize(k)) >= 3)


def karsilastir(sonuc: dict, beklenen: dict) -> tuple[bool, list[str]]:
    """(geçti_mi, eksik/yanlış listesi)"""
    sorunlar = []
    filtre = sonuc["filtre"]
    if beklenen.get("anlasildi") is False:
        if sonuc.get("anlasildi"):
            sorunlar.append("rota isteği olmadığı anlaşılmadı")
        return not sorunlar, sorunlar
    if not sonuc.get("anlasildi"):
        sorunlar.append("istek anlaşılmadı")
    for alan in ("cikar_kategoriler", "oncelik_kategoriler"):
        for d in beklenen.get(alan, []):
            if d not in filtre.get(alan, []):
                sorunlar.append(f"{alan}: '{d}' yok")
    for alan in ("cikar_kelimeler", "oncelik_kelimeler"):
        for d in beklenen.get(alan, []):
            if not _kelime_var(d, filtre.get(alan, [])):
                sorunlar.append(f"{alan}: '{d}' yok")
    for alan, degerler in beklenen.get("olmamali", {}).items():
        for d in degerler:
            if d in filtre.get(alan, []):
                sorunlar.append(f"{alan}: '{d}' olmamalıydı")
    if "saat" in beklenen and etkin_saat(sonuc) != beklenen["saat"]:
        sorunlar.append(f"saat {etkin_saat(sonuc)} (beklenen {beklenen['saat']})")
    if beklenen.get("sifirla") and not sonuc.get("sifirla"):
        sorunlar.append("sıfırlama anlaşılmadı")
    return not sorunlar, sorunlar
