"""VoyageAI - 7. hafta (Kişi B): ortak masraf hesabı (kim kime ne kadar borçlu).

Veritabanına bağlanmaz; tests/test_masraf.py ile test edilir.

Kurallar
* Bütün hesap kuruş (tam sayı) üzerinden yapılır; 0.1 + 0.2 gibi ondalık
  hataları olmaz, paylar toplamı masrafa kuruşu kuruşuna eşit çıkar.
* Eşit bölmede artan kuruşlar sıradaki ilk kişilere birer birer verilir
  (100 TL / 3 kişi -> 33,34 + 33,33 + 33,33).
* Bakiye = ödediği - payına düşen (+ yaptığı ödemeler - aldığı ödemeler).
  Artı bakiye alacaklı, eksi bakiye borçlu demektir. Bakiyelerin toplamı 0'dır.
* Borçlar en az sayıda transferle kapatılır: en çok borçlu olan, en çok
  alacaklı olana ödeyecek şekilde eşleştirilir (açgözlü yöntem). n kişi için
  en fazla n-1 transfer çıkar.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal


def kurus(tutar) -> int:
    """TL -> kuruş (yarım kuruş yukarı yuvarlanır)."""
    return int((Decimal(str(tutar)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def tl(kurus_degeri: int) -> float:
    return kurus_degeri / 100


def esit_bol(tutar_try, uye_idleri: list[int]) -> dict[int, float]:
    """Tutarı kişiler arasında eşit böler; toplam tam olarak tutara eşittir."""
    if not uye_idleri:
        raise ValueError("Masraf en az bir kişi arasında bölünmeli.")
    if len(set(uye_idleri)) != len(uye_idleri):
        raise ValueError("Bir kişi iki kez seçilmiş.")
    toplam = kurus(tutar_try)
    taban, artan = divmod(toplam, len(uye_idleri))
    return {uid: tl(taban + (1 if i < artan else 0)) for i, uid in enumerate(uye_idleri)}


def ozel_bol(tutar_try, tutar_orijinal, paylar_orijinal: dict[int, float]) -> dict[int, float]:
    """Kullanıcı kimin ne kadar ödeyeceğini masrafın kendi para biriminde girdi
    (ör. 60 EUR'luk hesabın 40'ı Ali'ye, 20'si Ayşe'ye). Paylar orijinal tutara
    eşit olmalı; TL'ye aynı oranla çevrilir, son kuruş farkı en büyük paya eklenir."""
    if not paylar_orijinal:
        raise ValueError("Masraf en az bir kişi arasında bölünmeli.")
    if any(p < 0 for p in paylar_orijinal.values()):
        raise ValueError("Pay eksi olamaz.")
    toplam_pay = sum(kurus(p) for p in paylar_orijinal.values())
    if toplam_pay != kurus(tutar_orijinal):
        raise ValueError(
            f"Payların toplamı ({tl(toplam_pay):.2f}) masraf tutarına "
            f"({float(tutar_orijinal):.2f}) eşit olmalı."
        )
    toplam_try = kurus(tutar_try)
    sonuc = {uid: (kurus(p) * toplam_try) // toplam_pay for uid, p in paylar_orijinal.items()}
    fark = toplam_try - sum(sonuc.values())
    en_buyuk = max(paylar_orijinal, key=lambda u: kurus(paylar_orijinal[u]))
    sonuc[en_buyuk] += fark
    return {uid: tl(k) for uid, k in sonuc.items()}


def bakiyeler(uye_idleri: list[int], masraflar: list[dict], paylar: list[dict],
              odemeler: list[dict] | None = None) -> dict[int, dict]:
    """Her kişi için {"paid", "owed", "settled_out", "settled_in", "net"} (TL).

    masraflar: [{"paid_by_member_id", "amount_try"}]
    paylar:    [{"member_id", "share_try"}]
    odemeler:  [{"debtor_member_id", "creditor_member_id", "amount_try"}]
    """
    k = {uid: {"paid": 0, "owed": 0, "settled_out": 0, "settled_in": 0} for uid in uye_idleri}

    def kisi(uid):
        # Listede olmayan biri geçerse (veri tutarsızlığı) yine de hesaba kat
        return k.setdefault(uid, {"paid": 0, "owed": 0, "settled_out": 0, "settled_in": 0})

    for m in masraflar:
        kisi(m["paid_by_member_id"])["paid"] += kurus(m["amount_try"])
    for p in paylar:
        kisi(p["member_id"])["owed"] += kurus(p["share_try"])
    for o in odemeler or []:
        kisi(o["debtor_member_id"])["settled_out"] += kurus(o["amount_try"])
        kisi(o["creditor_member_id"])["settled_in"] += kurus(o["amount_try"])

    sonuc = {}
    for uid, d in k.items():
        net = d["paid"] - d["owed"] + d["settled_out"] - d["settled_in"]
        sonuc[uid] = {alan: tl(deger) for alan, deger in d.items()} | {"net": tl(net)}
    return sonuc


def borclari_sadelestir(netler: dict[int, float]) -> list[dict]:
    """Bakiyelerden "kim kime ne kadar ödemeli" listesi (en az transfer).

    netler: {üye_id: net TL}; artı = alacaklı, eksi = borçlu.
    Dönen: [{"from_member_id", "to_member_id", "amount_try"}], büyükten küçüğe.
    """
    alacaklilar = sorted(((kurus(n), uid) for uid, n in netler.items() if kurus(n) > 0), reverse=True)
    borclular = sorted(((-kurus(n), uid) for uid, n in netler.items() if kurus(n) < 0), reverse=True)
    alacaklilar = [list(x) for x in alacaklilar]
    borclular = [list(x) for x in borclular]

    transferler = []
    i = j = 0
    while i < len(borclular) and j < len(alacaklilar):
        miktar = min(borclular[i][0], alacaklilar[j][0])
        if miktar > 0:
            transferler.append({
                "from_member_id": borclular[i][1],
                "to_member_id": alacaklilar[j][1],
                "amount_try": tl(miktar),
            })
        borclular[i][0] -= miktar
        alacaklilar[j][0] -= miktar
        if borclular[i][0] == 0:
            i += 1
        if alacaklilar[j][0] == 0:
            j += 1
    return sorted(transferler, key=lambda t: -t["amount_try"])
