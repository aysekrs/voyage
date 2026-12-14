# AI bilgi çıkarma değerlendirmesi (kural tabanlı)

> **Not (Nazlıcan, 9. hafta):** Bu 50 cümle kural düzeltmeleri yapılırken kullanıldı (geliştirme seti).
> İlk ölçüm %98 alan doğruluğu, 40/50 tam doğru cümleydi; düzeltmelerden sonra bu tablo çıktı.
> Bu yüzden bu sonuç iyimserdir; genelleme başarısı için `ai_kural_yeni.md`'deki ayrı test setine bakın.

Test seti: 50 cümle (degerlendirme/ai_test_seti.py), bugünün tarihi 2026-12-13 kabul edildi.
Kaynak dağılımı: {'kural': 50}. Ortalama süre: 18.4 ms/cümle.

## Alan bazında sonuç

| Alan | Doğru | Boş ve doğru | Eksik | Yanlış | Fazladan | Doğruluk | Kesinlik | Duyarlılık |
|---|---|---|---|---|---|---|---|---|
| Kalkış şehri | 31 | 19 | 0 | 0 | 0 | %100 | %100 | %100 |
| Havalimanı kodu | 32 | 18 | 0 | 0 | 0 | %100 | %100 | %100 |
| Varış şehri | 36 | 14 | 0 | 0 | 0 | %100 | %100 | %100 |
| Kişi sayısı | 33 | 17 | 0 | 0 | 0 | %100 | %100 | %100 |
| Bütçe | 27 | 23 | 0 | 0 | 0 | %100 | %100 | %100 |
| Başlangıç tarihi | 21 | 27 | 0 | 0 | 0 | %100 | %100 | %100 |
| Bitiş tarihi | 21 | 27 | 0 | 0 | 0 | %100 | %100 | %100 |
| Baskın ilgi alanı | 25 | 25 | 0 | 0 | 0 | %100 | %100 | %100 |
| İstenmeyen ilgi alanı | 5 | 0 | 0 | 0 | 0 | %100 | %100 | %100 |

**Genel alan doğruluğu:** %100 (401/401 alan).  
**Bütün alanları doğru olan cümle:** 50/50 (%100).

Tanımlar: *Doğru* = beklenen değer bulundu; *Boş ve doğru* = cümlede bilgi yoktu, sistem de doldurmadı;
*Eksik* = bilgi vardı, bulunamadı; *Yanlış* = farklı değer bulundu; *Fazladan* = cümlede olmayan bir değer
dolduruldu. Kesinlik = doğru / (doğru + yanlış + fazladan); duyarlılık = doğru / (doğru + eksik + yanlış).

## Cümle grubuna göre

| Grup | Cümle | Tamamen doğru cümle | Ortalama alan doğruluğu |
|---|---|---|---|
| Tam ve düzgün cümle | 10 | 10 (%100) | %100 |
| Eksik bilgili cümle | 10 | 10 (%100) | %100 |
| Farklı sayı/tarih yazımı | 10 | 10 (%100) | %100 |
| İlgi alanı ve olumsuz ifade | 8 | 8 (%100) | %100 |
| Günlük dil, küçük harf, yazım hatası | 12 | 12 (%100) | %100 |

## Hatalı cümleler

