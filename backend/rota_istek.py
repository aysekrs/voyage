"""VoyageAI - 6. hafta (Kişi B): "müze yerine kafe" gibi isteği rota filtresine çevirir.

Veritabanına bağlanmaz; tests/test_rota_istek.py ile test edilir.

Akış (5. haftadaki asistanla aynı mantık):
1. .env'de LLM ayarlıysa cümle LLM'e gönderilir, LLM filtre JSON'u döndürür.
2. LLM yoksa ya da hata verirse kural tabanlı çözümleyici çalışır.
3. Hangisinden gelirse gelsin filtre rota_filtre.filtre_temizle() ile doğrulanır:
   LLM'in uydurduğu kategori ya da saçma bir değer rotaya giremez.

Döndürülen sözlük:
    {"filtre": {...}, "sifirla": bool, "saat_degisim": int, "anlasildi": bool}
"""
from __future__ import annotations

import json
import re
from datetime import date

from ai_cikarim import kucult, llm_ayarli, llm_cagir, log
from havalimani_arama import normalize
from rota_filtre import KATEGORILER, filtre_bos, filtre_temizle

# ------------------------------------------------------------- kural tabanlı

# (normalize edilmiş metinde aranan kalıp, tür, değer)
#   "kat": kategori, "kel": yer adında aranan kelime,
#   "kafe": olumluysa yeme-içme kategorisi + "kafe" kelimesi, olumsuzsa sadece kelime
TERIMLER = [
    (r"muze", "kel", "müze"),
    (r"cami", "kel", "cami"),
    (r"kilise|katedral|bazilika", "kel", "kilise"),
    (r"saray", "kel", "saray"),
    (r"kale|hisar", "kel", "kale"),
    (r"kule", "kel", "kule"),
    (r"park|bahce", "kel", "park"),
    (r"plaj|sahil|deniz kenar", "kel", "plaj"),
    (r"carsi|bazaar|alisveris", "kel", "çarşı"),
    (r"kafe|kahve", "kafe", "kafe"),
    (r"restoran|lokanta", "kafe", "restoran"),
    (r"yemek|yeme icme|gastronomi|lezzet|mutfa", "kat", "yemek"),
    (r"tarih|antik|oren|kultur|arkeoloj", "kat", "tarih"),
    (r"doga|yesil|acik hava|yuruyus|manzara", "kat", "doğa"),
    (r"gece|barlar|bar |kulup|eglence|parti|canli muzik", "kat", "gece_hayati"),
]

OLUMSUZ = re.compile(
    r"\b(istemiyorum|istemiyoruz|istemem|olmasin|cikar\w*|kaldir\w*|sil|silin|gitmeyelim|"
    r"gitmek istemiyorum|haric|sevmiyorum|sevmem|sikici|sikildim|gerek yok|atla\w*|"
    r"ugramayalim|ilgilenmiyorum|hic)\b"
)
OLUMLU = re.compile(
    r"\b(ekle\w*|olsun|istiyorum|istiyoruz|isterim|gorelim|gormek|gidelim|agirlik\w*|"
    r"oncelik\w*|kalsin|seviyorum|severim|koy\w*)\b"
)
AZALT = re.compile(r"daha az\s+$|az\s+$")
ARTTIR = re.compile(r"(daha cok|daha fazla|bol bol|bol|cok)\s+$")

SIFIRLA = re.compile(
    r"sifirla|bastan|ilk (hal|rota)|eski hal|orijinal|filtre\w* (kaldir|temizle|sil)|"
    r"degisiklik\w* (geri al|kaldir)|geri al"
)
SAKIN = re.compile(
    r"daha (sakin|rahat|yavas|az yorucu|hafif)|yorulmadan|dinlen|cok yorucu|yavas tempo|"
    r"sakin tempo|daha az yer|daha az gez|daha az durak"
)
YOGUN = re.compile(
    r"daha (yogun|dolu|hizli)|daha (cok|fazla) (yer|durak)|hizli tempo|daha cok gez|daha fazla gez"
)
SAAT = re.compile(r"(?:gunde|gunluk|her gun)\s*(\d{1,2})\s*saat|(\d{1,2})\s*saat\w*\s*(?:gunde|gunluk)")



def _parcala(metin: str) -> list[str]:
    """Cümleyi yan cümlelere böler ve her birini normalize eder."""
    kaba = kucult(metin)
    # normalize() 'ama' gibi bağlaçları korur; önce noktalama ile böl
    parcalar = re.split(r"[,.;!?\n]", kaba)
    sonuc = []
    for p in parcalar:
        n = normalize(p)
        sonuc.extend(s.strip() for s in re.split(r"\b(?:ama|fakat|ancak|yalniz)\b", n) if s.strip())
    return sonuc


def _yer_adlarini_bul(parca: str, yer_adlari: list[str]) -> tuple[list[str], str]:
    """Parçada geçen yer adlarını bulur; bulunanları metinden siler ki
    "Galata Kulesi" yazınca bütün kuleler çıkmasın."""
    bulunan = []
    # Uzun adları önce dene ("Topkapı Sarayı Müzesi" ile "Topkapı" çakışmasın)
    for ad in sorted(set(yer_adlari), key=lambda a: -len(normalize(a))):
        n = normalize(ad)
        if len(n) >= 4 and re.search(r"(?<![a-z0-9])" + re.escape(n), parca):
            bulunan.append(ad.strip().lower())
            parca = re.sub(r"(?<![a-z0-9])" + re.escape(n) + r"\w*", " ", parca)
    return bulunan, parca


def _terimler(metin: str) -> list[tuple[int, str, str]]:
    """(konum, tür, değer) listesi; aynı değer bir kez."""
    bulunan = []
    gorulen = set()
    for kalip, tur, deger in TERIMLER:
        for es in re.finditer(r"(?<![a-z0-9])(?:" + kalip + ")", metin + " "):
            if deger not in gorulen:
                gorulen.add(deger)
                bulunan.append((es.start(), tur, deger))
            break
    return sorted(bulunan)


def _ekle(filtre: dict, tur: str, deger: str, olumlu: bool) -> None:
    if tur == "kat":
        hedef = "oncelik_kategoriler" if olumlu else "cikar_kategoriler"
    else:
        hedef = "oncelik_kelimeler" if olumlu else "cikar_kelimeler"
        if tur == "kafe" and olumlu and "yemek" not in filtre["oncelik_kategoriler"]:
            filtre["oncelik_kategoriler"].append("yemek")
    if deger not in filtre[hedef]:
        filtre[hedef].append(deger)


def kural_tabanli_cevir(metin: str, yer_adlari: list[str] | None = None) -> dict:
    filtre = filtre_bos()
    azaltilan_kategoriler: list[str] = []
    yer_adlari = yer_adlari or []
    tum = normalize(kucult(metin))
    sifirla = bool(SIFIRLA.search(tum))
    saat_degisim = 0
    if SAKIN.search(tum):
        saat_degisim = -2
    elif YOGUN.search(tum):
        saat_degisim = 2
    saat = SAAT.search(tum)
    if saat:
        deger = int(saat.group(1) or saat.group(2))
        if 1 <= deger <= 12:
            filtre["gunluk_saat"] = deger
            saat_degisim = 0

    # Her yan cümlenin yönü: olumsuz / olumlu / belirsiz (None).
    # "tarih, doğa ve gece hayatı istemiyorum": virgülle ayrılan ilk parçalarda
    # fiil yok; yönlerini cümlenin sonraki fiilinden alırlar.
    bolumler: list[tuple[str, bool | None]] = []
    for parca in _parcala(metin):
        # "X yerine Y": X çıkar, Y öne
        if re.search(r"\byerine\b", parca):
            sol, sag = re.split(r"\byerine\b", parca, maxsplit=1)
            bolumler += [(sol, False), (sag, not OLUMSUZ.search(sag))]
        elif OLUMSUZ.search(parca):
            bolumler.append((parca, False))
        elif OLUMLU.search(parca):
            bolumler.append((parca, True))
        else:
            bolumler.append((parca, None))
    sonraki = True
    for i in range(len(bolumler) - 1, -1, -1):
        bolum, yon = bolumler[i]
        if yon is None:
            bolumler[i] = (bolum, sonraki)
        else:
            sonraki = yon

    for bolum, olumlu in bolumler:
        adlar, kalan = _yer_adlarini_bul(bolum, yer_adlari)
        for ad in adlar:
            _ekle(filtre, "kel", ad, olumlu)
        for konum, tur, deger in _terimler(kalan):
            once = kalan[max(0, konum - 12):konum]
            if AZALT.search(once):
                if tur == "kat":
                    azaltilan_kategoriler.append(deger)
                else:
                    _ekle(filtre, tur, deger, False)
                continue
            if ARTTIR.search(once):
                _ekle(filtre, tur, deger, True)
                continue
            _ekle(filtre, tur, deger, olumlu)

    # "Daha az tarih": tarihi tamamen silmek yerine diğer kategoriler öne alınır
    if azaltilan_kategoriler and not filtre["oncelik_kategoriler"]:
        filtre["oncelik_kategoriler"] = [
            k for k in KATEGORILER
            if k not in azaltilan_kategoriler and k not in filtre["cikar_kategoriler"]
        ]

    filtre = filtre_temizle(filtre)
    anlasildi = sifirla or saat_degisim != 0 or any(
        filtre[a] for a in filtre if a != "gunluk_saat"
    ) or filtre["gunluk_saat"] is not None
    return {"filtre": filtre, "sifirla": sifirla, "saat_degisim": saat_degisim, "anlasildi": anlasildi}


# ------------------------------------------------------------------- LLM

ROTA_ISTEMI = """Sen VoyageAI seyahat asistanının rota düzenleme modülüsün.
Kullanıcı {sehir} için hazırlanmış günlük gezi rotasında değişiklik istiyor.
İsteğini aşağıdaki anahtarları içeren TEK bir JSON nesnesine çevir (açıklama, markdown yazma).

- cikar_kategoriler: rotadan tamamen çıkacak kategoriler
- oncelik_kategoriler: öne alınacak kategoriler
  Kategoriler SADECE şunlar olabilir: "tarih", "doğa", "yemek", "gece_hayati".
  Kafe/restoran/yeme-içme -> "yemek"; müze, cami, saray, antik kent -> "tarih";
  park, bahçe, plaj -> "doğa"; bar, kulüp -> "gece_hayati".
- cikar_kelimeler: adında bu kelime geçen yerler çıkar (Türkçe, küçük harf, tekil):
  örn. ["müze"], ["cami"], ya da listedeki bir yerin tam adı
- oncelik_kelimeler: adında bu kelime geçen yerler öne alınır, örn. ["kafe"] ya da bir yerin tam adı
- gunluk_saat: günde kaç saat gezilecek (1-12). Şu an {saat}. "Daha sakin" -> {sakin}, "daha yoğun" -> {yogun}.
  Değişiklik istenmediyse null.
- sifirla: kullanıcı önceki değişiklikleri geri almak / rotayı ilk haline döndürmek istiyorsa true
- anlasildi: istek rotayla ilgili ve anlaşılırsa true, değilse false

Kurallar: Bir tür yerin tamamı ("müzeler") isteniyorsa kategori yerine kelime kullan ("müze"),
çünkü müzeyi çıkarmak bütün tarihi yerleri çıkarmak demek değildir.
"X yerine Y": X çıkar, Y öne alınır. "Daha az X": X'i çıkarma, diğer kategorileri öne al.
Şu anki filtre: {mevcut}

Şehirdeki yerler (ad - kategori):
{yerler}

Örnek: "müze yerine kafe olsun" -> {{"cikar_kategoriler": [], "oncelik_kategoriler": ["yemek"],
"cikar_kelimeler": ["müze"], "oncelik_kelimeler": ["kafe"], "gunluk_saat": null, "sifirla": false,
"anlasildi": true}}
"""


def llm_ile_cevir(metin: str, sehir: str, yerler: list[tuple[str, str]],
                  mevcut_filtre: dict | None, mevcut_saat: int) -> dict | None:
    if not llm_ayarli():
        return None
    istem = ROTA_ISTEMI.format(
        sehir=sehir,
        saat=mevcut_saat,
        sakin=max(2, mevcut_saat - 2),
        yogun=min(10, mevcut_saat + 2),
        mevcut=json.dumps(filtre_temizle(mevcut_filtre), ensure_ascii=False),
        yerler="\n".join(f"- {ad} - {kat}" for ad, kat in yerler[:150]),
    )
    veri, hata = llm_cagir([metin], date.today(), sistem_istemi=istem)
    if hata:
        log.warning("Rota isteği kurallara geçti: %s", hata)
        return None
    return {
        "filtre": filtre_temizle(veri),
        "sifirla": veri.get("sifirla") is True,
        "saat_degisim": 0,
        "anlasildi": veri.get("anlasildi") is not False,
    }


def istegi_cevir(metin: str, sehir: str, yerler: list[tuple[str, str]],
                 mevcut_filtre: dict | None = None, mevcut_saat: int = 5) -> tuple[dict, str]:
    """(sonuç, kaynak) döner; kaynak "llm" ya da "kural"."""
    yer_adlari = [ad for ad, _ in yerler]
    sonuc = llm_ile_cevir(metin, sehir, yerler, mevcut_filtre, mevcut_saat)
    if sonuc and sonuc["anlasildi"]:
        return sonuc, "llm"
    kural = kural_tabanli_cevir(metin, yer_adlari)
    # LLM "anlaşılmadı" dedi ama kurallar bir şey bulduysa kuralları kullan
    if sonuc and not kural["anlasildi"]:
        return sonuc, "llm"
    return kural, "kural"


def rota_istegi_mi(metin: str) -> bool:
    """Asistan sohbetinde, seyahat sayfasındayken gelen mesaj rota değişikliği mi?
    Rotayla ilgili bir kelime ya da tanınan bir terim geçiyorsa evet."""
    n = normalize(kucult(metin))
    if re.search(r"\b(rota|gezi|durak|program|plan)\w*", n):
        return True
    if (re.search(r"\byerine\b", n) or SIFIRLA.search(n) or SAKIN.search(n)
            or YOGUN.search(n) or SAAT.search(n)):
        return True
    if re.search(r"\bdaha (az|cok|fazla)\b", n) and _terimler(n):
        return True
    return bool(OLUMSUZ.search(n) and _terimler(n)) or bool(
        re.search(r"\b(ekle|cikar|kaldir|olsun|istiyorum)\w*", n) and _terimler(n)
    )
