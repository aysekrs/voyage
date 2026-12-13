# AI bilgi çıkarma değerlendirmesi (kural tabanlı)

Test seti: 50 cümle (degerlendirme/ai_test_seti.py), bugünün tarihi 2026-12-13 kabul edildi.
Kaynak dağılımı: {'kural': 50}. Ortalama süre: 0.8 ms/cümle.

## Alan bazında sonuç

| Alan | Doğru | Boş ve doğru | Eksik | Yanlış | Fazladan | Doğruluk | Kesinlik | Duyarlılık |
|---|---|---|---|---|---|---|---|---|
| Kalkış şehri | 31 | 19 | 0 | 0 | 0 | %100 | %100 | %100 |
| Havalimanı kodu | 32 | 18 | 0 | 0 | 0 | %100 | %100 | %100 |
| Varış şehri | 33 | 14 | 3 | 0 | 0 | %94 | %100 | %92 |
| Kişi sayısı | 31 | 17 | 2 | 0 | 0 | %96 | %100 | %94 |
| Bütçe | 27 | 23 | 0 | 0 | 0 | %100 | %100 | %100 |
| Başlangıç tarihi | 21 | 27 | 0 | 0 | 0 | %100 | %100 | %100 |
| Bitiş tarihi | 21 | 27 | 0 | 0 | 0 | %100 | %100 | %100 |
| Baskın ilgi alanı | 23 | 24 | 2 | 0 | 1 | %94 | %96 | %92 |
| İstenmeyen ilgi alanı | 3 | 0 | 0 | 2 | 0 | %60 | %60 | %60 |

**Genel alan doğruluğu:** %98 (391/401 alan).  
**Bütün alanları doğru olan cümle:** 40/50 (%80).

Tanımlar: *Doğru* = beklenen değer bulundu; *Boş ve doğru* = cümlede bilgi yoktu, sistem de doldurmadı;
*Eksik* = bilgi vardı, bulunamadı; *Yanlış* = farklı değer bulundu; *Fazladan* = cümlede olmayan bir değer
dolduruldu. Kesinlik = doğru / (doğru + yanlış + fazladan); duyarlılık = doğru / (doğru + eksik + yanlış).

## Cümle grubuna göre

| Grup | Cümle | Tamamen doğru cümle | Ortalama alan doğruluğu |
|---|---|---|---|
| Tam ve düzgün cümle | 10 | 10 (%100) | %100 |
| Eksik bilgili cümle | 10 | 10 (%100) | %100 |
| Farklı sayı/tarih yazımı | 10 | 9 (%90) | %99 |
| İlgi alanı ve olumsuz ifade | 8 | 6 (%75) | %97 |
| Günlük dil, küçük harf, yazım hatası | 12 | 5 (%42) | %92 |

## Hatalı cümleler

26. "İzmir'den Porto'ya 3 kişi, bütçe: 65.000, tarih 18-21 Nisan." → Baskın ilgi alanı: fazla (beklenen [], bulunan {'nature': 20, 'food': 15, 'history': 50, 'nightlife': 15})
34. "Deniz, plaj ve güneş istiyoruz, müze gezmek istemiyoruz." → İstenmeyen ilgi alanı: yanlis (beklenen history_weight, bulunan {'nature': 55, 'food': 10, 'history': 25, 'nightlife': 10})
36. "Barlar, kulüpler ve konserler olsun, doğa umrumda değil." → İstenmeyen ilgi alanı: yanlis (beklenen nature_weight, bulunan {'nature': 20, 'food': 10, 'history': 5, 'nightlife': 65})
40. "ankaradan romaya 3 kisi gidecegiz butce 90 bin" → Kişi sayısı: eksik (beklenen 3, bulunan -)
41. "tek başıma paris" → Varış şehri: eksik (beklenen Paris, bulunan -)
43. "Arkadaşlarla 4 kişi İstanbul'dan Barcelona'ya, gece hayatı şart!" → Varış şehri: eksik (beklenen Barselona, bulunan -)
45. "Merhaba! Haziranın başında İzmir'den Lizbon'a gitmeyi düşünüyorum, yanımda annem de olacak." → Kişi sayısı: eksik (beklenen 2, bulunan -)
48. "SAW'dan kalkıp Napoliye gidelim 3 kişi pizza yiyelim" → Baskın ilgi alanı: eksik (beklenen ['food_weight'], bulunan {'nature': None, 'food': None, 'history': None, 'nightlife': None})
49. "selam, 2 kişi berlin, 15 şubattan 18 şubata kadar" → Varış şehri: eksik (beklenen Berlin, bulunan -)
50. "Kahire Gize piramitleri görmek istiyorum, İstanbul'dan, 45 bin TL" → Baskın ilgi alanı: eksik (beklenen ['history_weight'], bulunan {'nature': None, 'food': None, 'history': None, 'nightlife': None})
