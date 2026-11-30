"""Seyahat durumu ve panel hesapları (trip_durumu.py)."""
import os
import sys
import unittest
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import trip_durumu as td  # noqa: E402

BUGUN = date(2026, 12, 10)


def seyahat(id, bas, bit, durum, butce=10000):
    return {"id": id, "start_date": bas, "end_date": bit, "status": durum, "budget_try": butce}


class DurumTesti(unittest.TestCase):
    def test_baslangic(self):
        self.assertEqual(td.baslangic_durumu(False), "taslak")
        self.assertEqual(td.baslangic_durumu(True), "planlandı")

    def test_duzenleme(self):
        self.assertEqual(td.duzenleme_sonrasi_durum("planlandı", False), "taslak")
        self.assertEqual(td.duzenleme_sonrasi_durum("taslak", True), "planlandı")
        self.assertEqual(td.duzenleme_sonrasi_durum("tamamlandı", True), "tamamlandı")

    def test_gorunen_durum(self):
        dun, yarin = date(2026, 12, 9), date(2026, 12, 11)
        self.assertEqual(td.gorunen_durum("planlandı", dun, BUGUN), "tamamlandı")
        self.assertEqual(td.gorunen_durum("planlandı", yarin, BUGUN), "planlandı")
        # bugün biten seyahat henüz tamamlanmadı
        self.assertEqual(td.gorunen_durum("planlandı", BUGUN, BUGUN), "planlandı")
        # şehri hiç seçilmemiş seyahat taslak kalır
        self.assertEqual(td.gorunen_durum("taslak", dun, BUGUN), "taslak")
        # eski kayıtlar ("planning" gibi) taslak sayılır
        self.assertEqual(td.gorunen_durum("planning", yarin, BUGUN), "taslak")

    def test_elle_degistirme(self):
        self.assertIsNone(td.elle_degistirilebilir_mi("tamamlandı", False))
        self.assertIsNone(td.elle_degistirilebilir_mi("planlandı", True))
        self.assertIsNotNone(td.elle_degistirilebilir_mi("planlandı", False))
        self.assertIsNotNone(td.elle_degistirilebilir_mi("iptal", True))


class PanoTesti(unittest.TestCase):
    def setUp(self):
        self.pano = td.panoyu_olustur(
            [
                seyahat(1, date(2026, 12, 20), date(2026, 12, 23), "planlandı", 40000),
                seyahat(2, date(2026, 12, 8), date(2026, 12, 12), "planlandı", 20000),  # devam ediyor
                seyahat(3, date(2027, 1, 5), date(2027, 1, 8), "taslak", 15000),
                seyahat(4, date(2026, 11, 1), date(2026, 11, 4), "planlandı", 30000),  # bitti
                seyahat(5, date(2026, 10, 1), date(2026, 10, 3), "tamamlandı", 25000),
            ],
            BUGUN,
        )

    def test_siniflandirma_ve_siralama(self):
        self.assertEqual([s["id"] for s in self.pano["upcoming"]], [2, 1, 3])
        self.assertEqual([s["id"] for s in self.pano["past"]], [4, 5])
        self.assertEqual(self.pano["next_trip"]["id"], 2)
        self.assertEqual(self.pano["next_trip"]["timing"], "devam")

    def test_gecmis_planlandi_tamamlandi_gorunur(self):
        self.assertEqual(self.pano["past"][0]["status"], "tamamlandı")

    def test_kalan_gun(self):
        bir = next(s for s in self.pano["upcoming"] if s["id"] == 1)
        self.assertEqual(bir["days_left"], 10)

    def test_sayilar(self):
        st = self.pano["stats"]
        self.assertEqual(st["total"], 5)
        self.assertEqual(st["upcoming"], 3)
        self.assertEqual(st["past"], 2)
        self.assertEqual(st["draft"], 1)
        self.assertEqual(st["planned"], 2)
        self.assertEqual(st["completed"], 2)
        # yaklaşanların bütçesi: 40.000 + 20.000 + 15.000
        self.assertEqual(st["upcoming_budget_try"], 75000)

    def test_bos(self):
        bos = td.panoyu_olustur([], BUGUN)
        self.assertIsNone(bos["next_trip"])
        self.assertEqual(bos["stats"]["total"], 0)

    def test_girdi_degismez(self):
        girdi = [seyahat(9, date(2026, 11, 1), date(2026, 11, 2), "planlandı")]
        td.panoyu_olustur(girdi, BUGUN)
        self.assertEqual(girdi[0]["status"], "planlandı")


if __name__ == "__main__":
    unittest.main()
