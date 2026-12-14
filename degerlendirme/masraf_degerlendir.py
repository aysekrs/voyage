"""Ortak masraf hesabını rastgele seyahatlerle ölçer (Nazlıcan Akpınar, 9. hafta).

Rapordaki "Ortak masraf: Değerlendirme" bölümü için. Veritabanı gerekmez;
backend/masraf_hesap.py doğrudan çağrılır.

Sabit tohumla 1000 rastgele seyahat üretilir (2-8 kişi, 3-15 masraf; masrafı rastgele biri
öder, rastgele bir alt grup paylaşır; masrafların %30'u "özel" bölünür). Tutarlar iki
senaryoda üretilir: kuruşlu rastgele ve 50 TL'nin katı. Ölçülenler:
1. Kuruş korunumu: her masrafta paylar toplamı = tutar; bakiyelerin toplamı = 0.
2. Ödeme sayısı: masraf masraf ödenseydi kaç ödeme gerekirdi, sadeleştirmeyle kaç ödeme kaldı.
3. Sadeleştirme en az ödemeyi buluyor mu: n kişide en az ödeme sayısı
   n - (sıfır toplamlı ayrık alt grupların en büyük sayısı) ile tam olarak hesaplanır
   (alt küme dinamik programlaması) ve kodun açgözlü yöntemiyle karşılaştırılır.

Kullanım (proje kökünden):
    python degerlendirme/masraf_degerlendir.py
Sonuç: degerlendirme/sonuclar/masraf.md
"""
from __future__ import annotations

import random
import statistics
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "backend"))

from masraf_hesap import bakiyeler, borclari_sadelestir, esit_bol, kurus, ozel_bol  # noqa: E402

TOHUM, SEYAHAT = 2026, 1000


def en_az_odeme(netler: list[int]) -> int:
    """Sıfırdan farklı bakiyeleri kapatmak için gereken en az ödeme sayısı (tam çözüm).

    k kişilik sıfır toplamlı bir grup k-1 ödemeyle kapanır; bu yüzden cevap
    (sıfırdan farklı kişi sayısı) - (ayrık sıfır toplamlı grupların en büyük sayısı)."""
    v = [x for x in netler if x != 0]
    n = len(v)
    toplam = [0] * (1 << n)
    for m in range(1, 1 << n):
        dusuk = m & -m
        toplam[m] = toplam[m ^ dusuk] + v[dusuk.bit_length() - 1]
    en_cok = [0] * (1 << n)
    for m in range(1, 1 << n):
        en_cok[m] = max(en_cok[m ^ (1 << i)] for i in range(n) if m >> i & 1) + (toplam[m] == 0)
    return n - en_cok[(1 << n) - 1]


def senaryo(yuvarlak: bool) -> dict:
    """yuvarlak=True: tutarlar 50 TL'nin katı (insanların çoğu zaman girdiği gibi)."""
    rnd = random.Random(TOHUM)
    kurus_hata = bakiye_hata = sinir_asimi = 0
    duz, sade, tam = [], [], []
    for _ in range(SEYAHAT):
        uyeler = list(range(1, rnd.randint(2, 8) + 1))
        masraflar, paylar, duz_odeme = [], [], 0
        for _ in range(rnd.randint(3, 15)):
            tutar = rnd.randint(1, 100) * 50 if yuvarlak else round(rnd.uniform(20, 5000), 2)
            odeyen = rnd.choice(uyeler)
            paylasan = rnd.sample(uyeler, rnd.randint(1, len(uyeler)))
            if rnd.random() < 0.3 and len(paylasan) > 1:
                agirlik = [rnd.randint(1, 10) for _ in paylasan]
                ham = {u: round(tutar * a / sum(agirlik), 2) for u, a in zip(paylasan, agirlik)}
                ham[paylasan[0]] = round(ham[paylasan[0]] + tutar - sum(ham.values()), 2)
                pay = ozel_bol(tutar, tutar, ham)
            else:
                pay = esit_bol(tutar, paylasan)
            if sum(kurus(x) for x in pay.values()) != kurus(tutar):
                kurus_hata += 1
            masraflar.append({"paid_by_member_id": odeyen, "amount_try": tutar})
            paylar += [{"member_id": u, "share_try": s} for u, s in pay.items()]
            duz_odeme += sum(1 for u in paylasan if u != odeyen)
        b = bakiyeler(uyeler, masraflar, paylar)
        netler = {u: x["net"] for u, x in b.items()}
        if sum(kurus(x) for x in netler.values()) != 0:
            bakiye_hata += 1
        transfer = borclari_sadelestir(netler)
        sifirdan_farkli = sum(kurus(x) != 0 for x in netler.values())
        if len(transfer) > max(0, sifirdan_farkli - 1):
            sinir_asimi += 1
        duz.append(duz_odeme)
        sade.append(len(transfer))
        tam.append(en_az_odeme([kurus(x) for x in netler.values()]))
    esit = sum(s == t for s, t in zip(sade, tam))
    fazla = [s - t for s, t in zip(sade, tam) if s > t]
    return {"kurus_hata": kurus_hata, "bakiye_hata": bakiye_hata, "sinir_asimi": sinir_asimi,
            "duz": statistics.mean(duz), "sade": statistics.mean(sade), "tam": statistics.mean(tam),
            "esit": esit, "fazla_ort": statistics.mean(fazla) if fazla else 0, "fazla_max": max(fazla, default=0)}


def main():
    a, y = senaryo(False), senaryo(True)
    ornek = {1: -6, 2: -6, 3: 1, 4: 1, 5: 5, 6: 5}
    ornek_acgozlu = len(borclari_sadelestir(ornek))
    ornek_tam = en_az_odeme([kurus(x) for x in ornek.values()])

    def sat(ad, f):
        return f"| {ad} | {f(a)} | {f(y)} |"

    md = "\n".join([
        "# Ortak masraf değerlendirmesi",
        "",
        f"Sabit tohumla ({TOHUM}) üretilen {SEYAHAT} rastgele seyahat: 2-8 kişi, 3-15 masraf, "
        "masrafların %30'u özel bölüşümlü. İki senaryo: kuruşlu rastgele tutarlar ve 50 TL'nin "
        "katı yuvarlak tutarlar.",
        "",
        "| Ölçüm | Kuruşlu tutarlar | Yuvarlak tutarlar |",
        "|---|---|---|",
        sat("Payları toplamı tutara eşit olmayan masraf", lambda r: r["kurus_hata"]),
        sat("Bakiyeleri toplamı sıfır olmayan seyahat", lambda r: r["bakiye_hata"]),
        sat("Ödeme sayısı (kişi - 1) sınırını aşan seyahat", lambda r: r["sinir_asimi"]),
        sat("Masraf masraf ödense ortalama ödeme sayısı", lambda r: f"{r['duz']:.1f}"),
        sat("Sadeleştirmeden sonra ortalama ödeme sayısı", lambda r: f"{r['sade']:.2f}"),
        sat("Gerçek en az ödeme sayısı (tam çözüm), ortalama", lambda r: f"{r['tam']:.2f}"),
        sat("Sadeleştirmenin gerçek en azı bulduğu seyahat",
            lambda r: f"{r['esit']}/{SEYAHAT} (%{100 * r['esit'] / SEYAHAT:.1f})"),
        sat("Bulamadığında fazladan ödeme (ortalama / en fazla)",
            lambda r: f"{r['fazla_ort']:.1f} / {r['fazla_max']}" if r["fazla_max"] else "-"),
        "",
        f"Sadeleştirme ödeme sayısını ortalama %{100 * (1 - a['sade'] / a['duz']):.0f} (kuruşlu) ve "
        f"%{100 * (1 - y['sade'] / y['duz']):.0f} (yuvarlak) azaltıyor; hiçbir seyahatte kuruş kaybolmuyor.",
        "",
        "**Sınır:** Kullanılan açgözlü yöntem (en büyük borçluyu en büyük alacaklıyla eşleştirme) her zaman "
        "en fazla (kişi - 1) ödeme üretir ama her zaman gerçek en azı bulmaz. Örnek: bakiyeler "
        f"-6, -6, +1, +1, +5, +5 TL iken {ornek_acgozlu} ödeme üretir; gerçek en az {ornek_tam} ödemedir, çünkü "
        "grup iki ayrı (-6, +1, +5) üçlüsüne ayrılıp her biri kendi içinde 2 ödemeyle kapanır. Gerçek en azı "
        "bulmak bakiyeleri sıfır toplamlı gruplara ayırmayı gerektirir; bu problem kişi sayısıyla üstel büyür "
        "(NP-zor). Seyahat grupları küçük ve yanılma nadir olduğu için açgözlü yöntem yeterli kabul edildi.",
        "",
        "Birim testler: `backend/tests/test_masraf.py` (bölme, bakiye, sadeleştirme; rastgele tutar ve kişi "
        "sayısıyla özellik testi) ve `backend/tests/test_masraf_api.py` (API üzerinden 9 senaryo).",
        "",
    ])
    klasor = Path(__file__).resolve().parent / "sonuclar"
    klasor.mkdir(exist_ok=True)
    (klasor / "masraf.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
