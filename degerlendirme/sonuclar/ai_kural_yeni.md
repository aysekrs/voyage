# AI bilgi çıkarma değerlendirmesi (kural tabanlı)

> **Not (Nazlıcan, 9. hafta):** Bu 30 cümle kural düzeltmeleri bittikten sonra yazıldı ve sonucuna göre
> kurallarda değişiklik yapılmadı (ayrı tutulan test seti). Rapordaki genelleme başarısı bu tablodur.
> Tek istisna: 15. cümledeki hata ("4 gece" gece hayatı sanılıyor) gerçek bir hata olduğu için bu ölçümden
> sonra düzeltildi; tablo düzeltmeden önceki ölçümdür. Kalan 3 hata, kural listesinde olmayan olumsuzluk
> kalıplarıdır ("hoşlanmıyoruz", "bize göre değil", "dışarı çıkmayacağız"): kural tabanlı yaklaşımın sınırı.

Test seti: 30 cümle (degerlendirme/ai_test_seti_yeni.py), bugünün tarihi 2026-12-13 kabul edildi.
Kaynak dağılımı: {'kural': 30}. Ortalama süre: 21.2 ms/cümle.

## Alan bazında sonuç

| Alan | Doğru | Boş ve doğru | Eksik | Yanlış | Fazladan | Doğruluk | Kesinlik | Duyarlılık |
|---|---|---|---|---|---|---|---|---|
| Kalkış şehri | 17 | 13 | 0 | 0 | 0 | %100 | %100 | %100 |
| Havalimanı kodu | 17 | 13 | 0 | 0 | 0 | %100 | %100 | %100 |
| Varış şehri | 19 | 11 | 0 | 0 | 0 | %100 | %100 | %100 |
| Kişi sayısı | 19 | 11 | 0 | 0 | 0 | %100 | %100 | %100 |
| Bütçe | 14 | 16 | 0 | 0 | 0 | %100 | %100 | %100 |
| Başlangıç tarihi | 13 | 16 | 0 | 0 | 0 | %100 | %100 | %100 |
| Bitiş tarihi | 13 | 16 | 0 | 0 | 0 | %100 | %100 | %100 |
| Baskın ilgi alanı | 16 | 13 | 0 | 0 | 1 | %97 | %94 | %100 |
| İstenmeyen ilgi alanı | 1 | 0 | 0 | 3 | 0 | %25 | %25 | %25 |

**Genel alan doğruluğu:** %98 (238/242 alan).  
**Bütün alanları doğru olan cümle:** 26/30 (%87).

Tanımlar: *Doğru* = beklenen değer bulundu; *Boş ve doğru* = cümlede bilgi yoktu, sistem de doldurmadı;
*Eksik* = bilgi vardı, bulunamadı; *Yanlış* = farklı değer bulundu; *Fazladan* = cümlede olmayan bir değer
dolduruldu. Kesinlik = doğru / (doğru + yanlış + fazladan); duyarlılık = doğru / (doğru + eksik + yanlış).

## Cümle grubuna göre

| Grup | Cümle | Tamamen doğru cümle | Ortalama alan doğruluğu |
|---|---|---|---|
| Tam ve düzgün cümle | 6 | 6 (%100) | %100 |
| Eksik bilgili cümle | 6 | 6 (%100) | %100 |
| Farklı sayı/tarih yazımı | 6 | 5 (%83) | %98 |
| İlgi alanı ve olumsuz ifade | 6 | 3 (%50) | %94 |
| Günlük dil, küçük harf, yazım hatası | 6 | 6 (%100) | %100 |

## Hatalı cümleler

15. "İzmir'den Prag değil de Budapeşte değil, Viyana'ya gidelim: 3 Şubat'ta 4 gece, 2 kişi." → Baskın ilgi alanı: fazla (beklenen [], bulunan {'nature': 20, 'food': 15, 'history': 15, 'nightlife': 50})
19. "Kalabalık barlardan hoşlanmıyoruz, sakin bir göl kenarı ve yürüyüş rotaları istiyoruz." → İstenmeyen ilgi alanı: yanlis (beklenen nightlife_weight, bulunan {'nature': 55, 'food': 10, 'history': 10, 'nightlife': 25})
20. "Doğa yürüyüşü bize göre değil; katedraller, saraylar ve müzeler görmek istiyoruz." → İstenmeyen ilgi alanı: yanlis (beklenen nature_weight, bulunan {'nature': 35, 'food': 5, 'history': 55, 'nightlife': 5})
24. "Antik kentler ve kaleler gezelim, gece dışarı çıkmayacağız." → İstenmeyen ilgi alanı: yanlis (beklenen nightlife_weight, bulunan {'nature': 10, 'food': 10, 'history': 55, 'nightlife': 25})
