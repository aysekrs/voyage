"""6. Hafta: seyahat durumu ve panel (dashboard) için saf hesaplar.

Veritabanı yok; tek başına test edilir (tests/test_trip_durumu.py).

Durumlar (şemadaki sabit liste):
    taslak      -> şehir henüz seçilmedi
    planlandı   -> şehir seçildi
    tamamlandı  -> seyahat bitti (dönüş tarihi geçti ya da kullanıcı işaretledi)

Kurallar:
  - Seyahat şehirsiz oluşursa "taslak", şehirle oluşursa "planlandı".
  - Şehir seçilince "taslak" -> "planlandı".
  - Şehir kaldırılırsa (düzenlemede boş bırakılırsa) -> "taslak".
  - Kayıtlı durum "planlandı" ve dönüş tarihi geçmişse ekranda "tamamlandı"
    görünür (veritabanını güncellemek için zamanlanmış iş gerekmez).
  - Kullanıcı elle "tamamlandı" ya da "taslak" yapabilir; şehir seçilmeden
    "planlandı" yapılamaz.
"""
from datetime import date

TASLAK = "taslak"
PLANLANDI = "planlandı"
TAMAMLANDI = "tamamlandı"
DURUMLAR = (TASLAK, PLANLANDI, TAMAMLANDI)


def baslangic_durumu(sehir_secili: bool) -> str:
    return PLANLANDI if sehir_secili else TASLAK


def duzenleme_sonrasi_durum(mevcut: str, sehir_secili: bool) -> str:
    if not sehir_secili:
        return TASLAK
    if mevcut == TASLAK:
        return PLANLANDI
    return mevcut


def gorunen_durum(kayitli: str | None, bitis: date, bugun: date) -> str:
    """Ekranda gösterilecek durum."""
    kayitli = kayitli if kayitli in DURUMLAR else TASLAK
    if kayitli == PLANLANDI and bitis < bugun:
        return TAMAMLANDI
    return kayitli


def elle_degistirilebilir_mi(yeni: str, sehir_secili: bool) -> str | None:
    """Uygunsa None, değilse kullanıcıya gösterilecek hata mesajı."""
    if yeni not in DURUMLAR:
        return "Durum taslak, planlandı ya da tamamlandı olmalıdır."
    if yeni == PLANLANDI and not sehir_secili:
        return "Seyahati planlandı yapmak için önce bir şehir seçmelisin."
    return None


# ---------------------------------------------------------------
# Panel (dashboard)
# ---------------------------------------------------------------

def zaman_durumu(baslangic: date, bitis: date, bugun: date) -> str:
    if bitis < bugun:
        return "gecmis"
    if baslangic <= bugun:
        return "devam"
    return "yaklasan"


def panoyu_olustur(seyahatler: list[dict], bugun: date) -> dict:
    """seyahatler: start_date, end_date, status, budget_try alanlarını içeren sözlükler.

    Dönen sözlük:
      next_trip  -> en yakın (devam eden ya da başlayacak) seyahat, yoksa None
      upcoming   -> devam eden + yaklaşan seyahatler, en yakın tarih önce
      past       -> geçmiş seyahatler, en yeni önce
      stats      -> sayılar ve yaklaşan seyahatlerin toplam bütçesi
    """
    yaklasan, gecmis = [], []
    for s in seyahatler:
        kopya = dict(s)
        kopya["status"] = gorunen_durum(s.get("status"), s["end_date"], bugun)
        kopya["timing"] = zaman_durumu(s["start_date"], s["end_date"], bugun)
        kopya["days_left"] = max(0, (s["start_date"] - bugun).days)
        (gecmis if kopya["timing"] == "gecmis" else yaklasan).append(kopya)

    yaklasan.sort(key=lambda s: (s["start_date"], s.get("id") or 0))
    gecmis.sort(key=lambda s: (s["end_date"], s.get("id") or 0), reverse=True)

    def sayi(durum):
        return sum(1 for s in yaklasan + gecmis if s["status"] == durum)

    return {
        "today": bugun,
        "next_trip": yaklasan[0] if yaklasan else None,
        "upcoming": yaklasan,
        "past": gecmis,
        "stats": {
            "total": len(seyahatler),
            "upcoming": len(yaklasan),
            "past": len(gecmis),
            "draft": sayi(TASLAK),
            "planned": sayi(PLANLANDI),
            "completed": sayi(TAMAMLANDI),
            "upcoming_budget_try": round(
                sum(float(s.get("budget_try") or 0) for s in yaklasan), 2
            ),
        },
    }
