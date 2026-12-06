"""8. hafta (Ayşe Kıraş): istek sınırı için tarayıcının IP adresinin bulunması.

Bütün istekler Nuxt üzerinden geldiği için backend herkesi aynı IP'den geliyor
sanıyordu. Nuxt asıl adresi X-Voyage-Client-IP ile iletir; backend bu başlığa
yalnızca iç ağdan gelen isteklerde güvenmeli.
"""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
pytest.importorskip("fastapi")
pytest.importorskip("psycopg")

from veritabani_ortak import env_yukle  # noqa: E402

env_yukle()
import os  # noqa: E402

os.environ.setdefault("JWT_SECRET", "test-icin-en-az-32-karakterlik-gizli-anahtar")
import main  # noqa: E402


def istek(dogrudan, baslik=None, xff=None):
    basliklar = {}
    if baslik is not None:
        basliklar["x-voyage-client-ip"] = baslik
    if xff is not None:
        basliklar["x-forwarded-for"] = xff
    return SimpleNamespace(client=SimpleNamespace(host=dogrudan), headers=basliklar)


@pytest.mark.parametrize("nuxt", ["127.0.0.1", "172.20.0.4", "10.0.0.7", "192.168.1.5", "::1"])
def test_nuxttan_gelen_baslik_kullanilir(nuxt):
    assert main.istemci_ip(istek(nuxt, "88.230.12.34")) == "88.230.12.34"


def test_farkli_kullanicilar_farkli_sayilir():
    a = main.istemci_ip(istek("172.20.0.4", "88.230.12.34"))
    b = main.istemci_ip(istek("172.20.0.4", "31.145.0.9"))
    assert a != b


def test_disaridan_gelen_baslik_yok_sayilir():
    # Backend'e internetten doğrudan gelen biri başlığı yazarak sınırı atlatamaz
    assert main.istemci_ip(istek("88.230.12.34", "1.2.3.4")) == "88.230.12.34"


def test_x_forwarded_fora_guvenilmez():
    assert main.istemci_ip(istek("127.0.0.1", xff="1.2.3.4")) == "127.0.0.1"


@pytest.mark.parametrize("bozuk", ["", "abc", "1.2.3.4; DROP", "999.1.1.1"])
def test_bozuk_baslik_yok_sayilir(bozuk):
    assert main.istemci_ip(istek("127.0.0.1", bozuk)) == "127.0.0.1"
