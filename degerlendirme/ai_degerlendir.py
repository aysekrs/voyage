"""AI asistanın bilgi çıkarma başarısını ölçer: ai_test_seti.py (50 cümle) ya da
ai_test_seti_yeni.py (30 cümle, ayrı tutulan test seti; --set yeni).

Kullanım (proje kökünden):
    python degerlendirme/ai_degerlendir.py            # kural tabanlı çıkarım (anahtar gerekmez)
    python degerlendirme/ai_degerlendir.py --llm      # backend/.env'deki LLM ile (LLM_* gerekir)

Sonuçlar degerlendirme/sonuclar/ altına yazılır:
    ai_<yontem>.md   -> rapora konacak tablolar
    ai_<yontem>.csv  -> cümle cümle ayrıntı

Bu betik Kişi B'nin koduna dokunmaz; backend/ai_cikarim.py'deki fonksiyonları
dışarıdan çağırır.
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from collections import defaultdict
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_cikarim  # noqa: E402
import ai_test_seti  # noqa: E402
import ai_test_seti_yeni  # noqa: E402

SETLER = {"ilk": ai_test_seti, "yeni": ai_test_seti_yeni}

ALANLAR = ["origin_city", "origin_airport_code", "destination", "people_count",
           "budget_try", "start_date", "end_date"]
ALAN_ADLARI = {
    "origin_city": "Kalkış şehri", "origin_airport_code": "Havalimanı kodu",
    "destination": "Varış şehri", "people_count": "Kişi sayısı", "budget_try": "Bütçe",
    "start_date": "Başlangıç tarihi", "end_date": "Bitiş tarihi",
    "ilgi": "Baskın ilgi alanı", "ilgi_istemez": "İstenmeyen ilgi alanı",
}
AGIRLIKLAR = ai_cikarim.AGIRLIKLAR


def sehirler() -> list[str]:
    with open(KOK / "backend" / "veri" / "sehirler_tam.csv", encoding="utf-8-sig") as f:
        return [r["ad"] for r in csv.DictReader(f)]


def esit(alan: str, beklenen, bulunan) -> bool:
    if isinstance(beklenen, list):
        return any(esit(alan, b, bulunan) for b in beklenen)
    if alan in ("people_count", "budget_try"):
        try:
            return abs(float(bulunan) - float(beklenen)) < 0.5
        except (TypeError, ValueError):
            return False
    return str(bulunan) == str(beklenen)


def alan_sonucu(alan, beklenen, bulunan) -> str:
    """dogru | dogru_bos | eksik | yanlis | fazla"""
    if beklenen is None:
        return "dogru_bos" if bulunan in (None, "") else "fazla"
    if bulunan in (None, ""):
        return "eksik"
    return "dogru" if esit(alan, beklenen, bulunan) else "yanlis"


def ilgi_sonucu(beklenen: list[str], bilgi: dict) -> str:
    agirlik = {a: bilgi.get(a) for a in AGIRLIKLAR if bilgi.get(a) is not None}
    belirgin = bool(agirlik) and len(set(agirlik.values())) > 1
    if not beklenen:
        return "dogru_bos" if not belirgin else "fazla"
    if not belirgin:
        return "eksik"
    en_yuksek = max(agirlik.values())
    ustler = {a for a, v in agirlik.items() if v == en_yuksek}
    return "dogru" if ustler & set(beklenen) else "yanlis"


def istemez_sonucu(alan: str, bilgi: dict) -> str:
    agirlik = {a: bilgi.get(a) for a in AGIRLIKLAR if bilgi.get(a) is not None}
    if not agirlik or len(set(agirlik.values())) == 1:
        return "eksik"
    return "dogru" if agirlik.get(alan) == min(agirlik.values()) else "yanlis"


def calistir(llm: bool, test_seti, bugun):
    liste = sehirler()
    satirlar = []
    for i, ornek in enumerate(test_seti, 1):
        bas = time.perf_counter()
        if llm:
            bilgi, kaynak = ai_cikarim.cikar([ornek["metin"]], bugun, liste)
        else:
            bilgi, kaynak = ai_cikarim.kural_tabanli_cikar(ornek["metin"], bugun, liste), "kural"
        sure_ms = (time.perf_counter() - bas) * 1000
        beklenen = ornek["beklenen"]
        yoksay = set(ornek.get("yoksay", []))
        sonuc = {}
        for alan in ALANLAR:
            if alan in yoksay:
                continue
            sonuc[alan] = alan_sonucu(alan, beklenen.get(alan), bilgi.get(alan))
        sonuc["ilgi"] = ilgi_sonucu(beklenen.get("ilgi", []), bilgi)
        if "ilgi_istemez" in beklenen:
            sonuc["ilgi_istemez"] = istemez_sonucu(beklenen["ilgi_istemez"], bilgi)
        satirlar.append({"no": i, "grup": ornek["grup"], "metin": ornek["metin"], "kaynak": kaynak,
                         "sure_ms": round(sure_ms, 1), "sonuc": sonuc, "bilgi": bilgi, "beklenen": beklenen})
    return satirlar


def oran(pay, payda) -> str:
    return f"%{100 * pay / payda:.0f}" if payda else "-"


def ozet_yaz(satirlar, yontem: str, set_adi: str = "ai_test_seti.py", bugun=None) -> str:
    sayac = defaultdict(lambda: defaultdict(int))
    for s in satirlar:
        for alan, r in s["sonuc"].items():
            sayac[alan][r] += 1

    satir = ["| Alan | Doğru | Boş ve doğru | Eksik | Yanlış | Fazladan | Doğruluk | Kesinlik | Duyarlılık |",
             "|---|---|---|---|---|---|---|---|---|"]
    top_d = top_n = 0
    for alan in ALANLAR + ["ilgi", "ilgi_istemez"]:
        c = sayac[alan]
        n = sum(c.values())
        d = c["dogru"] + c["dogru_bos"]
        top_d += d
        top_n += n
        kesinlik = oran(c["dogru"], c["dogru"] + c["yanlis"] + c["fazla"])
        duyarlilik = oran(c["dogru"], c["dogru"] + c["eksik"] + c["yanlis"])
        satir.append(f"| {ALAN_ADLARI[alan]} | {c['dogru']} | {c['dogru_bos']} | {c['eksik']} | {c['yanlis']} | "
                     f"{c['fazla']} | {oran(d, n)} | {kesinlik} | {duyarlilik} |")
    tam = sum(all(r in ("dogru", "dogru_bos") for r in s["sonuc"].values()) for s in satirlar)

    gruplar = defaultdict(lambda: [0, 0, 0])
    for s in satirlar:
        g = gruplar[s["grup"]]
        g[0] += 1
        g[1] += all(r in ("dogru", "dogru_bos") for r in s["sonuc"].values())
        g[2] += sum(r in ("dogru", "dogru_bos") for r in s["sonuc"].values()) / len(s["sonuc"])
    grup_adi = {"tam": "Tam ve düzgün cümle", "eksik": "Eksik bilgili cümle", "bicim": "Farklı sayı/tarih yazımı",
                "ilgi": "İlgi alanı ve olumsuz ifade", "gunluk": "Günlük dil, küçük harf, yazım hatası"}
    grup_satir = ["| Grup | Cümle | Tamamen doğru cümle | Ortalama alan doğruluğu |", "|---|---|---|---|"]
    for k in ["tam", "eksik", "bicim", "ilgi", "gunluk"]:
        n, t, ort = gruplar[k]
        grup_satir.append(f"| {grup_adi[k]} | {n} | {t} ({oran(t, n)}) | {oran(ort, n)} |")

    hatalar = []
    for s in satirlar:
        yanlislar = {a: r for a, r in s["sonuc"].items() if r not in ("dogru", "dogru_bos")}
        if yanlislar:
            ayrinti = ", ".join(
                f"{ALAN_ADLARI[a]}: {r} (beklenen {s['beklenen'].get(a, '-')}, bulunan "
                f"{s['bilgi'].get(a, '-') if a not in ('ilgi', 'ilgi_istemez') else {k[:-7]: s['bilgi'].get(k) for k in AGIRLIKLAR}})"
                for a, r in yanlislar.items())
            hatalar.append(f"{s['no']}. \"{s['metin']}\" → {ayrinti}")

    ort_sure = sum(s["sure_ms"] for s in satirlar) / len(satirlar)
    kaynaklar = defaultdict(int)
    for s in satirlar:
        kaynaklar[s["kaynak"]] += 1
    return "\n".join([
        f"# AI bilgi çıkarma değerlendirmesi ({yontem})",
        "",
        f"Test seti: {len(satirlar)} cümle (degerlendirme/{set_adi}), bugünün tarihi {bugun} kabul edildi.",
        f"Kaynak dağılımı: {dict(kaynaklar)}. Ortalama süre: {ort_sure:.1f} ms/cümle.",
        "",
        "## Alan bazında sonuç",
        "",
        *satir,
        "",
        f"**Genel alan doğruluğu:** {oran(top_d, top_n)} ({top_d}/{top_n} alan).  ",
        f"**Bütün alanları doğru olan cümle:** {tam}/{len(satirlar)} ({oran(tam, len(satirlar))}).",
        "",
        "Tanımlar: *Doğru* = beklenen değer bulundu; *Boş ve doğru* = cümlede bilgi yoktu, sistem de doldurmadı;",
        "*Eksik* = bilgi vardı, bulunamadı; *Yanlış* = farklı değer bulundu; *Fazladan* = cümlede olmayan bir değer",
        "dolduruldu. Kesinlik = doğru / (doğru + yanlış + fazladan); duyarlılık = doğru / (doğru + eksik + yanlış).",
        "",
        "## Cümle grubuna göre",
        "",
        *grup_satir,
        "",
        "## Hatalı cümleler",
        "",
        *hatalar,
        "",
    ])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true", help="backend/.env'deki LLM ile çalıştır")
    ap.add_argument("--set", choices=sorted(SETLER), default="ilk",
                    help="ilk: 50 cümle (geliştirmede kullanıldı), yeni: 30 cümle (ayrı tutulan test seti)")
    args = ap.parse_args()
    if args.llm:
        from dotenv import load_dotenv
        load_dotenv(KOK / "backend" / ".env")
        if not ai_cikarim.llm_ayarli():
            sys.exit("LLM_API_KEY, LLM_BASE_URL ve LLM_MODEL backend/.env'de tanımlı değil.")
    yontem = "llm" if args.llm else "kural"
    set_modulu = SETLER[args.set]
    satirlar = calistir(args.llm, set_modulu.TEST_SETI, set_modulu.BUGUN)
    ek = "" if args.set == "ilk" else f"_{args.set}"

    klasor = Path(__file__).resolve().parent / "sonuclar"
    klasor.mkdir(exist_ok=True)
    md = ozet_yaz(satirlar, "LLM + kural kontrolü" if args.llm else "kural tabanlı",
                 f"{set_modulu.__name__}.py", set_modulu.BUGUN)
    (klasor / f"ai_{yontem}{ek}.md").write_text(md, encoding="utf-8")
    with open(klasor / f"ai_{yontem}{ek}.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["no", "grup", "metin", "kaynak", "sure_ms", *ALANLAR, "ilgi", "ilgi_istemez"])
        for s in satirlar:
            w.writerow([s["no"], s["grup"], s["metin"], s["kaynak"], s["sure_ms"],
                        *[s["sonuc"].get(a, "yoksay") for a in ALANLAR],
                        s["sonuc"]["ilgi"], s["sonuc"].get("ilgi_istemez", "")])
    print(md)


if __name__ == "__main__":
    main()
