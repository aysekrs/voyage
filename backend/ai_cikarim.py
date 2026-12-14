"""VoyageAI - 5. hafta (Kişi B): kullanıcının cümlesinden seyahat bilgisi çıkarma.

Bu dosya veritabanına bağlanmaz; tests/test_ai_cikarim.py ile test edilir.

İki yol vardır:
1. LLM (OpenAI uyumlu API: Gemini, Groq, OpenAI...). .env'de LLM_API_KEY,
   LLM_BASE_URL ve LLM_MODEL varsa kullanılır.
2. Kural tabanlı çıkarım: anahtar yoksa ya da LLM hata verirse devreye girer.
   Böylece demo internet/anahtar olmadan da çalışır.

LLM sadece bilgiyi çıkarır. Kontrol (tarih geçmiş mi, ağırlıklar 100 mü...)
ve kullanıcıya sorulacak soru her zaman bu dosyadaki kurallarla yapılır;
LLM'in uydurduğu bir değer kontrolsüz seyahate dönüşmez.
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
from datetime import date, timedelta

ALANLAR = [
    "origin_city", "origin_airport_code", "destination", "budget_try", "people_count",
    "start_date", "end_date",
    "nature_weight", "food_weight", "history_weight", "nightlife_weight",
]
AGIRLIKLAR = ["nature_weight", "food_weight", "history_weight", "nightlife_weight"]

# Kalkış şehri -> havalimanı (frontend/app/utils/havalimanlari.ts ile aynı + birkaç ek)
HAVALIMANLARI = {
    "İstanbul": "IST", "Ankara": "ESB", "İzmir": "ADB", "Antalya": "AYT",
    "Adana": "COV", "Trabzon": "TZX", "Gaziantep": "GZT", "Kayseri": "ASR",
    "Diyarbakır": "DIY", "Samsun": "SZF", "Bodrum": "BJV", "Dalaman": "DLM",
    "Bursa": "YEI", "Konya": "KYA", "Erzurum": "ERZ", "Van": "VAN",
    "Malatya": "MLX", "Hatay": "HTY", "Eskişehir": "AOE", "Denizli": "DNZ",
}
BILINEN_KODLAR = set(HAVALIMANLARI.values()) | {"SAW"}

AYLAR = {
    "ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6,
    "temmuz": 7, "ağustos": 8, "eylül": 9, "ekim": 10, "kasım": 11, "aralık": 12,
}
SAYI_KELIMELERI = {
    "bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6,
    "yedi": 7, "sekiz": 8, "dokuz": 9, "on": 10,
}
ILGI_KELIMELERI = {
    "nature_weight": ["doğa", "deniz", "plaj", "sahil", "kamp", "yürüyüş", "dağ", "göl",
                      "orman", "şelale", "park", "manzara", "yeşil", "kayak", "tekne"],
    "food_weight": ["yemek", "yiyelim", "yiyeceğiz", "gastronomi", "lezzet", "restoran", "mutfak",
                    "yeme içme", "kahve", "tatlı", "şarap", "pizza", "makarna", "kebap",
                    "deniz ürün", "sokak lezzet", "dondurma"],
    "history_weight": ["tarih", "müze", "antik", "kale", "saray", "kültür", "sanat",
                       "mimari", "katedral", "cami", "kilise", "piramit", "tapınak", "harabe",
                       "ören yeri", "arkeoloji", "anıt"],
    "nightlife_weight": ["gece hayatı", "gece", "eğlence", "parti", "bar", "kulüp",
                         "konser", "festival", "dans"],
}
# İlgi kelimesinin hemen ardından gelen olumsuzluk: "müze gezmek istemiyoruz",
# "doğa umrumda değil". Pencere virgül/nokta/"ama" gibi bir yerde kesilir ki sonraki
# cümleciğin olumsuzluğu bu kelimeye bağlanmasın.
OLUMSUZ = (r"(istemiyor\w*|istemem\w*|istemeyiz|sevmiyor\w*|sevmem\w*|sevmeyiz|olmasın|olmasin|"
           r"gerek yok|ilgilenmiyor\w*|ilgilenmem\w*|umu?rumda değil|önemli değil|"
           r"ilgi\w* çekmiyor|hiç)")
CUMLECIK_SONU = re.compile(r"[,.;!?\n]|\b(ama|fakat|ancak|lakin|yalnız)\b")
# "tarih 18-21 Nisan", "tarihler esnek": burada "tarih" seyahat tarihi demek, tarih ilgisi değil
TARIH_TARIHI = re.compile(
    r"tarih(?:inde\b|lerinde\b|"
    r"(?:ler\w*|im\w*|i)?\s*[:=\-–]?\s*(?:\d|esnek|belli|henüz|net|kesin))"
)
# İngilizce/yerel yazımlar -> veritabanındaki ad ("Barcelona'ya" -> Barselona).
# Sadece listede olan şehir eşleşir; veritabanında şehir yoksa yok sayılır.
SEHIR_ESANLAMLI = {
    "barcelona": "Barselona", "lisbon": "Lizbon", "lisboa": "Lizbon", "rome": "Roma",
    "venice": "Venedik", "venezia": "Venedik", "florence": "Floransa", "firenze": "Floransa",
    "milan": "Milano", "naples": "Napoli", "vienna": "Viyana", "wien": "Viyana",
    "munich": "Münih", "münchen": "Münih", "munih": "Münih", "cologne": "Köln", "koln": "Köln",
    "brussels": "Brüksel", "bruxelles": "Brüksel", "bruksel": "Brüksel",
    "antwerp": "Anvers", "antwerpen": "Anvers", "bruges": "Brugge", "ghent": "Gent",
    "den haag": "Lahey", "the hague": "Lahey", "geneva": "Cenevre", "genève": "Cenevre",
    "zurich": "Zürih", "zürich": "Zürih", "zurih": "Zürih", "lucerne": "Luzern",
    "lausanne": "Lozan", "seville": "Sevilla", "valencia": "Valensiya",
    "marseille": "Marsilya", "strasbourg": "Strazburg", "versailles": "Versay",
    "cairo": "Kahire", "alexandria": "İskenderiye", "giza": "Gize", "aswan": "Asvan",
    "luxor": "Luksor", "evora": "Évora", "malaga": "Málaga", "istanbul": "İstanbul",
    "izmir": "İzmir",
}
# Küçük harfle tek başına yazılınca Türkçe bir kelimeyle karışabilecek şehir adları
KARISAN_ADLAR = {"nice"}
# Cümlenin bir seyahat isteği olduğunu gösteren ipuçları (küçük harfli şehir adı için)
SEYAHAT_IPUCU = re.compile(
    r"\d|kişi|kisi|tek başıma|yalnız|bütçe|butce|\btl\b|lira|\bbin\b|gezi|gezme|gidi|gide|"
    r"gitmek|gitme|gidelim|tatil|seyahat|uçuş|bilet|tur\b|ocak|şubat|mart|nisan|mayıs|haziran|"
    r"temmuz|ağustos|eylül|ekim|kasım|aralık|hafta|gün|gece"
)
# "yanımda annem de olacak" -> 2 kişi. Çoğul ("arkadaşlarla") sayılamaz, bakılmaz.
YAKINLAR = re.compile(r"\b(annem|babam|eşim|kardeşim|ablam|abim|kızım|oğlum|arkadaşım|"
                      r"sevgilim|nişanlım|teyzem|halam|dayım|amcam|anneannem|babaannem|dedem)"
                      r"(?!\w*lar)(?=\w*\b)")


# ---------------------------------------------------------------- yardımcılar

def kucult(metin: str) -> str:
    """Türkçe uyumlu küçük harf (İ->i, I->ı)."""
    return metin.replace("İ", "i").replace("I", "ı").lower()


def _sayi(deger: str) -> int | None:
    deger = deger.strip()
    if deger.isdigit():
        return int(deger)
    return SAYI_KELIMELERI.get(deger)


def _yil_sec(gun: int, ay: int, bugun: date, yil: int | None = None) -> date | None:
    """Yıl verilmediyse tarihin bugünden sonraki ilk denk geldiği yılı seç."""
    try:
        if yil:
            return date(yil, ay, gun)
        aday = date(bugun.year, ay, gun)
        return aday if aday >= bugun else date(bugun.year + 1, ay, gun)
    except ValueError:
        return None


def agirliklari_yuvarla(puanlar: dict[str, float]) -> dict[str, int]:
    """Puanları 5'in katı olacak ve toplamı tam 100 olacak şekilde dağıtır."""
    toplam = sum(puanlar.values())
    if toplam <= 0:
        return {k: 25 for k in AGIRLIKLAR}
    ham = {k: puanlar.get(k, 0) / toplam * 20 for k in AGIRLIKLAR}  # 20 adet 5'lik dilim
    tam = {k: int(v) for k, v in ham.items()}
    kalan = 20 - sum(tam.values())
    for k in sorted(AGIRLIKLAR, key=lambda k: ham[k] - tam[k], reverse=True)[:kalan]:
        tam[k] += 1
    return {k: v * 5 for k, v in tam.items()}


# ---------------------------------------------------------------- kural tabanlı

def varis_bul(metin: str, sehirler: list[str]) -> str | None:
    """Gidilecek şehri bulur: "Paris'e", "Roma'ya", "Viyana'da", "Lizbon gezisi".
    Sadece veritabanındaki şehir adları aranır; "İzmir'den" gibi kalkış ekleri sayılmaz."""
    k = kucult(metin)
    adlar = _sehir_adlari(sehirler)  # (küçük harfli yazım, veritabanındaki ad), uzun ad önce
    for yazim, sehir in adlar:
        s = re.escape(yazim)
        if re.search(rf"(?<!\w){s}['’]?(y?a|y?e|da|de|ta|te)(?!\w)", k) or re.search(
            rf"(?<!\w){s}['’]?\s+(gezisi|gezi|tatili|tatil|seyahati|turu|tur)\b", k
        ):
            return sehir
    # Eksiz yazıldıysa ("İzmir Roma 3 kişi", "tek başıma paris", "2 kişi berlin"): şehir adı
    # ayrı bir kelime olarak geçiyor ve kalkış eki ("-den", "çıkışlı") almamışsa varış sayılır.
    # Küçük harfle Türkçe bir kelimeyle karışabilecek adlar ("nice") sadece büyük harfle kabul edilir.
    # Birden çok eksiz şehir varsa ("istanbul paris") sonuncusu varış kabul edilir.
    # Küçük harfle yazılmış ad ancak cümlede seyahat ipucu varsa sayılır ("roma rakamı" sayılmaz).
    ipucu = bool(SEYAHAT_IPUCU.search(k))
    adaylar = []
    for yazim, sehir in adlar:
        gecti = re.search(rf"(?<!\w){re.escape(sehir)}(?![\w'’])", metin)
        if not gecti and yazim not in KARISAN_ADLAR and ipucu:
            gecti = re.search(rf"(?<!\w){re.escape(yazim)}(?![\w'’])", k)
        if gecti and not re.search(
            rf"(?<!\w){re.escape(yazim)}['’]?(den|dan|ten|tan|\s+çıkış|\s+kalkış)", k
        ):
            adaylar.append((gecti.start(), sehir))
    return max(adaylar)[1] if adaylar else None


def _sehir_adlari(sehirler: list[str]) -> list[tuple[str, str]]:
    """Şehir adları ve listede olan şehirlerin eş anlamlı yazımları, uzun yazım önce."""
    adlar = {kucult(s): s for s in sehirler}
    for yazim, sehir in SEHIR_ESANLAMLI.items():
        if sehir in sehirler:
            adlar.setdefault(yazim, sehir)
    return sorted(adlar.items(), key=lambda x: len(x[0]), reverse=True)


def kalkis_bul(metin: str, kalkis_sozlugu: dict[str, tuple[str, str]]) -> tuple[str, str] | None:
    """Havalimanı tablosundaki herhangi bir şehri kalkış olarak bulur:
    "Münih'ten", "londradan", "New York'tan", "Berlin çıkışlı". (şehir, IATA) döner."""
    from havalimani_arama import normalize

    k = kucult(metin)
    adaylar = []
    for m in re.finditer(r"((?:[^\W\d_]+\s)?[^\W\d_]+?)['’]?(?:den|dan|ten|tan)\b", k):
        adaylar.append(m.group(1))
    for m in re.finditer(r"((?:[^\W\d_]+\s)?[^\W\d_]+)\s+(?:çıkışlı|kalkışlı|çıkış|kalkış)", k):
        adaylar.append(m.group(1))
    for aday in adaylar:
        kelimeler = aday.split()
        # Önce iki kelime ("new york"), sonra tek kelime ("york" değil, "münih")
        for parca in ([" ".join(kelimeler)] if len(kelimeler) > 1 else []) + [kelimeler[-1]]:
            bulunan = kalkis_sozlugu.get(normalize(parca))
            if bulunan:
                return bulunan
    return None


def kisa_kalkis_cevabi(metin: str, kalkis_sozlugu: dict[str, tuple[str, str]]) -> tuple[str, str] | None:
    """"Hangi şehirden yola çıkacaksın?" sorusuna verilen kısa cevap: "roma", "Ankara",
    "izmirden", küçük yazım hatasıyla "romma". (şehir, IATA) döner; tanınmazsa None."""
    import difflib

    from havalimani_arama import normalize

    temiz = normalize(metin)
    if not temiz or any(c.isdigit() for c in temiz) or len(temiz.split()) > 3:
        return None
    adaylar = [temiz]
    eksiz = re.sub(r"\s*(den|dan|ten|tan)$", "", temiz)
    if eksiz and eksiz != temiz:
        adaylar.append(eksiz)
    for aday in adaylar:
        if aday in kalkis_sozlugu:
            return kalkis_sozlugu[aday]
    # Küçük yazım hatası ("romma", "istambul"): çok yakın tek bir şehir adı
    for aday in adaylar:
        if len(aday) >= 4:
            yakin = difflib.get_close_matches(aday, list(kalkis_sozlugu), n=1, cutoff=0.85)
            if yakin:
                return kalkis_sozlugu[yakin[0]]
    return None


def kural_tabanli_cikar(metin: str, bugun: date, sehirler: list[str] | None = None,
                        kalkis_sozlugu: dict | None = None, kodlar: set[str] | None = None) -> dict:
    """Cümleden bulabildiği alanları döndürür. Bulamadığı alan sözlükte yer almaz.

    kalkis_sozlugu/kodlar verilirse (airports tablosundan) dünyadaki bütün tarifeli
    havalimanları tanınır; verilmezse içerideki küçük Türkiye listesi kullanılır.
    """
    k = kucult(metin)
    sonuc: dict = {}
    if sehirler:
        varis = varis_bul(metin, sehirler)
        if varis:
            sonuc["destination"] = varis

    if kalkis_sozlugu:
        bulunan = kalkis_bul(metin, kalkis_sozlugu)
        if bulunan:
            sonuc["origin_city"], sonuc["origin_airport_code"] = bulunan

    # Kalkış şehri: "İzmir'den", "izmirden", "Ankara çıkışlı"
    for sehir, kod in ({} if kalkis_sozlugu else HAVALIMANLARI).items():
        s = kucult(sehir)
        if re.search(rf"\b{s}['’]?\s*(den|dan|ten|tan)\b", k) or re.search(
            rf"\b{s}['’]?(den|dan|ten|tan)\b", k
        ) or re.search(rf"\b{s}\s+(çıkışlı|kalkışlı|çıkış|kalkış)", k):
            sonuc["origin_city"], sonuc["origin_airport_code"] = sehir, kod
            break
    kod_eslesme = re.search(r"\b([A-Z]{3})\b", metin)
    if kod_eslesme and kod_eslesme.group(1) in (kodlar or BILINEN_KODLAR):
        sonuc["origin_airport_code"] = kod_eslesme.group(1)

    # Bütçe: "40 bin TL", "40.000 TL", "40k", "bütçem 25 bin"
    butce = re.search(
        r"(\d{1,3}(?:[.\s]\d{3})+|\d+(?:,\d+)?)\s*(bin|k)?\s*(tl|lira|₺|türk lirası)\b", k
    ) or re.search(r"bütçe\w*\s*(?:de|da|ile|:)?\s*(\d{1,3}(?:[.\s]\d{3})+|\d+(?:,\d+)?)\s*(bin|k)?", k) \
      or re.search(r"(\d+(?:,\d+)?)\s*(bin|k)\b", k)
    if butce:
        sayi = float(re.sub(r"[.\s]", "", butce.group(1)).replace(",", "."))
        if butce.group(2) in ("bin", "k"):
            sayi *= 1000
        if sayi > 0:
            sonuc["budget_try"] = round(sayi, 2)

    # Kişi sayısı
    # "kisi": Türkçe klavyesi olmayan yazım ("3 kisi gidecegiz")
    kisi = re.search(r"\b(\d+|" + "|".join(SAYI_KELIMELERI) + r")\s*(kişi|kisi)", k)
    yakinlar = {m.group(1) for m in YAKINLAR.finditer(k)}
    if kisi and _sayi(kisi.group(1)):
        sonuc["people_count"] = _sayi(kisi.group(1))
    elif re.search(r"tek başıma|yalnız|kendim için|solo", k):
        sonuc["people_count"] = 1
    elif re.search(r"balayı", k):
        sonuc["people_count"] = 2
    elif yakinlar:
        # "yanımda annem de olacak" -> 2, "annem ve babamla" -> 3 (kullanıcı + yakınlar)
        sonuc["people_count"] = 1 + len(yakinlar)

    # Tarihler
    ay_deseni = "|".join(AYLAR)
    t = (
        # 15.07.2027 - 20.07.2027
        re.search(r"(\d{1,2})[./](\d{1,2})[./](\d{4})\s*(?:-|–|ile|ve|'?(?:den|dan|ten|tan))\s*(\d{1,2})[./](\d{1,2})[./](\d{4})", k)
    )
    if t:
        bas = _yil_sec(int(t.group(1)), int(t.group(2)), bugun, int(t.group(3)))
        bit = _yil_sec(int(t.group(4)), int(t.group(5)), bugun, int(t.group(6)))
        if bas and bit:
            sonuc["start_date"], sonuc["end_date"] = bas.isoformat(), bit.isoformat()
    else:
        # 15 Temmuz - 20 Temmuz / 15 Temmuz'dan 20 Ağustos'a / 15-20 Temmuz
        iki_ay = re.search(
            rf"(\d{{1,2}})\s*({ay_deseni})\w*['’]?\s*(?:-|–|ile|ve|\w*den|\w*dan|\w*ten|\w*tan)?\s*(\d{{1,2}})\s*({ay_deseni})(?:\s*(\d{{4}}))?",
            k,
        )
        tek_ay = re.search(
            rf"(\d{{1,2}})\s*(?:-|–|ile|ve)\s*(\d{{1,2}})\s*({ay_deseni})(?:\s*(\d{{4}}))?", k
        )
        if iki_ay:
            yil = int(iki_ay.group(5)) if iki_ay.group(5) else None
            bas = _yil_sec(int(iki_ay.group(1)), AYLAR[iki_ay.group(2)], bugun, yil)
            bit = _yil_sec(int(iki_ay.group(3)), AYLAR[iki_ay.group(4)], bugun, yil)
            if bas and bit and bit <= bas and not yil:
                bit = _yil_sec(bit.day, bit.month, bugun, bas.year + 1)
            if bas and bit:
                sonuc["start_date"], sonuc["end_date"] = bas.isoformat(), bit.isoformat()
        elif tek_ay:
            yil = int(tek_ay.group(4)) if tek_ay.group(4) else None
            ay = AYLAR[tek_ay.group(3)]
            bas = _yil_sec(int(tek_ay.group(1)), ay, bugun, yil)
            bit = _yil_sec(int(tek_ay.group(2)), ay, bugun, bas.year if bas else yil)
            if bas and bit:
                sonuc["start_date"], sonuc["end_date"] = bas.isoformat(), bit.isoformat()
        else:
            # "15 Temmuz'da 5 gün" / "5 gece"
            tek = re.search(rf"(\d{{1,2}})\s*({ay_deseni})(?:\s*(\d{{4}}))?", k)
            if tek:
                bas = _yil_sec(int(tek.group(1)), AYLAR[tek.group(2)], bugun,
                               int(tek.group(3)) if tek.group(3) else None)
                if bas:
                    sonuc["start_date"] = bas.isoformat()
                    sure = re.search(r"(\d+|" + "|".join(SAYI_KELIMELERI) + r")\s*(gün|gece)", k)
                    if sure and _sayi(sure.group(1)):
                        n = _sayi(sure.group(1))
                        gun_say = n if sure.group(2) == "gece" else max(1, n - 1)
                        sonuc["end_date"] = (bas + timedelta(days=gun_say)).isoformat()

    # İlgi alanları
    # Şehir adları silinir: "Barselona" içindeki "bar" gece hayatı sayılmasın.
    ki = k
    for yazim, _ in _sehir_adlari(sehirler or []):
        ki = re.sub(rf"(?<!\w){re.escape(yazim)}", " " * len(yazim), ki)
    puan: dict[str, float] = {}
    bahsedildi = False
    for alan, kelimeler in ILGI_KELIMELERI.items():
        for kelime in kelimeler:
            for m in re.finditer(rf"\b{kelime}", ki):
                if kelime == "tarih" and TARIH_TARIHI.match(ki, m.start()):
                    continue  # "tarih 18-21 Nisan": seyahat tarihi
                if kelime == "deniz" and ki.startswith("deniz ürün", m.start()):
                    continue  # "deniz ürünleri" yemek sayılır
                if kelime == "gece" and re.search(
                    r"(\d+|" + "|".join(SAYI_KELIMELERI) + r")\s*$", ki[: m.start()]
                ):
                    continue  # "4 gece kalacağız": konaklama süresi, gece hayatı değil
                bahsedildi = True
                sonra = ki[m.end(): m.end() + 30]
                kesim = CUMLECIK_SONU.search(sonra)
                if kesim:
                    sonra = sonra[: kesim.start()]
                if re.search(OLUMSUZ, sonra):
                    puan[alan] = -1  # açıkça istemiyor
                elif puan.get(alan, 0) >= 0:
                    vurgu = re.search(r"ağırlıklı|özellikle|çok|en çok|bayılırım|seviyorum", sonra)
                    puan[alan] = puan.get(alan, 0) + (2 if vurgu else 1)
    if bahsedildi:
        olumlu = {a: v for a, v in puan.items() if v > 0}
        if olumlu:
            # Bahsedilen alanlar 3 kat, bahsedilmeyenler 1 kat; istemedikleri 0.
            tablo = {}
            for a in AGIRLIKLAR:
                if puan.get(a, 0) < 0:
                    tablo[a] = 0
                elif a in olumlu:
                    tablo[a] = 3 * olumlu[a]
                else:
                    tablo[a] = 1
            sonuc.update(agirliklari_yuvarla(tablo))

    # "İzmir'de yaşıyorum, İzmir'den..." gibi durumlarda kalkış şehri varış sayılmasın
    if sonuc.get("destination") and sonuc.get("destination") == sonuc.get("origin_city"):
        del sonuc["destination"]
    return sonuc


# ---------------------------------------------------------------- LLM

SISTEM_ISTEMI = """Sen VoyageAI seyahat asistanının bilgi çıkarma modülüsün.
Kullanıcının mesajlarından seyahat bilgilerini çıkar ve SADECE aşağıdaki anahtarları
içeren tek bir JSON nesnesi döndür (açıklama, markdown ya da ``` yazma).
Bugünün tarihi: {bugun}.

Anahtarlar (bilmediğin alanı null bırak, ASLA tahmin etme ya da uydurma):
- origin_city: yola çıkılacak şehir, Türkçe adıyla ("İzmir'den" -> "İzmir", "Münih'ten" -> "Münih")
- origin_airport_code: kalkış havalimanının 3 harfli IATA kodu; emin değilsen null
- destination: gidilecek şehir, Türkçe adıyla ("Roma'ya" -> "Roma"). Söylemediyse null.
- budget_try: toplam bütçe, Türk lirası, sayı ("40 bin" -> 40000). TL dışı para birimiyse null.
- people_count: kişi sayısı, tam sayı ("eşimle" -> 2, "tek başıma" -> 1)
- start_date, end_date: "YYYY-AA-GG". Yıl söylenmediyse bugünden sonraki ilk tarih.
  "15 Temmuz'da 4 gece" -> bitiş 19 Temmuz.
- nature_weight, food_weight, history_weight, nightlife_weight: doğa, yemek, tarih/kültür ve
  gece hayatına verilen önem; tam sayı, toplamı 100. Bahsedilmeyen alana az, "istemiyorum"
  denen alana 0 ver. Hiç ilgi alanı söylenmediyse dördü de null.

Mesajlar sırayla gelir; sonraki mesaj öncekini düzeltir ("aslında 3 kişiyiz").

Ayrıca SON mesaj (listedeki en alttaki) için şu iki anahtarı da ekle:
- mesaj_turu: "seyahat" (seyahat bilgisi veriyor ya da düzeltiyor),
  "selamlasma" (merhaba, teşekkür, nasılsın...), "soru" (seyahatle ilgili genel bir soru:
  ne yapılır, ne yenir, hangi mevsim...), "konu_disi" (seyahatle ilgisi yok)
- sohbet_cevabi: mesaj_turu "seyahat" ise null. Değilse son mesaja Türkçe, samimi, en çok
  3 cümlelik bir cevap yaz; sonunda kullanıcıyı seyahatini anlatmaya nazikçe davet et.
  Sen VoyageAI'ın seyahat planlama asistanısın. Konu dışı isteklerde kibarca sadece seyahat
  planlamada yardım edebildiğini söyle. Fiyat, uçuş saati gibi rakam uydurma; vize ve güncel
  kurallar gibi değişebilen konularda kesin konuşma, resmi kaynağa bakmasını öner.

Örnek: "İzmir'den Roma'ya 2 kişi 15-20 Temmuz, 40 bin TL, tarih ve yemek"
-> {{"origin_city": "İzmir", "origin_airport_code": "ADB", "destination": "Roma",
    "budget_try": 40000, "people_count": 2, "start_date": "YYYY-07-15", "end_date": "YYYY-07-20",
    "nature_weight": 10, "food_weight": 40, "history_weight": 40, "nightlife_weight": 10,
    "mesaj_turu": "seyahat", "sohbet_cevabi": null}}
"""

log = logging.getLogger("voyage.ai")


def llm_ayarli() -> bool:
    return bool(os.getenv("LLM_API_KEY") and os.getenv("LLM_BASE_URL") and os.getenv("LLM_MODEL"))


GECICI_HATALAR = {429, 500, 502, 503, 504}


def llm_modelleri() -> list[str]:
    """LLM_MODEL virgülle ayrılmış birden çok model olabilir: ilk model yoğunsa sıradaki denenir."""
    return [m.strip() for m in os.getenv("LLM_MODEL", "").split(",") if m.strip()]


def llm_cagir(kullanici_mesajlari: list[str], bugun: date,
              zaman_asimi: float = 12,
              sistem_istemi: str | None = None) -> tuple[dict | None, str | None]:
    """OpenAI uyumlu /chat/completions çağrısı. (json_sözlük, hata_mesajı) döner.

    * Model yoğunsa (429/503 gibi geçici hata) 1 sn bekleyip bir kez daha dener,
      yine olmazsa LLM_MODEL'deki sıradaki modele geçer.
    * Bazı servisler response_format'ı desteklemez; 400 alınırsa onsuz tekrar denenir.
    * LLM_REASONING_EFFORT (örn. Gemini için "low") verilirse isteğe eklenir.
    * sistem_istemi verilirse seyahat bilgisi istemi yerine o kullanılır
      (6. hafta: rota isteği ve şehir açıklaması aynı fonksiyonu kullanır).
    """
    if not llm_ayarli():
        return None, "LLM_API_KEY, LLM_BASE_URL ve LLM_MODEL .env'de tanımlı değil."
    import httpx

    url = os.getenv("LLM_BASE_URL", "").rstrip("/") + "/chat/completions"
    basliklar = {"Authorization": f"Bearer {os.getenv('LLM_API_KEY')}"}
    hatalar: list[str] = []

    for model in llm_modelleri():
        govde = {
            "model": model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": sistem_istemi or SISTEM_ISTEMI.format(bugun=bugun.isoformat())},
                {"role": "user", "content": "\n".join(f"- {m}" for m in kullanici_mesajlari)},
            ],
        }
        if os.getenv("LLM_REASONING_EFFORT"):
            govde["reasoning_effort"] = os.getenv("LLM_REASONING_EFFORT")

        cevap = None
        for deneme in range(2):  # geçici hatada aynı modelle bir kez daha
            try:
                cevap = httpx.post(url, json=govde, timeout=zaman_asimi, headers=basliklar)
                if cevap.status_code == 400 and ("response_format" in govde or "reasoning_effort" in govde):
                    # Bu model isteğe bağlı ayarlardan birini tanımıyor: onlarsız tekrar dene
                    govde.pop("response_format", None)
                    govde.pop("reasoning_effort", None)
                    cevap = httpx.post(url, json=govde, timeout=zaman_asimi, headers=basliklar)
            except httpx.TimeoutException:
                cevap = None
                hatalar.append(f"{model}: {zaman_asimi:.0f} saniyede cevap vermedi")
                break  # zaman aşımında aynı modeli bekletme, sıradakine geç
            except Exception as hata:  # ağ hatası (ör. sunucu bağlantıyı kesti)
                cevap = None
                hatalar.append(f"{model}: bağlantı hatası ({type(hata).__name__})")
                break  # sıradaki modeli dene
            if cevap.status_code in GECICI_HATALAR and deneme == 0:
                time.sleep(1)
                continue
            break

        if cevap is None:
            continue
        if cevap.status_code in GECICI_HATALAR:
            hatalar.append(f"{model}: HTTP {cevap.status_code} (yoğun/sınır)")
            continue
        if cevap.status_code == 404:
            # Bu model yok ya da kapatılmış (ör. eski model): sıradaki modeli dene
            hatalar.append(f"{model}: HTTP 404 (model bulunamadı/kapatılmış)")
            continue
        if cevap.status_code >= 400:
            # Anahtar yanlış (401/403) gibi: diğer modeller de aynı hatayı verir
            return None, f"LLM HTTP {cevap.status_code} ({model}): {cevap.text[:300]}"
        try:
            icerik = cevap.json()["choices"][0]["message"]["content"] or ""
        except Exception as hata:
            return None, f"LLM beklenmeyen cevap biçimi: {type(hata).__name__}"

        # ```json ... ``` ya da baştaki/sondaki açıklamayı temizle
        eslesme = re.search(r"\{.*\}", icerik, re.S)
        if not eslesme:
            return None, f"LLM JSON döndürmedi: {icerik[:200]}"
        try:
            veri = json.loads(eslesme.group(0))
        except json.JSONDecodeError as hata:
            return None, f"LLM geçersiz JSON döndürdü: {hata}"
        if not isinstance(veri, dict):
            return None, "LLM JSON nesnesi döndürmedi."
        return veri, None

    return None, "Hiçbir model cevap vermedi: " + "; ".join(hatalar)


MESAJ_TURLERI = {"seyahat", "selamlasma", "soru", "konu_disi"}


def _sohbet_bilgisi(veri: dict) -> dict | None:
    """LLM'in son mesaj için verdiği tür ve sohbet cevabı (kontrol edilmiş)."""
    tur = veri.get("mesaj_turu")
    cevap = veri.get("sohbet_cevabi")
    if tur not in MESAJ_TURLERI:
        return None
    if tur == "seyahat":
        return {"tur": tur, "cevap": None}
    if not isinstance(cevap, str) or not 2 <= len(cevap.strip()) <= 600:
        return None
    return {"tur": tur, "cevap": cevap.strip()}


def llm_ile_cikar_tam(kullanici_mesajlari: list[str], bugun: date) -> tuple[dict | None, dict | None]:
    """LLM ile çıkarım: (bilgi, sohbet). Hata olursa sebebi backend penceresine yazılır
    ve (None, None) döner (asistan kurallarla devam eder)."""
    if not llm_ayarli():
        return None, None
    veri, hata = llm_cagir(kullanici_mesajlari, bugun)
    if hata:
        log.warning("AI asistan kurallara geçti: %s", hata)
        return None, None
    bilgi = {a: veri[a] for a in ALANLAR if veri.get(a) not in (None, "")}
    return bilgi, _sohbet_bilgisi(veri)


def llm_ile_cikar(kullanici_mesajlari: list[str], bugun: date) -> dict | None:
    return llm_ile_cikar_tam(kullanici_mesajlari, bugun)[0]


# LLM yokken sohbet mesajlarına kısa, hazır cevaplar
SELAM = re.compile(r"\b(merhaba|merhabalar|selam|selamlar|hey|naber|nas[ıi]ls[ıi]n|g[üu]nayd[ıi]n|"
                   r"iyi (g[üu]nler|ak[şs]amlar|geceler)|kolay gelsin|alo)\b")
TESEKKUR = re.compile(r"\b(te[şs]ekk[üu]r\w*|sa[ğg] ?ol\w*|eyvallah)\b")
KIMSIN = re.compile(r"(sen kimsin|ne yapabilirsin|neler yapabilirsin|nas[ıi]l [çc]al[ıi][şs][ıi]yorsun|"
                    r"yard[ıi]m|ne i[şs]e yar)")

# Kalkış sorusuna şehir değil, gündelik bir cevap ("tamam", "bilmiyorum")
GUNLUK_CEVAP = re.compile(r"\b(tamam|evet|hay[ıi]r|bilmiyorum|olur|peki|ok|okey|tabii|belki|"
                          r"fark etmez|farketmez|emin de[ğg]ilim|yok)\b")

DAVET = ("Nasıl bir seyahat düşündüğünü bir cümleyle anlatabilirsin: nereden, ne zaman, "
         "kaç kişi, bütçen ve neleri sevdiğin.")


def kural_sohbet(son_mesaj: str, son_mesaj_bilgisi: dict) -> dict | None:
    """Son mesajda seyahat bilgisi yoksa ve selam/teşekkür/soru ise hazır cevap."""
    if son_mesaj_bilgisi:
        return None
    m = kucult(son_mesaj)
    if KIMSIN.search(m):
        return {"tur": "soru", "cevap": (
            "Ben VoyageAI'ın seyahat asistanıyım. Anlattığın seyahatten tarih, bütçe, kişi sayısı "
            "ve ilgi alanlarını anlarım; sana uygun şehirleri, uçuş-otel seçeneklerini ve gün gün "
            "gezi rotasını hazırlarım. " + DAVET)}
    if TESEKKUR.search(m):
        return {"tur": "selamlasma", "cevap": "Rica ederim! Başka bir şey eklemek istersen buradayım."}
    if SELAM.search(m):
        return {"tur": "selamlasma", "cevap": "Merhaba! Ben VoyageAI'ın seyahat asistanıyım. " + DAVET}
    return None


def cikar_ve_sohbet(kullanici_mesajlari: list[str], bugun: date,
                    sehirler: list[str] | None = None,
                    kalkis_sozlugu: dict | None = None,
                    kodlar: set[str] | None = None) -> tuple[dict, str, dict | None]:
    """Bütün kullanıcı mesajlarından bilgi çıkarır ve son mesaj sohbet mesajıysa
    ona verilecek cevabı da bulur. (bilgi, kaynak, sohbet) döner."""
    kural: dict = {}
    son_bilgi: dict = {}
    kalkis_cevabi = None   # son mesaj kalkış sorusuna kısa cevapsa o şehir
    kalkis_uyarisi = None  # son mesaj kalkış sorusuna cevap ama kullanılamıyor
    son = kullanici_mesajlari[-1] if kullanici_mesajlari else ""
    for sira, mesaj in enumerate(kullanici_mesajlari):  # sonraki mesaj öncekini günceller
        son_bilgi = kural_tabanli_cikar(mesaj, bugun, sehirler, kalkis_sozlugu, kodlar)
        # Konuşma sürüyor ve kalkış şehri hâlâ eksikse asistan onu sormuştur:
        # "roma" gibi tek kelimelik cevap kalkış şehridir (eksiz yazıldığı için
        # kural_tabanli_cikar onu tanımaz).
        if (kural and kalkis_sozlugu and not kural.get("origin_city")
                and not son_bilgi.get("origin_city")):
            bulunan = kisa_kalkis_cevabi(mesaj, kalkis_sozlugu)
            son_mu = sira == len(kullanici_mesajlari) - 1
            hedef = kural.get("destination")
            if bulunan and hedef and kucult(hedef) == kucult(bulunan[0]):
                if son_mu:
                    kalkis_uyarisi = (f"{hedef} gideceğin şehir; yola çıkacağın şehir "
                                      "farklı olmalı (örn. İstanbul).")
            elif bulunan:
                son_bilgi = {k: v for k, v in son_bilgi.items() if k != "destination"}
                son_bilgi["origin_city"], son_bilgi["origin_airport_code"] = bulunan
                if son_mu:
                    kalkis_cevabi = bulunan[0]
            elif son_mu and not son_bilgi and not kural_sohbet(mesaj, {}) and len(mesaj.split()) <= 3 \
                    and not any(c.isdigit() for c in mesaj) and not GUNLUK_CEVAP.search(kucult(mesaj)):
                kalkis_uyarisi = (f"\u201c{mesaj.strip()}\u201d adında havalimanı olan bir şehir "
                                  "bulamadım; yazımını kontrol eder misin?")
        kural = birlestir(kural, son_bilgi)

    uyari = {"tur": "soru", "cevap": kalkis_uyarisi} if kalkis_uyarisi else None
    llm, sohbet = llm_ile_cikar_tam(kullanici_mesajlari, bugun)
    if llm is None:
        return kural, "kural", uyari or kural_sohbet(son, son_bilgi)
    if kalkis_cevabi:
        # LLM tek kelimelik cevabı varış sanmış olabilir; kalkış olarak bunu kullan
        llm = {k: v for k, v in llm.items() if k not in ("origin_city", "origin_airport_code")
               and not (k == "destination" and kucult(str(v)) == kucult(kalkis_cevabi))}
        sohbet = None
    if uyari:
        sohbet = uyari
    elif sohbet is None and kullanici_mesajlari:
        # LLM tür/cevap vermediyse hazır cevaplara bak
        sohbet = kural_sohbet(son, son_bilgi)
    # LLM'in boş bıraktığını kurallarla tamamla
    return birlestir(kural, llm), "llm", sohbet


def cikar(kullanici_mesajlari: list[str], bugun: date,
          sehirler: list[str] | None = None,
          kalkis_sozlugu: dict | None = None, kodlar: set[str] | None = None) -> tuple[dict, str]:
    """Bütün kullanıcı mesajlarından bilgi çıkarır. (bilgi, kaynak) döner."""
    bilgi, kaynak, _ = cikar_ve_sohbet(kullanici_mesajlari, bugun, sehirler, kalkis_sozlugu, kodlar)
    return bilgi, kaynak


# ---------------------------------------------------------------- birleştirme ve kontrol

def birlestir(eski: dict, yeni: dict) -> dict:
    """Yeni gelen dolu alanlar eskisinin üstüne yazılır. Ağırlıklar dörtlü grup olarak değişir."""
    sonuc = dict(eski)
    for alan, deger in yeni.items():
        if alan in AGIRLIKLAR or deger in (None, ""):
            continue
        sonuc[alan] = deger
    if any(yeni.get(a) is not None for a in AGIRLIKLAR):
        for a in AGIRLIKLAR:
            sonuc[a] = yeni.get(a) or 0
    return sonuc


def _tarih(deger) -> date | None:
    if isinstance(deger, date):
        return deger
    try:
        return date.fromisoformat(str(deger)[:10])
    except (TypeError, ValueError):
        return None


def dogrula(bilgi: dict, bugun: date,
            sehirler: list[str] | None = None,
            kalkis_sozlugu: dict | None = None,
            kodlar: set[str] | None = None) -> tuple[dict, list[str], list[str]]:
    """(temiz_bilgi, eksik_alanlar, hata_mesajlari) döndürür.

    Gidilecek şehir isteğe bağlıdır. Verildiyse ve şehir listesinde yoksa
    seyahati engellemez; temiz["varis_notu"] ile kullanıcıya söylenir.
    """
    temiz = dict(bilgi)
    temiz.pop("varis_notu", None)
    eksik: list[str] = []
    hatalar: list[str] = []

    varis = str(temiz.get("destination") or "").strip()
    if not varis:
        temiz["destination"] = None
    elif sehirler is not None:
        eslesen = next((s for s in sehirler if kucult(s) == kucult(varis)), None)
        temiz["destination"] = eslesen
        if eslesen is None:
            temiz["varis_notu"] = (
                f"{varis} şu an şehir listemizde yok; seyahat oluşunca sana önerilen "
                "şehirlerden birini seçebilirsin."
            )

    sehir = str(temiz.get("origin_city") or "").strip()
    if sehir:
        if kalkis_sozlugu:
            from havalimani_arama import normalize
            bulunan = kalkis_sozlugu.get(normalize(sehir))
            if bulunan:
                temiz["origin_city"] = bulunan[0]
                if not temiz.get("origin_airport_code"):
                    temiz["origin_airport_code"] = bulunan[1]
        else:
            eslesen = next((s for s in HAVALIMANLARI if kucult(s) == kucult(sehir)), None)
            if eslesen:
                temiz["origin_city"] = eslesen
                if not temiz.get("origin_airport_code"):
                    temiz["origin_airport_code"] = HAVALIMANLARI[eslesen]
    else:
        eksik.append("origin_city")
    kod = str(temiz.get("origin_airport_code") or "").strip().upper()
    if kod and kodlar is not None and kod not in kodlar and kalkis_sozlugu:
        # LLM yanlış/uydurma kod verdiyse ve şehri tanıyorsak şehrin kodunu kullan
        from havalimani_arama import normalize
        bulunan = kalkis_sozlugu.get(normalize(temiz.get("origin_city")))
        if bulunan:
            kod = bulunan[1]
    if kod:
        temiz["origin_airport_code"] = kod
        if kodlar is not None and kod not in kodlar:
            hatalar.append(f"{kod} geçerli bir havalimanı kodu değil; listeden bir havalimanı seç.")
    elif sehir:
        eksik.append("origin_airport_code")

    try:
        butce = float(temiz.get("budget_try")) if temiz.get("budget_try") is not None else None
    except (TypeError, ValueError):
        butce = None
    if butce is None:
        eksik.append("budget_try")
    elif butce <= 0:
        hatalar.append("Bütçe sıfırdan büyük olmalı.")
    else:
        temiz["budget_try"] = round(butce, 2)

    try:
        kisi = int(temiz.get("people_count")) if temiz.get("people_count") is not None else None
    except (TypeError, ValueError):
        kisi = None
    if kisi is None:
        eksik.append("people_count")
    elif not 1 <= kisi <= 20:
        hatalar.append("Kişi sayısı 1 ile 20 arasında olmalı.")
    else:
        temiz["people_count"] = kisi

    bas, bit = _tarih(temiz.get("start_date")), _tarih(temiz.get("end_date"))
    if bas is None:
        eksik.append("start_date")
    if bit is None:
        eksik.append("end_date")
    if bas and bas < bugun:
        hatalar.append("Başlangıç tarihi geçmişte kalıyor.")
    if bas and bit and bit <= bas:
        hatalar.append("Dönüş tarihi gidiş tarihinden sonra olmalı.")
    if bas:
        temiz["start_date"] = bas.isoformat()
    if bit:
        temiz["end_date"] = bit.isoformat()

    agirlik = []
    for a in AGIRLIKLAR:
        try:
            agirlik.append(max(0, int(temiz.get(a)))) if temiz.get(a) is not None else None
        except (TypeError, ValueError):
            pass
    if len(agirlik) < 4 or sum(agirlik) == 0:
        eksik.append("interests")
    elif sum(agirlik) == 100:
        # Kullanıcının kartta girdiği değerler (5'in katı olmasa da) aynen korunur
        temiz.update(dict(zip(AGIRLIKLAR, agirlik)))
    else:
        temiz.update(agirliklari_yuvarla(dict(zip(AGIRLIKLAR, agirlik))))

    return temiz, eksik, hatalar


SORULAR = {
    "origin_city": "Hangi şehirden yola çıkacaksın?",
    "origin_airport_code": "Hangi havalimanından uçacaksın? (örn. IST, SAW, ADB)",
    "start_date": "Hangi tarihler arasında gitmek istiyorsun? (örn. 15-20 Temmuz)",
    "end_date": "Ne zaman döneceksin ya da kaç gün kalacaksın?",
    "budget_try": "Toplam bütçen ne kadar? (örn. 40 bin TL)",
    "people_count": "Kaç kişi gideceksiniz?",
    "interests": "Seyahatte en çok neyden hoşlanırsın: doğa, yemek, tarih/kültür, gece hayatı?",
}


def sohbet_yaniti(sohbet: dict | None, bilgi_var: bool, eksik: list[str], hatalar: list[str]) -> str | None:
    """Son mesaj sohbet mesajıysa gösterilecek cevap; değilse None.
    Seyahat konuşması sürüyorsa cevabın sonuna kalınan yerdeki soru eklenir."""
    if not sohbet or sohbet.get("tur") == "seyahat" or not sohbet.get("cevap"):
        return None
    cevap = sohbet["cevap"]
    if bilgi_var and cevap.endswith(DAVET):
        # Seyahati zaten anlatmaya başladı: baştan anlatmaya davet etme
        cevap = cevap[: -len(DAVET)].rstrip()
    if bilgi_var and (eksik or hatalar):
        devam = yanit_uret(eksik, hatalar).removeprefix("Birkaç bilgi daha lazım: ")
        cevap += " Kaldığımız yerden devam edelim: " + devam
    elif bilgi_var:
        cevap += " Bilgilerin kartta hazır; kontrol edip onaylayabilirsin."
    return cevap


def yanit_uret(eksik: list[str], hatalar: list[str]) -> str:
    """Kullanıcıya gösterilecek asistan cevabı (kurallı, LLM'e bırakılmaz)."""
    if hatalar:
        return " ".join(hatalar) + " Düzeltebilir misin?"
    if eksik:
        # Tarihler tek soruda sorulur
        sorular = []
        for alan in eksik:
            if alan == "end_date" and "start_date" in eksik:
                continue
            sorular.append(SORULAR[alan])
        if len(sorular) == 1:
            return sorular[0]
        return "Birkaç bilgi daha lazım: " + " ".join(sorular[:2])
    return "Harika, gerekli her şey tamam! Anladığım bilgileri kartta gösterdim; kontrol et, gerekirse düzelt ve onayla."


def baslik_uret(bilgi: dict) -> str:
    bas, bit = _tarih(bilgi.get("start_date")), _tarih(bilgi.get("end_date"))
    tarih = f" ({bas:%d.%m}–{bit:%d.%m.%Y})" if bas and bit else ""
    if bilgi.get("destination"):
        return f"{bilgi.get('origin_city', 'Yeni')} → {bilgi['destination']} seyahati{tarih}"[:150]
    return f"{bilgi.get('origin_city', 'Yeni')} çıkışlı seyahat{tarih}"[:150]
