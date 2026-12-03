"""7. hafta (Ayşe Kıraş): anahtar ve ayar güvenlik kontrolü.

Değerleri ekrana YAZMAZ; sadece var mı, yeterince güçlü mü, yanlışlıkla
GitHub'a gidiyor mu kontrol eder.

Çalıştırma (backend klasöründe):
    py guvenlik_kontrol.py

Kontroller:
 1. backend/.env var mı, .gitignore onu dışarıda bırakıyor mu, git'te takip ediliyor mu
 2. JWT_SECRET en az 32 karakter mi, örnek metin mi, tahmin edilebilir mi
 3. DATABASE_URL tanımlı mı, örnek şifre (SIFRE) kalmış mı
 4. DEV_MODE / COOKIE_SECURE uyarıları (canlıya çıkarken)
 5. İsteğe bağlı anahtarlar (LLM, RapidAPI, SMTP) tanımlı mı -> yoksa ne olur
 6. Git'te takip edilen dosyalarda anahtara benzeyen metin var mı
Çıkış kodu: sorun varsa 1, yoksa 0 (CI'da da kullanılabilir).
"""
from __future__ import annotations

import math
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
KOK = BACKEND.parent
ORNEK_JWT = "en-az-32-karakterlik-rastgele-bir-metin"

# Anahtara benzeyen kalıplar (sağlayıcıların bilinen biçimleri)
KALIPLAR = {
    "Google / Gemini API anahtarı": re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),
    "OpenAI anahtarı": re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{20,}"),
    "Groq anahtarı": re.compile(r"\bgsk_[A-Za-z0-9]{20,}"),
    "RapidAPI anahtarı": re.compile(r"(?i)rapidapi[^\n]{0,40}['\"][0-9a-f]{40,60}['\"]"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    "Özel anahtar (PEM)": re.compile(r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----"),
    "Şifreli veritabanı adresi": re.compile(r"postgres(?:ql)?://[^:\s/]+:(?!SIFRE@)[^@\s'\"]{3,}@"),
}
TARANMAYAN = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".docx", ".xlsx", ".lock"}


def env_oku(yol: Path) -> dict[str, str]:
    degerler = {}
    for satir in yol.read_text(encoding="utf-8").splitlines():
        satir = satir.strip()
        if not satir or satir.startswith("#") or "=" not in satir:
            continue
        ad, deger = satir.split("=", 1)
        degerler[ad.strip()] = deger.strip().strip('"').strip("'")
    return degerler


def entropi(metin: str) -> float:
    """Karakter başına bit; rastgele üretilmiş anahtarlarda ~4+, kelimelerde daha düşük."""
    if not metin:
        return 0.0
    sayac = Counter(metin)
    return -sum(n / len(metin) * math.log2(n / len(metin)) for n in sayac.values())


def git(*arg: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *arg], cwd=KOK, capture_output=True, text=True)


def jwt_sorunlari(gizli: str) -> list[str]:
    if not gizli:
        return ["JWT_SECRET tanımlı değil: sunucu başlamaz."]
    sorunlar = []
    if gizli == ORNEK_JWT:
        sorunlar.append("JWT_SECRET hâlâ .env.example'daki örnek metin: herkes oturum çerezi üretebilir.")
    if len(gizli) < 32:
        sorunlar.append(f"JWT_SECRET {len(gizli)} karakter; en az 32 olmalı.")
    if entropi(gizli) < 3.5:
        sorunlar.append("JWT_SECRET tahmin edilebilir görünüyor (tekrarlı ya da kelime). Rastgele üretin.")
    return sorunlar


def dosyalari_tara() -> list[str]:
    bulunan = []
    for yol in git("ls-files").stdout.splitlines():
        p = KOK / yol
        if p.suffix.lower() in TARANMAYAN or not p.is_file() or p.name == ".env.example":
            continue
        try:
            icerik = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for ad, kalip in KALIPLAR.items():
            for eslesme in kalip.finditer(icerik):
                satir_no = icerik.count("\n", 0, eslesme.start()) + 1
                parca = eslesme.group(0)
                bulunan.append(f"{yol}:{satir_no}  {ad}  ({parca[:6]}…)")
    return bulunan


def main() -> int:
    hatalar: list[str] = []
    uyarilar: list[str] = []
    bilgiler: list[str] = []

    env_yolu = BACKEND / ".env"
    if not env_yolu.exists():
        hatalar.append("backend/.env yok. .env.example'ı kopyalayıp doldurun.")
        env = {}
    else:
        env = env_oku(env_yolu)
        if git("check-ignore", "-q", "backend/.env").returncode != 0:
            hatalar.append(".gitignore backend/.env'i dışarıda bırakmıyor!")
        if git("ls-files", "--error-unmatch", "backend/.env").returncode == 0:
            hatalar.append("backend/.env git'te takip ediliyor! `git rm --cached backend/.env` ve anahtarları yenileyin.")

    hatalar += jwt_sorunlari(env.get("JWT_SECRET", ""))

    db_url = env.get("DATABASE_URL", "")
    if not db_url:
        hatalar.append("DATABASE_URL tanımlı değil.")
    elif "SIFRE@" in db_url:
        hatalar.append("DATABASE_URL'de örnek şifre (SIFRE) duruyor.")

    if env.get("DEV_MODE", "false").lower() == "true":
        uyarilar.append("DEV_MODE=true: doğrulama kodları terminale yazılır. Canlıda false olmalı.")
    if env.get("COOKIE_SECURE", "false").lower() != "true":
        uyarilar.append("COOKIE_SECURE=false: yerelde normal; canlıda (https) true olmalı.")

    istege_bagli = {
        "LLM_API_KEY": "AI asistan kurallarla çalışır (yapay zekâ yok)",
        "FLIGHT_API_KEY": "uçuş aramasında örnek veri kullanılır",
        "HOTEL_API_KEY": "otel aramasında örnek veri kullanılır",
        "SMTP_HOST": "doğrulama kodu e-postayla gitmez (DEV_MODE'da terminale yazılır)",
    }
    for ad, sonuc in istege_bagli.items():
        bilgiler.append(f"{ad}: {'tanımlı' if env.get(ad) else 'boş -> ' + sonuc}")

    bulunan = dosyalari_tara()
    if bulunan:
        hatalar.append("Git'teki dosyalarda anahtara benzeyen metin bulundu:")
        hatalar += [f"   {b}" for b in bulunan]

    print("VoyageAI güvenlik kontrolü\n")
    for b in bilgiler:
        print(f"  [bilgi]  {b}")
    for u in uyarilar:
        print(f"  [uyarı]  {u}")
    for h in hatalar:
        print(f"  [HATA]   {h}")
    print("\nSonuç:", "SORUN VAR" if hatalar else "anahtarlar güvende")
    return 1 if hatalar else 0


if __name__ == "__main__":
    sys.exit(main())
