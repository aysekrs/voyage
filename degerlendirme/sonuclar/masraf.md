# Ortak masraf değerlendirmesi

Sabit tohumla (2026) üretilen 1000 rastgele seyahat: 2-8 kişi, 3-15 masraf, masrafların %30'u özel bölüşümlü. İki senaryo: kuruşlu rastgele tutarlar ve 50 TL'nin katı yuvarlak tutarlar.

| Ölçüm | Kuruşlu tutarlar | Yuvarlak tutarlar |
|---|---|---|
| Payları toplamı tutara eşit olmayan masraf | 0 | 0 |
| Bakiyeleri toplamı sıfır olmayan seyahat | 0 | 0 |
| Ödeme sayısı (kişi - 1) sınırını aşan seyahat | 0 | 0 |
| Masraf masraf ödense ortalama ödeme sayısı | 20.8 | 21.1 |
| Sadeleştirmeden sonra ortalama ödeme sayısı | 3.95 | 3.90 |
| Gerçek en az ödeme sayısı (tam çözüm), ortalama | 3.95 | 3.90 |
| Sadeleştirmenin gerçek en azı bulduğu seyahat | 1000/1000 (%100.0) | 1000/1000 (%100.0) |
| Bulamadığında fazladan ödeme (ortalama / en fazla) | - | - |

Sadeleştirme ödeme sayısını ortalama %81 (kuruşlu) ve %82 (yuvarlak) azaltıyor; hiçbir seyahatte kuruş kaybolmuyor.

**Sınır:** Kullanılan açgözlü yöntem (en büyük borçluyu en büyük alacaklıyla eşleştirme) her zaman en fazla (kişi - 1) ödeme üretir ama her zaman gerçek en azı bulmaz. Örnek: bakiyeler -6, -6, +1, +1, +5, +5 TL iken 5 ödeme üretir; gerçek en az 4 ödemedir, çünkü grup iki ayrı (-6, +1, +5) üçlüsüne ayrılıp her biri kendi içinde 2 ödemeyle kapanır. Gerçek en azı bulmak bakiyeleri sıfır toplamlı gruplara ayırmayı gerektirir; bu problem kişi sayısıyla üstel büyür (NP-zor). Seyahat grupları küçük ve yanılma nadir olduğu için açgözlü yöntem yeterli kabul edildi.

Birim testler: `backend/tests/test_masraf.py` (bölme, bakiye, sadeleştirme; rastgele tutar ve kişi sayısıyla özellik testi) ve `backend/tests/test_masraf_api.py` (API üzerinden 9 senaryo).
