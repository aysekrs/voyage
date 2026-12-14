"""Rota algoritmasını 88 şehrin gerçek verisiyle ölçer (Nazlıcan Akpınar, 9. hafta).

Rapordaki "Rota: Değerlendirme" bölümü için. Veritabanı gerekmez; backend/veri/yerler_tam.csv
okunur ve backend/rota_algoritmasi.py ile rota_planlayici.py doğrudan çağrılır.

Üç ölçüm:
1. Şehirdeki bütün yerlerin tek bir turu: sırasız (veritabanı sırası), sadece Nearest Neighbor
   (NN) ve NN + 2-opt toplam kuş uçuşu mesafesi.
2. En fazla 9 yeri olan şehirlerde bütün sıralamalar denenip en kısa yol bulunur (aynı başlangıç
   noktasıyla) ve NN + 2-opt'un ondan ne kadar uzun olduğu hesaplanır.
3. Uygulamanın gerçekte ürettiği plan: 3 gün x günde 6 saat. Günlere bölme sonrası her günün
   sırası NN ile ve NN + 2-opt ile karşılaştırılır; yer sığma oranı ve yol süresi raporlanır.

Kullanım (proje kökünden):
    python degerlendirme/rota_degerlendir.py
Sonuç: degerlendirme/sonuclar/rota.md ve rota.csv
"""
from __future__ import annotations

import csv
import statistics
import sys
import time
from collections import defaultdict
from itertools import permutations
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK / "backend"))

from rota_algoritmasi import nearest_neighbor, rota_mesafesi, two_opt  # noqa: E402
from rota_planlayici import rota_hesapla  # noqa: E402

GUN, SAAT = 3, 6
TAM_ARAMA_EN_FAZLA = 9


def yerleri_oku() -> tuple[dict, dict]:
    veri = KOK / "backend" / "veri"
    with open(veri / "sehirler_tam.csv", encoding="utf-8-sig") as f:
        sehirler = {r["sehir_id"]: r for r in csv.DictReader(f)}
    yerler = defaultdict(list)
    with open(veri / "yerler_tam.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r.get("fiyat_turu") == "kapali" or not r["enlem"] or not r["ziyaret_suresi"]:
                continue
            yerler[r["sehir_id"]].append({
                "id": int(r["yer_id"]), "ad": r["ad"], "kategori": r["kategori"],
                "lat": float(r["enlem"]), "lon": float(r["boylam"]),
                "ziyaret_suresi": int(float(r["ziyaret_suresi"])), "coordinate_status": "ANA_TABLO",
            })
    for liste in yerler.values():
        liste.sort(key=lambda y: y["id"])  # "sırasız" = veritabanındaki kayıt sırası
    return sehirler, yerler


def en_kisa_yol(yerler: list[dict]) -> float:
    """Aynı ilk yerden başlayan bütün sıralamalar arasında en kısa açık yol."""
    ilk, kalan = yerler[0], yerler[1:]
    return min(rota_mesafesi([ilk, *p]) for p in permutations(kalan))


def main():
    sehirler, yerler = yerleri_oku()
    satirlar = []
    for sehir_id, liste in yerler.items():
        if len(liste) < 3:
            continue
        sehir = sehirler[sehir_id]
        sirasiz = rota_mesafesi(liste)
        bas = time.perf_counter()
        nn = nearest_neighbor(liste)
        nn_km = rota_mesafesi(nn)
        opt = two_opt(nn)
        sure_ms = (time.perf_counter() - bas) * 1000
        opt_km = rota_mesafesi(opt)
        en_kisa = en_kisa_yol(liste) if len(liste) <= TAM_ARAMA_EN_FAZLA else None

        plan = rota_hesapla({"ad": sehir["ad"], "ulke": sehir["ulke"]}, liste, {}, int(sehir_id), GUN, SAAT)
        plan_km = plan["total_distance_km"]
        plan_nn_km = sum(g["distance_before_2opt_km"] for g in plan["itinerary"])
        satirlar.append({
            "sehir": sehir["ad"], "yer": len(liste),
            "sirasiz_km": round(sirasiz, 2), "nn_km": round(nn_km, 2), "nn_2opt_km": round(opt_km, 2),
            "en_kisa_km": round(en_kisa, 2) if en_kisa is not None else "",
            "sure_ms": round(sure_ms, 1),
            "plan_yer": plan["routed_places"], "plan_sigmayan": plan["excluded"]["not_fitting_in_days"],
            "plan_nn_km": round(plan_nn_km, 2), "plan_km": round(plan_km, 2),
            "plan_yol_dk": plan["total_travel_minutes"],
        })
    satirlar.sort(key=lambda s: -s["yer"])

    klasor = Path(__file__).resolve().parent / "sonuclar"
    klasor.mkdir(exist_ok=True)
    with open(klasor / "rota.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar[0]))
        w.writeheader()
        w.writerows(satirlar)
    md = ozet(satirlar)
    (klasor / "rota.md").write_text(md, encoding="utf-8")
    print(md)


def yuzde(a: float, b: float) -> float:
    return 100 * (a - b) / a if a else 0.0


def ozet(s: list[dict]) -> str:
    n = len(s)
    top = {k: sum(r[k] for r in s) for k in ("sirasiz_km", "nn_km", "nn_2opt_km", "plan_nn_km", "plan_km")}
    nn_kazanc = [yuzde(r["sirasiz_km"], r["nn_km"]) for r in s]
    opt_kazanc = [yuzde(r["nn_km"], r["nn_2opt_km"]) for r in s]
    opt_daha_iyi = sum(r["nn_2opt_km"] < r["nn_km"] - 1e-6 for r in s)
    kucuk = [r for r in s if r["en_kisa_km"] != ""]
    sapma = [100 * (r["nn_2opt_km"] - r["en_kisa_km"]) / r["en_kisa_km"] for r in kucuk if r["en_kisa_km"]]
    nn_sapma = [100 * (r["nn_km"] - r["en_kisa_km"]) / r["en_kisa_km"] for r in kucuk if r["en_kisa_km"]]
    optimal = sum(abs(x) < 1e-6 for x in sapma)
    plan_yer = sum(r["plan_yer"] for r in s)
    plan_sig = sum(r["plan_sigmayan"] for r in s)
    sureler = [r["sure_ms"] for r in s]

    satir = [
        "# Rota algoritması değerlendirmesi",
        "",
        f"Veri: `backend/veri/yerler_tam.csv`, en az 3 yeri olan {n} şehir, toplam {sum(r['yer'] for r in s)} yer "
        "(kalıcı kapalı yerler hariç). Mesafeler kuş uçuşu (Haversine).",
        "",
        "## 1. Şehirdeki bütün yerlerin tek turu",
        "",
        f"| Yöntem | Toplam mesafe ({n} şehir) | Bir öncekine göre kısalma (şehir ortalaması) |",
        "|---|---|---|",
        f"| Sırasız (veritabanı sırası) | {top['sirasiz_km']:,.0f} km | - |",
        f"| Nearest Neighbor | {top['nn_km']:,.0f} km | %{statistics.mean(nn_kazanc):.0f} |",
        f"| Nearest Neighbor + 2-opt | {top['nn_2opt_km']:,.0f} km | %{statistics.mean(opt_kazanc):.1f} |",
        "",
        f"2-opt, {n} şehirden {opt_daha_iyi} tanesinde NN rotasını kısalttı, hiçbirinde uzatmadı. "
        f"Şehir başına süre: ortalama {statistics.mean(sureler):.0f} ms, en fazla {max(sureler):.0f} ms.",
        "",
        f"## 2. En kısa yolla karşılaştırma (en fazla {TAM_ARAMA_EN_FAZLA} yerli {len(kucuk)} şehir)",
        "",
        "Bütün sıralamalar denenerek aynı başlangıç noktasından en kısa yol bulundu.",
        "",
        "| Yöntem | En kısa yoldan ortalama sapma | En kötü sapma | En kısa yolu bulduğu şehir |",
        "|---|---|---|---|",
        f"| Nearest Neighbor | %{statistics.mean(nn_sapma):.1f} | %{max(nn_sapma):.1f} | "
        f"{sum(abs(x) < 1e-6 for x in nn_sapma)}/{len(nn_sapma)} |",
        f"| Nearest Neighbor + 2-opt | %{statistics.mean(sapma):.1f} | %{max(sapma):.1f} | {optimal}/{len(sapma)} |",
        "",
        f"## 3. Uygulamanın planı ({GUN} gün x günde {SAAT} saat)",
        "",
        f"- Planlara giren yer: {plan_yer}; süreye sığmayan: {plan_sig}.",
        f"- Günlere bölündükten sonra gün içi sıra: sadece NN {top['plan_nn_km']:,.0f} km, NN + 2-opt "
        f"{top['plan_km']:,.0f} km (%{yuzde(top['plan_nn_km'], top['plan_km']):.1f} daha kısa).",
        f"- Şehir başına ortalama tahmini yol süresi: {statistics.mean(r['plan_yol_dk'] for r in s):.0f} dk "
        f"({GUN} gün toplam).",
        "",
        "## En çok yeri olan 10 şehir",
        "",
        "| Şehir | Yer | Sırasız | NN | NN + 2-opt | 2-opt kazancı |",
        "|---|---|---|---|---|---|",
    ]
    for r in s[:10]:
        satir.append(f"| {r['sehir']} | {r['yer']} | {r['sirasiz_km']:.1f} km | {r['nn_km']:.1f} km | "
                     f"{r['nn_2opt_km']:.1f} km | %{yuzde(r['nn_km'], r['nn_2opt_km']):.1f} |")
    satir += ["", "Şehir şehir ayrıntı: `rota.csv`."]
    return "\n".join(satir) + "\n"


if __name__ == "__main__":
    main()
