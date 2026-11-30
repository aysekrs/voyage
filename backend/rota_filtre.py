"""VoyageAI - 6. hafta (Kişi B): rota filtresi.

Kullanıcının "müze yerine kafe" gibi isteği önce bir filtreye çevrilir
(rota_istek.py), sonra bu dosya filtreyi yerlere uygular. Veritabanına
bağlanmaz, bu yüzden tests/test_rota_istek.py ile kolayca test edilir.

Filtre bir sözlüktür (hepsi isteğe bağlı):
    cikar_kategoriler  : rotadan tamamen çıkacak kategoriler   ["tarih"]
    oncelik_kategoriler: öne alınacak kategoriler              ["yemek"]
    cikar_kelimeler    : adında bu kelime geçen yerler çıkar   ["müze"]
    oncelik_kelimeler  : adında bu kelime geçen yerler öne     ["kafe", "galata kulesi"]
    gunluk_saat        : günde kaç saat gezilecek (1-12)
"""
from __future__ import annotations

import re

from havalimani_arama import normalize

KATEGORILER = ("tarih", "doğa", "yemek", "gece_hayati")
KATEGORI_ADLARI = {
    "tarih": "tarih/kültür",
    "doğa": "doğa",
    "yemek": "yeme-içme",
    "gece_hayati": "gece hayatı",
}
LISTE_ALANLARI = ("cikar_kategoriler", "oncelik_kategoriler", "cikar_kelimeler", "oncelik_kelimeler")

# Yer adları farklı dillerde: "müze" kelimesi "Museum", "Museo", "Musée"yi de bulsun.
ESANLAMLAR = {
    "muze": ["muze", "museum", "museo", "musee", "museu", "muzeum", "muzej"],
    "cami": ["cami", "mosque", "moschee", "mosquee"],
    "kilise": ["kilise", "church", "chiesa", "kirche", "eglise", "iglesia", "basilica", "bazilika",
               "katedral", "cathedral", "duomo", "kathedrale", "cathedrale"],
    "saray": ["saray", "palace", "palazzo", "palast", "palais", "palacio"],
    "kale": ["kale", "hisar", "castle", "castello", "burg", "schloss", "chateau", "fortress", "festung"],
    "park": ["park", "parki", "bahce", "garden", "giardino", "garten", "jardin", "parco"],
    "plaj": ["plaj", "beach", "spiaggia", "strand", "playa", "sahil"],
    "carsi": ["carsi", "pazar", "bazaar", "market", "mercato", "markt", "marche", "mercado"],
    "kafe": ["kafe", "cafe", "caffe", "kahve", "coffee", "kaffee"],
    "restoran": ["restoran", "restaurant", "ristorante", "lokanta", "trattoria", "taverna"],
    "kule": ["kule", "tower", "torre", "turm"],
}

VARSAYILAN_GUNLUK_SAAT = 5


def filtre_bos() -> dict:
    return {alan: [] for alan in LISTE_ALANLARI} | {"gunluk_saat": None}


def _kelime(deger) -> str | None:
    if not isinstance(deger, str):
        return None
    temiz = re.sub(r"\s+", " ", deger.strip().lower())
    # Çok kısa ("a") ya da cümle gibi uzun kelimeler filtre olamaz
    if len(normalize(temiz)) < 3 or len(temiz) > 60 or len(temiz.split()) > 5:
        return None
    return temiz


def filtre_temizle(ham: dict | None) -> dict:
    """Dışarıdan (LLM'den ya da veritabanından) gelen filtreyi doğrular.
    Bilinmeyen kategori, boş/uzun kelime ve sınır dışı saat atılır."""
    sonuc = filtre_bos()
    if not isinstance(ham, dict):
        return sonuc
    for alan in ("cikar_kategoriler", "oncelik_kategoriler"):
        degerler = ham.get(alan) or []
        if isinstance(degerler, str):
            degerler = [degerler]
        for d in degerler:
            d = str(d).strip().lower().replace("doga", "doğa").replace(" ", "_")
            if d in KATEGORILER and d not in sonuc[alan]:
                sonuc[alan].append(d)
    for alan in ("cikar_kelimeler", "oncelik_kelimeler"):
        degerler = ham.get(alan) or []
        if isinstance(degerler, str):
            degerler = [degerler]
        for d in degerler[:15]:
            k = _kelime(d)
            if k and k not in sonuc[alan]:
                sonuc[alan].append(k)
    saat = ham.get("gunluk_saat")
    try:
        saat = int(saat) if saat is not None else None
    except (TypeError, ValueError):
        saat = None
    sonuc["gunluk_saat"] = saat if saat is not None and 1 <= saat <= 12 else None
    return sonuc


def filtre_birlestir(eski: dict | None, yeni: dict | None, sifirla: bool = False) -> dict:
    """Yeni isteği önceki filtrenin üstüne ekler.

    "Müze yerine kafe" sonra "gece hayatı da olsun" denirse ikisi de geçerli kalır.
    Yeni istek eskisiyle çelişirse yenisi kazanır: önce müze çıkarılmışsa ve şimdi
    "müze ekle" deniyorsa müze çıkarılanlardan silinir.
    """
    eski = filtre_bos() if sifirla else filtre_temizle(eski)
    yeni = filtre_temizle(yeni)
    sonuc = filtre_bos()
    ciftler = (("cikar_kategoriler", "oncelik_kategoriler"), ("cikar_kelimeler", "oncelik_kelimeler"))
    for cikar, oncelik in ciftler:
        sonuc[cikar] = [d for d in eski[cikar] if d not in yeni[oncelik]]
        sonuc[oncelik] = [d for d in eski[oncelik] if d not in yeni[cikar]]
        for d in yeni[cikar]:
            if d not in sonuc[cikar]:
                sonuc[cikar].append(d)
        for d in yeni[oncelik]:
            if d not in sonuc[oncelik]:
                sonuc[oncelik].append(d)
    sonuc["gunluk_saat"] = yeni["gunluk_saat"] or eski["gunluk_saat"]
    return sonuc


def filtre_bos_mu(filtre: dict | None) -> bool:
    f = filtre_temizle(filtre)
    return not any(f[a] for a in LISTE_ALANLARI) and f["gunluk_saat"] is None


def _kaliplar(kelime: str) -> list[str]:
    n = normalize(kelime)
    return ESANLAMLAR.get(n, [n])


def ad_eslesir(ad: str, kelimeler: list[str]) -> bool:
    """Yer adında kelimelerden biri (ya da eş anlamlısı) kelime başında geçiyor mu?
    "müze" -> "Arkeoloji Müzesi", "Louvre Museum" eşleşir."""
    metin = " " + normalize(ad) + " "
    for kelime in kelimeler:
        for kalip in _kaliplar(kelime):
            if kalip and re.search(r"(?<![a-z0-9])" + re.escape(kalip), metin):
                return True
    return False


def yerleri_sec(yerler: list[dict], filtre: dict | None, kapasite_dk: int) -> tuple[list[dict], list[dict]]:
    """Filtreyi uygular. (rotaya_girecekler, filtre_yuzunden_cikanlar) döner.

    yerler: her biri en az {"ad", "kategori", "ziyaret_suresi"} içerir.
    * Çıkarılan kategori/kelimeye uyan yer atılır. Ama adı açıkça öne alınmışsa
      ("müzeleri çıkar ama Topkapı kalsın") kalır.
    * Öncelik varsa yerler önceliğe göre sıralanır ve toplam süre kapasiteyi
      geçmeyecek kadar yer seçilir. Böylece öne alınan yerler rotaya kesin girer.
    """
    f = filtre_temizle(filtre)
    kalanlar, cikanlar = [], []
    for yer in yerler:
        acikca_istendi = ad_eslesir(yer["ad"], f["oncelik_kelimeler"])
        engelli = (yer.get("kategori") in f["cikar_kategoriler"]
                   or ad_eslesir(yer["ad"], f["cikar_kelimeler"]))
        if engelli and not acikca_istendi:
            cikanlar.append(yer)
        else:
            kalanlar.append(yer)

    if not (f["oncelik_kategoriler"] or f["oncelik_kelimeler"]):
        return kalanlar, cikanlar

    def oncelik(yer):
        if ad_eslesir(yer["ad"], f["oncelik_kelimeler"]):
            return 2
        return 1 if yer.get("kategori") in f["oncelik_kategoriler"] else 0

    sirali = sorted(kalanlar, key=lambda y: -oncelik(y))  # sorted kararlıdır: eşitlerde eski sıra
    # Yol süresine pay bırak: kapasitenin yaklaşık %80'i ziyarete gider
    butce = kapasite_dk * 0.8
    secilen, toplam = [], 0
    for yer in sirali:
        sure = yer["ziyaret_suresi"]
        if toplam + sure <= butce or (oncelik(yer) == 2 and sure <= kapasite_dk):
            secilen.append(yer)
            toplam += sure
    return secilen, cikanlar


def filtre_ozeti(filtre: dict | None) -> str:
    """Filtrenin Türkçe kısa anlatımı: "Çıkarılan: müze · Öncelik: yeme-içme, kafe"."""
    f = filtre_temizle(filtre)
    parcalar = []
    cikar = [KATEGORI_ADLARI[k] for k in f["cikar_kategoriler"]] + f["cikar_kelimeler"]
    oncelik = [KATEGORI_ADLARI[k] for k in f["oncelik_kategoriler"]] + f["oncelik_kelimeler"]
    if cikar:
        parcalar.append("Çıkarılan: " + ", ".join(cikar))
    if oncelik:
        parcalar.append("Öncelik: " + ", ".join(oncelik))
    if f["gunluk_saat"]:
        parcalar.append(f"Günde {f['gunluk_saat']} saat")
    return " · ".join(parcalar) or "Filtre yok"
