"""6. hafta (Kişi B): 20 örnek cümleyle AI rota isteği testi.

Her cümle hem gerçek LLM'e (.env'deki model) hem de kural tabanlı çözümleyiciye
verilir, sonuç beklenenle karşılaştırılır. Sonuç tablosu ekrana yazılır ve
ai_test_sonuclari.csv dosyasına kaydedilir (raporda kullanmak için).

Kullanım (backend klasöründe, sanal ortam açıkken):
    python ai_test.py
    python ai_test.py --sadece-kural     (LLM'e hiç gitmeden)

Not: Ücretsiz LLM anahtarlarında dakikada istek sınırı vardır; betik her
cümleden sonra biraz bekler. LLM bir cümlede hiç cevap vermezse (yoğunluk,
sınır) 30 saniye bekleyip o cümleyi bir kez daha dener. Sonuçta "cevap
gelmedi" ile "yanlış anladı" ayrı sayılır.
"""
import csv
import json
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

from ai_cikarim import llm_ayarli  # noqa: E402
from ai_test_cumleleri import MEVCUT_SAAT, ROTA_TESTLERI, SEHIR, YERLER, etkin_saat, karsilastir  # noqa: E402
from rota_filtre import filtre_ozeti  # noqa: E402
from rota_istek import kural_tabanli_cevir, llm_ile_cevir  # noqa: E402

BEKLEME_SN = 8
TEKRAR_BEKLEME_SN = 30


def ozet(sonuc):
    if sonuc is None:
        return "(cevap yok)"
    if not sonuc.get("anlasildi"):
        return "anlaşılmadı"
    parcalar = []
    if sonuc.get("sifirla"):
        parcalar.append("SIFIRLA")
    metin = filtre_ozeti(sonuc["filtre"])
    if metin != "Filtre yok":
        parcalar.append(metin)
    saat = etkin_saat(sonuc)
    if saat != MEVCUT_SAAT and "Günde" not in metin:
        parcalar.append(f"Günde {saat} saat")
    return " · ".join(parcalar) or "değişiklik yok"


def main():
    # Windows PowerShell'de ✔/✘ karakterleri hata vermesin
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sadece_kural = "--sadece-kural" in sys.argv
    llm_var = llm_ayarli() and not sadece_kural
    if not llm_var and not sadece_kural:
        print("UYARI: .env'de LLM ayarı yok; sadece kural tabanlı sonuçlar yazılacak.\n")

    satirlar = []
    sayac = {"llm": 0, "kural": 0, "cevapsiz": 0}
    for no, (cumle, beklenen) in enumerate(ROTA_TESTLERI, 1):
        kural = kural_tabanli_cevir(cumle, [ad for ad, _ in YERLER])
        kural_gecti, kural_sorun = karsilastir(kural, beklenen)
        sayac["kural"] += kural_gecti

        llm = llm_gecti = None
        llm_sorun = []
        if llm_var:
            llm = llm_ile_cevir(cumle, SEHIR, YERLER, None, MEVCUT_SAAT)
            if llm is None:
                print(f"    (LLM cevap vermedi, {TEKRAR_BEKLEME_SN} sn bekleyip tekrar deniyorum...)")
                time.sleep(TEKRAR_BEKLEME_SN)
                llm = llm_ile_cevir(cumle, SEHIR, YERLER, None, MEVCUT_SAAT)
            if llm is None:
                sayac["cevapsiz"] += 1
                llm_gecti, llm_sorun = False, ["LLM cevap vermedi (backend uyarısına bak)"]
            else:
                llm_gecti, llm_sorun = karsilastir(llm, beklenen)
            sayac["llm"] += bool(llm_gecti)

        print(f"{no:2}. {cumle}")
        if llm_var:
            print(f"    LLM  : {'✔' if llm_gecti else '✘'} {ozet(llm)}"
                  + (f"   <- {'; '.join(llm_sorun)}" if llm_sorun else ""))
        print(f"    Kural: {'✔' if kural_gecti else '✘'} {ozet(kural)}"
              + (f"   <- {'; '.join(kural_sorun)}" if kural_sorun else ""))
        satirlar.append({
            "no": no,
            "cumle": cumle,
            "beklenen": json.dumps(beklenen, ensure_ascii=False),
            "llm_sonuc": ozet(llm) if llm_var else "",
            "llm_dogru": ("evet" if llm_gecti else "hayır") if llm_var else "",
            "kural_sonuc": ozet(kural),
            "kural_dogru": "evet" if kural_gecti else "hayır",
        })
        if llm_var and no < len(ROTA_TESTLERI):
            time.sleep(BEKLEME_SN)

    toplam = len(ROTA_TESTLERI)
    print("\nSONUÇ")
    if llm_var:
        print(f"  LLM  : {sayac['llm']}/{toplam} doğru (%{round(sayac['llm'] / toplam * 100)})")
        cevapli = toplam - sayac["cevapsiz"]
        if sayac["cevapsiz"]:
            print(f"         {sayac['cevapsiz']} cümlede LLM'den cevap gelmedi (yoğunluk/sınır).")
        if cevapli:
            print(f"         Cevap verdiği {cevapli} cümlenin {sayac['llm']}'i doğru "
                  f"(%{round(sayac['llm'] / cevapli * 100)}).")
    print(f"  Kural: {sayac['kural']}/{toplam} doğru (%{round(sayac['kural'] / toplam * 100)})")

    dosya = Path(__file__).resolve().parent / "ai_test_sonuclari.csv"
    with dosya.open("w", newline="", encoding="utf-8-sig") as f:
        yazici = csv.DictWriter(f, fieldnames=list(satirlar[0]))
        yazici.writeheader()
        yazici.writerows(satirlar)
    print(f"\nTablo kaydedildi: {dosya.name} (Excel ile açabilirsin)")


if __name__ == "__main__":
    main()
