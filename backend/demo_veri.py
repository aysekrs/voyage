"""8. hafta (Nazlıcan Akpınar): demo için hazır kullanıcı ve hazır seyahatler.

Sunumda her şeyi sıfırdan girmek yerine bu betik bir kez çalıştırılır:

    Kullanıcı : demo@example.com  /  şifre: VoyageDemo2026!
    Seyahat 1 : "Roma kaçamağı" (3 kişi) -> öneriler hesaplanmış, Roma seçilmiş,
                rota kaydedilmiş, 2 misafir, 4 ortak masraf ve 1 ödeme
    Seyahat 2 : "Bahar tatili" (2 kişi, şehir seçilmemiş) -> sadece öneriler hazır

Her şey sitenin kullandığı API üzerinden kurulur (seyahat, öneri, rota, masraf);
yani demo verisi uygulamanın gerçek kurallarından geçer. Betik tekrar
çalıştırılabilir: demo kullanıcının eski seyahatleri silinip baştan kurulur.
Başka kullanıcılara dokunmaz.

Kullanım (backend klasöründe, Docker açıkken):
    python demo_veri.py
"""
from datetime import date, timedelta

from fastapi.testclient import TestClient

import main

EMAIL = "demo@example.com"
SIFRE = "VoyageDemo2026!"


def kullaniciyi_hazirla() -> None:
    """Demo kullanıcıyı açar ya da şifresini sıfırlar (eski seyahatler API ile silinir)."""
    with main.conn() as db:
        satir = db.execute("SELECT id FROM users WHERE email = %s", (EMAIL,)).fetchone()
        if satir:
            db.execute(
                "UPDATE users SET password_hash = %s, failed_logins = 0, locked_until = NULL WHERE id = %s",
                (main.passwords.hash(SIFRE), satir["id"]),
            )
            print("Demo kullanıcı zaten vardı; şifresi sıfırlandı.")
        else:
            db.execute(
                """INSERT INTO users (email, password_hash, kvkk_onay, kvkk_onay_tarihi)
                   VALUES (%s, %s, TRUE, NOW())""",
                (EMAIL, main.passwords.hash(SIFRE)),
            )
            print("Demo kullanıcı oluşturuldu.")


def kalkis_havalimani() -> str:
    with main.conn() as db:
        satir = db.execute(
            "SELECT iata FROM airports ORDER BY (iata = 'IST') DESC, iata LIMIT 1"
        ).fetchone()
    return satir["iata"] if satir else "IST"


def giris_yap(api) -> None:
    cevap = api.post("/auth/login", json={"email": EMAIL, "sifre": SIFRE})
    kontrol(cevap, "Giriş")
    # Çerez "secure" olabilir; test istemcisi http kullandığı için elle ekliyoruz
    api.cookies.set("voyage_session", cevap.cookies.get("voyage_session"))


def eski_seyahatleri_sil(api) -> None:
    seyahatler = kontrol(api.get("/trips"), "Seyahat listesi")
    seyahatler = seyahatler.get("trips", seyahatler) if isinstance(seyahatler, dict) else seyahatler
    silinen = sum(api.delete(f"/trips/{s['id']}").status_code in (200, 204) for s in seyahatler)
    if silinen:
        print(f"Demo kullanıcının {silinen} eski seyahati silindi.")


def kontrol(cevap, adim: str):
    if cevap.status_code >= 400:
        raise SystemExit(f"{adim} başarısız ({cevap.status_code}): {cevap.text[:300]}")
    return cevap.json()


def seyahat_ac(api, baslik, gun_sonra, gece, kisi, butce, agirlik, kalkis):
    baslangic = date.today() + timedelta(days=gun_sonra)
    doga, yemek, tarih, gece_hayati = agirlik
    return kontrol(api.post("/trips", json={
        "title": baslik,
        "destination": None,
        "start_date": baslangic.isoformat(),
        "end_date": (baslangic + timedelta(days=gece)).isoformat(),
        "origin_city": "İstanbul",
        "origin_airport_code": kalkis,
        "budget_try": butce,
        "people_count": kisi,
        "nature_weight": doga,
        "food_weight": yemek,
        "history_weight": tarih,
        "nightlife_weight": gece_hayati,
    }), f"'{baslik}' seyahati")


def masraf(api, trip_id, aciklama, kategori, tutar, para, odeyen, kisiler=None, paylar=None):
    govde = {
        "description": aciklama, "category": kategori, "amount": tutar,
        "currency": para, "paid_by_member_id": odeyen,
    }
    if paylar:
        govde |= {"split_mode": "ozel", "shares": [{"member_id": k, "amount": v} for k, v in paylar.items()]}
    else:
        govde |= {"split_mode": "esit", "member_ids": kisiler}
    return kontrol(api.post(f"/trips/{trip_id}/expenses", json=govde), f"'{aciklama}' masrafı")


def roma_seyahati(api, kalkis):
    seyahat = seyahat_ac(api, "Roma kaçamağı", 40, 3, 3, 90000, (10, 30, 50, 10), kalkis)
    t = seyahat["id"]

    oneriler = kontrol(api.post(f"/trips/{t}/options"), "Öneri hesabı")["options"]
    secilen = next((o for o in oneriler if o["city"] == "Roma"), oneriler[0])
    kontrol(api.post(f"/trips/{t}/options/{secilen['id']}/select"), "Şehir seçimi")
    kontrol(api.post(f"/trips/{t}/itinerary", json={"hours_per_day": 6}), "Rota")

    for ad in ("Elif", "Can"):
        kontrol(api.post(f"/trips/{t}/guests", json={"display_name": ad}), f"Misafir {ad}")
    uyeler = {u["name"]: u["id"] for u in kontrol(api.get(f"/trips/{t}/expenses"), "Üyeler")["members"]}
    ben = next(i for ad, i in uyeler.items() if ad not in ("Elif", "Can"))
    elif_, can = uyeler["Elif"], uyeler["Can"]
    herkes = [ben, elif_, can]

    masraf(api, t, "Uçak biletleri", "ulasim", 12600, "TRY", ben, herkes)
    masraf(api, t, "Otel (3 gece)", "konaklama", 450, "EUR", elif_, herkes)
    masraf(api, t, "Kolezyum biletleri", "aktivite", 54, "EUR", can, herkes)
    # Akşam yemeği: Can sadece içecek aldı, payı daha az
    ozet = masraf(api, t, "Trastevere'de akşam yemeği", "yemek", 95, "EUR", ben,
                  paylar={ben: 40, elif_: 40, can: 15})

    # Bir borç ödenmiş olsun (demoda "ödendi" görünümü için)
    if ozet["transfers"]:
        tr = ozet["transfers"][-1]
        kontrol(api.post(f"/trips/{t}/settlements", json={
            "debtor_member_id": tr["from_member_id"],
            "creditor_member_id": tr["to_member_id"],
            "amount_try": tr["amount_try"],
        }), "Ödeme")
    print(f"  Roma kaçamağı hazır: seyahat {t}, seçilen şehir {secilen['city']}")


def bahar_seyahati(api, kalkis):
    seyahat = seyahat_ac(api, "Bahar tatili", 100, 4, 2, 70000, (40, 30, 20, 10), kalkis)
    t = seyahat["id"]
    oneriler = kontrol(api.post(f"/trips/{t}/options"), "Öneri hesabı")["options"]
    print(f"  Bahar tatili hazır: seyahat {t}, {len(oneriler)} şehir önerildi (şehir seçilmedi)")


def calistir():
    kullaniciyi_hazirla()
    kalkis = kalkis_havalimani()
    with TestClient(main.app) as api:
        giris_yap(api)
        eski_seyahatleri_sil(api)
        print("Demo seyahatleri kuruluyor (öneri hesabı biraz sürebilir)...")
        roma_seyahati(api, kalkis)
        bahar_seyahati(api, kalkis)
    print(f"\nTamam. Sitede şu bilgilerle gir:\n  E-posta: {EMAIL}\n  Şifre  : {SIFRE}")


if __name__ == "__main__":
    calistir()
