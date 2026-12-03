"""VoyageAI - 7. hafta (Kişi B): ortak masraf API'si.

GET    /trips/{id}/expenses                     -> kişiler, masraflar, bakiyeler,
                                                   "kim kime ne kadar", ödemeler
POST   /trips/{id}/expenses                     -> masraf ekle
PUT    /trips/{id}/expenses/{masraf_id}         -> masrafı düzenle
DELETE /trips/{id}/expenses/{masraf_id}         -> masrafı sil
POST   /trips/{id}/guests                       -> hesabı olmayan arkadaşı ekle (sadece ad)
DELETE /trips/{id}/guests/{uye_id}              -> misafiri çıkar (masrafı yoksa)
POST   /trips/{id}/settlements                  -> borcu "ödendi" işaretle
DELETE /trips/{id}/settlements/{odeme_id}       -> ödemeyi geri al

Yetkiler: seyahatin hesabı olan her üyesi masraf ekler ve görür. Bir masrafı
onu ekleyen ya da seyahat sahibi düzenler/siler. Misafiri sahip ya da üyeler
ekleyebilir; hesap sahibi üyeler (e-postayla) A'nın /trips/{id}/members
uç noktasıyla eklenir.

Para birimi: masraf hangi para biriminde girildiyse o saklanır (amount,
currency); TL karşılığı A'nın kur servisiyle (trip_options.KurCevirici)
hesaplanıp amount_try alanına, kullanılan kur exchange_rate alanına yazılır.
Bakiyeler ve borçlar her zaman TL'dir. Hesap kuralları: masraf_hesap.py.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Cookie, HTTPException, Path
from pydantic import BaseModel, Field, field_validator, model_validator

import masraf_hesap as mh

router = APIRouter(tags=["Ortak masraf"])

KATEGORILER = {
    "ulasim": "Ulaşım",
    "konaklama": "Konaklama",
    "yemek": "Yeme-içme",
    "aktivite": "Aktivite",
    "alisveris": "Alışveriş",
    "diger": "Diğer",
}


def _main():
    import main
    return main


def _kur_tl(para_birimi: str) -> float:
    """1 birim para kaç TL? A'nın kur servisi (önce gerçek kur, olmazsa sahte kur)."""
    if para_birimi == "TRY":
        return 1.0
    from trip_options import KurCevirici
    return KurCevirici().kur(para_birimi)


# ---------------------------------------------------------------- girdiler

class PayGirdisi(BaseModel):
    member_id: int = Field(gt=0)
    amount: float = Field(ge=0)


class MasrafGirdisi(BaseModel):
    description: str = Field(min_length=1, max_length=200)
    category: Literal["ulasim", "konaklama", "yemek", "aktivite", "alisveris", "diger"] = "diger"
    amount: float = Field(gt=0, le=10_000_000)
    currency: str = Field(default="TRY", min_length=3, max_length=3)
    expense_date: date | None = None
    paid_by_member_id: int = Field(gt=0)
    # "esit": member_ids arasında eşit; "ozel": shares ile kim ne kadar (masrafın para biriminde)
    split_mode: Literal["esit", "ozel"] = "esit"
    member_ids: list[int] = Field(default_factory=list, max_length=50)
    shares: list[PayGirdisi] = Field(default_factory=list, max_length=50)

    @field_validator("description")
    @classmethod
    def _aciklama(cls, v):
        v = " ".join(v.split())
        if not v:
            raise ValueError("Açıklama boş olamaz.")
        return v

    @field_validator("currency")
    @classmethod
    def _para(cls, v):
        v = v.strip().upper()
        if not v.isalpha() or len(v) != 3:
            raise ValueError("Para birimi 3 harfli kod olmalı (TRY, EUR, USD...).")
        return v

    @model_validator(mode="after")
    def _bolme(self):
        if self.split_mode == "esit" and not self.member_ids:
            raise ValueError("Masrafı en az bir kişi arasında böl.")
        if self.split_mode == "ozel" and not self.shares:
            raise ValueError("Kimin ne kadar ödeyeceğini gir.")
        return self


class MisafirGirdisi(BaseModel):
    display_name: str = Field(min_length=1, max_length=60)

    @field_validator("display_name")
    @classmethod
    def _ad(cls, v):
        v = " ".join(v.split())
        if not v:
            raise ValueError("Ad boş olamaz.")
        return v


class OdemeGirdisi(BaseModel):
    debtor_member_id: int = Field(gt=0)
    creditor_member_id: int = Field(gt=0)
    amount_try: float = Field(gt=0, le=10_000_000)

    @model_validator(mode="after")
    def _farkli(self):
        if self.debtor_member_id == self.creditor_member_id:
            raise ValueError("Kişi kendine ödeme yapamaz.")
        return self


# --------------------------------------------------------------- yardımcılar

def _f(deger):
    return float(deger) if isinstance(deger, Decimal) else deger


def _seyahat(db, trip_id: int, user_id: int):
    """Seyahat + benim üyeliğim; üye değilse 404 (başkasının seyahati görünmez)."""
    satir = db.execute(
        """
        SELECT t.id, t.people_count, tm.id AS my_member_id, tm.role
        FROM trips t
        JOIN trip_members tm ON tm.trip_id = t.id AND tm.user_id = %s
        WHERE t.id = %s
        """,
        (user_id, trip_id),
    ).fetchone()
    if not satir:
        raise HTTPException(404, "Seyahat bulunamadı veya yetkiniz yok.")
    return satir


def _uyeler(db, trip_id: int) -> list[dict]:
    satirlar = db.execute(
        """
        SELECT tm.id, tm.user_id, tm.role, tm.display_name, u.email
        FROM trip_members tm
        LEFT JOIN users u ON u.id = tm.user_id
        WHERE tm.trip_id = %s
        ORDER BY (tm.role = 'owner') DESC, tm.id
        """,
        (trip_id,),
    ).fetchall()
    uyeler = []
    for s in satirlar:
        ad = s["display_name"] or (s["email"].split("@")[0] if s["email"] else f"Kişi {s['id']}")
        uyeler.append({
            "id": s["id"],
            "user_id": s["user_id"],
            "name": ad,
            "email": s["email"],
            "role": s["role"],
            "is_guest": s["user_id"] is None,
        })
    return uyeler


def _uyeleri_dogrula(uye_idleri, gecerli: set[int]):
    yabanci = [u for u in uye_idleri if u not in gecerli]
    if yabanci:
        raise HTTPException(422, "Seçilen kişilerden biri bu seyahatte değil.")


def _paylari_hesapla(data: MasrafGirdisi, amount_try: float, gecerli: set[int]) -> dict[int, float]:
    try:
        if data.split_mode == "esit":
            _uyeleri_dogrula(data.member_ids, gecerli)
            return mh.esit_bol(amount_try, data.member_ids)
        idler = [p.member_id for p in data.shares]
        if len(set(idler)) != len(idler):
            raise ValueError("Bir kişi iki kez yazılmış.")
        _uyeleri_dogrula(idler, gecerli)
        paylar = {p.member_id: p.amount for p in data.shares if p.amount > 0}
        return mh.ozel_bol(amount_try, data.amount, paylar)
    except ValueError as hata:
        raise HTTPException(422, str(hata))


def _masraf_yaz(db, trip_id: int, user_id: int, data: MasrafGirdisi, masraf_id: int | None = None) -> int:
    gecerli = {u["id"] for u in _uyeler(db, trip_id)}
    _uyeleri_dogrula([data.paid_by_member_id], gecerli)
    kur = _kur_tl(data.currency)
    amount_try = mh.tl(mh.kurus(data.amount * kur))
    if amount_try <= 0:
        raise HTTPException(422, "Tutar TL'ye çevrilince 0 çıkıyor.")
    paylar = _paylari_hesapla(data, amount_try, gecerli)

    degerler = (data.paid_by_member_id, data.description, data.category, data.amount,
                data.currency, kur, amount_try, data.expense_date)
    if masraf_id is None:
        masraf_id = db.execute(
            """
            INSERT INTO expenses (trip_id, paid_by_member_id, description, category, amount,
                                  currency, exchange_rate, amount_try, expense_date, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (trip_id, *degerler, user_id),
        ).fetchone()["id"]
    else:
        db.execute(
            """
            UPDATE expenses
            SET paid_by_member_id = %s, description = %s, category = %s, amount = %s,
                currency = %s, exchange_rate = %s, amount_try = %s, expense_date = %s,
                updated_at = NOW()
            WHERE id = %s AND trip_id = %s
            """,
            (*degerler, masraf_id, trip_id),
        )
        db.execute("DELETE FROM expense_shares WHERE expense_id = %s", (masraf_id,))
    for uye_id, pay in paylar.items():
        db.execute(
            "INSERT INTO expense_shares (expense_id, member_id, share_try) VALUES (%s, %s, %s)",
            (masraf_id, uye_id, pay),
        )
    return masraf_id


def _masrafi_getir_kontrol(db, trip_id: int, masraf_id: int, trip, user_id: int):
    masraf = db.execute(
        "SELECT id, created_by FROM expenses WHERE id = %s AND trip_id = %s",
        (masraf_id, trip_id),
    ).fetchone()
    if not masraf:
        raise HTTPException(404, "Masraf bulunamadı.")
    if trip["role"] != "owner" and masraf["created_by"] != user_id:
        raise HTTPException(403, "Bu masrafı sadece ekleyen kişi ya da seyahat sahibi değiştirebilir.")
    return masraf


def ozet(db, trip_id: int, trip, user_id: int) -> dict:
    """Ekranın ihtiyaç duyduğu her şey tek cevapta."""
    uyeler = _uyeler(db, trip_id)
    adlar = {u["id"]: u["name"] for u in uyeler}
    masraflar = db.execute(
        """
        SELECT id, paid_by_member_id, description, category, amount, currency,
               exchange_rate, amount_try, expense_date, created_by, created_at
        FROM expenses WHERE trip_id = %s
        ORDER BY expense_date DESC NULLS LAST, id DESC
        """,
        (trip_id,),
    ).fetchall()
    paylar = db.execute(
        """
        SELECT s.expense_id, s.member_id, s.share_try
        FROM expense_shares s JOIN expenses e ON e.id = s.expense_id
        WHERE e.trip_id = %s ORDER BY s.expense_id, s.member_id
        """,
        (trip_id,),
    ).fetchall()
    odemeler = db.execute(
        """
        SELECT id, debtor_member_id, creditor_member_id, amount_try, paid_at, created_by
        FROM settlements WHERE trip_id = %s ORDER BY paid_at DESC, id DESC
        """,
        (trip_id,),
    ).fetchall()

    masraf_paylari: dict[int, list] = {}
    for p in paylar:
        masraf_paylari.setdefault(p["expense_id"], []).append(
            {"member_id": p["member_id"], "name": adlar.get(p["member_id"]), "share_try": _f(p["share_try"])}
        )

    b = mh.bakiyeler(
        [u["id"] for u in uyeler],
        [{"paid_by_member_id": m["paid_by_member_id"], "amount_try": _f(m["amount_try"])} for m in masraflar],
        [{"member_id": p["member_id"], "share_try": _f(p["share_try"])} for p in paylar],
        [{k: _f(o[k]) for k in ("debtor_member_id", "creditor_member_id", "amount_try")} for o in odemeler],
    )
    transferler = mh.borclari_sadelestir({uid: x["net"] for uid, x in b.items()})
    toplam = mh.tl(sum(mh.kurus(_f(m["amount_try"])) for m in masraflar))
    misafir_olmayan = sum(1 for u in uyeler if not u["is_guest"])

    uyari = None
    if trip["people_count"] and len(uyeler) != trip["people_count"]:
        uyari = (f"Seyahat {trip['people_count']} kişilik ama listede {len(uyeler)} kişi var. "
                 "Masraf bölüşümü için herkesi ekle (hesabı olmayanları misafir olarak).")

    def duzenlenebilir(m):
        return trip["role"] == "owner" or m["created_by"] == user_id

    return {
        "trip_id": trip_id,
        "my_member_id": trip["my_member_id"],
        "my_role": trip["role"],
        "people_count": trip["people_count"],
        "registered_members": misafir_olmayan,
        "warning": uyari,
        "categories": KATEGORILER,
        "members": uyeler,
        "expenses": [
            {
                "id": m["id"],
                "description": m["description"],
                "category": m["category"],
                "amount": _f(m["amount"]),
                "currency": m["currency"].strip(),
                "exchange_rate": _f(m["exchange_rate"]),
                "amount_try": _f(m["amount_try"]),
                "expense_date": m["expense_date"].isoformat() if m["expense_date"] else None,
                "paid_by_member_id": m["paid_by_member_id"],
                "paid_by_name": adlar.get(m["paid_by_member_id"]),
                "shares": masraf_paylari.get(m["id"], []),
                "can_edit": duzenlenebilir(m),
            }
            for m in masraflar
        ],
        "total_try": toplam,
        "balances": [
            {"member_id": u["id"], "name": u["name"], **b.get(u["id"], {"paid": 0, "owed": 0, "net": 0})}
            for u in uyeler
        ],
        "transfers": [
            t | {"from_name": adlar.get(t["from_member_id"]), "to_name": adlar.get(t["to_member_id"])}
            for t in transferler
        ],
        "settlements": [
            {
                "id": o["id"],
                "debtor_member_id": o["debtor_member_id"],
                "debtor_name": adlar.get(o["debtor_member_id"]),
                "creditor_member_id": o["creditor_member_id"],
                "creditor_name": adlar.get(o["creditor_member_id"]),
                "amount_try": _f(o["amount_try"]),
                "paid_at": o["paid_at"].isoformat(),
                "can_undo": trip["role"] == "owner" or o["created_by"] == user_id,
            }
            for o in odemeler
        ],
    }


# ----------------------------------------------------------------- uç noktalar

def _kullanici(voyage_session):
    payload, _ = _main().current_user(voyage_session)
    return int(payload["sub"])


@router.get("/trips/{trip_id}/expenses")
def masraflari_getir(trip_id: int = Path(gt=0), voyage_session: str | None = Cookie(default=None)):
    ben = _kullanici(voyage_session)
    with _main().conn() as db:
        trip = _seyahat(db, trip_id, ben)
        return ozet(db, trip_id, trip, ben)


@router.post("/trips/{trip_id}/expenses", status_code=201)
def masraf_ekle(data: MasrafGirdisi, trip_id: int = Path(gt=0),
                voyage_session: str | None = Cookie(default=None)):
    ben = _kullanici(voyage_session)
    with _main().conn() as db:
        trip = _seyahat(db, trip_id, ben)
        masraf_id = _masraf_yaz(db, trip_id, ben, data)
        sonuc = ozet(db, trip_id, trip, ben)
    return sonuc | {"created_id": masraf_id}


@router.put("/trips/{trip_id}/expenses/{masraf_id}")
def masraf_duzenle(data: MasrafGirdisi, trip_id: int = Path(gt=0), masraf_id: int = Path(gt=0),
                   voyage_session: str | None = Cookie(default=None)):
    ben = _kullanici(voyage_session)
    with _main().conn() as db:
        trip = _seyahat(db, trip_id, ben)
        _masrafi_getir_kontrol(db, trip_id, masraf_id, trip, ben)
        _masraf_yaz(db, trip_id, ben, data, masraf_id)
        return ozet(db, trip_id, trip, ben)


@router.delete("/trips/{trip_id}/expenses/{masraf_id}")
def masraf_sil(trip_id: int = Path(gt=0), masraf_id: int = Path(gt=0),
               voyage_session: str | None = Cookie(default=None)):
    ben = _kullanici(voyage_session)
    with _main().conn() as db:
        trip = _seyahat(db, trip_id, ben)
        _masrafi_getir_kontrol(db, trip_id, masraf_id, trip, ben)
        db.execute("DELETE FROM expenses WHERE id = %s AND trip_id = %s", (masraf_id, trip_id))
        return ozet(db, trip_id, trip, ben)


@router.post("/trips/{trip_id}/guests", status_code=201)
def misafir_ekle(data: MisafirGirdisi, trip_id: int = Path(gt=0),
                 voyage_session: str | None = Cookie(default=None)):
    ben = _kullanici(voyage_session)
    with _main().conn() as db:
        trip = _seyahat(db, trip_id, ben)
        uyeler = _uyeler(db, trip_id)
        if len(uyeler) >= 30:
            raise HTTPException(422, "Bir seyahatte en fazla 30 kişi olabilir.")
        if any(u["name"].casefold() == data.display_name.casefold() for u in uyeler):
            raise HTTPException(409, "Bu adla biri zaten listede; ayırt etmek için farklı bir ad yaz.")
        db.execute(
            """INSERT INTO trip_members (trip_id, user_id, role, display_name)
               VALUES (%s, NULL, 'guest', %s)""",
            (trip_id, data.display_name),
        )
        return ozet(db, trip_id, trip, ben)


@router.delete("/trips/{trip_id}/guests/{uye_id}")
def misafir_cikar(trip_id: int = Path(gt=0), uye_id: int = Path(gt=0),
                  voyage_session: str | None = Cookie(default=None)):
    ben = _kullanici(voyage_session)
    with _main().conn() as db:
        trip = _seyahat(db, trip_id, ben)
        uye = db.execute(
            "SELECT id, user_id FROM trip_members WHERE id = %s AND trip_id = %s", (uye_id, trip_id)
        ).fetchone()
        if not uye:
            raise HTTPException(404, "Bu kişi seyahatte değil.")
        if uye["user_id"] is not None:
            raise HTTPException(422, "Hesabı olan üyeler Katılımcılar bölümünden çıkarılır.")
        if uye_kullaniliyor(db, uye_id):
            raise HTTPException(409, "Bu kişinin masrafı ya da ödemesi var; önce onları sil.")
        db.execute("DELETE FROM trip_members WHERE id = %s", (uye_id,))
        return ozet(db, trip_id, trip, ben)


def uye_kullaniliyor(db, uye_id: int) -> bool:
    """Üyenin adı bir masrafta, payda ya da ödemede geçiyor mu?
    (A'nın üye çıkarma uç noktası da bunu kullanır.)"""
    return db.execute(
        """
        SELECT EXISTS (SELECT 1 FROM expenses WHERE paid_by_member_id = %s)
            OR EXISTS (SELECT 1 FROM expense_shares WHERE member_id = %s)
            OR EXISTS (SELECT 1 FROM settlements
                       WHERE debtor_member_id = %s OR creditor_member_id = %s) AS var
        """,
        (uye_id, uye_id, uye_id, uye_id),
    ).fetchone()["var"]


@router.post("/trips/{trip_id}/settlements", status_code=201)
def odendi_isaretle(data: OdemeGirdisi, trip_id: int = Path(gt=0),
                    voyage_session: str | None = Cookie(default=None)):
    ben = _kullanici(voyage_session)
    with _main().conn() as db:
        trip = _seyahat(db, trip_id, ben)
        gecerli = {u["id"] for u in _uyeler(db, trip_id)}
        _uyeleri_dogrula([data.debtor_member_id, data.creditor_member_id], gecerli)
        db.execute(
            """INSERT INTO settlements (trip_id, debtor_member_id, creditor_member_id, amount_try, created_by)
               VALUES (%s, %s, %s, %s, %s)""",
            (trip_id, data.debtor_member_id, data.creditor_member_id,
             mh.tl(mh.kurus(data.amount_try)), ben),
        )
        return ozet(db, trip_id, trip, ben)


@router.delete("/trips/{trip_id}/settlements/{odeme_id}")
def odemeyi_geri_al(trip_id: int = Path(gt=0), odeme_id: int = Path(gt=0),
                    voyage_session: str | None = Cookie(default=None)):
    ben = _kullanici(voyage_session)
    with _main().conn() as db:
        trip = _seyahat(db, trip_id, ben)
        odeme = db.execute(
            "SELECT id, created_by FROM settlements WHERE id = %s AND trip_id = %s", (odeme_id, trip_id)
        ).fetchone()
        if not odeme:
            raise HTTPException(404, "Ödeme bulunamadı.")
        if trip["role"] != "owner" and odeme["created_by"] != ben:
            raise HTTPException(403, "Bu ödemeyi sadece işaretleyen kişi ya da seyahat sahibi geri alabilir.")
        db.execute("DELETE FROM settlements WHERE id = %s", (odeme_id,))
        return ozet(db, trip_id, trip, ben)
