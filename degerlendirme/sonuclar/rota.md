# Rota algoritması değerlendirmesi

Veri: `backend/veri/yerler_tam.csv`, en az 3 yeri olan 86 şehir, toplam 909 yer (kalıcı kapalı yerler hariç). Mesafeler kuş uçuşu (Haversine).

## 1. Şehirdeki bütün yerlerin tek turu

| Yöntem | Toplam mesafe (86 şehir) | Bir öncekine göre kısalma (şehir ortalaması) |
|---|---|---|
| Sırasız (veritabanı sırası) | 3,394 km | - |
| Nearest Neighbor | 1,893 km | %37 |
| Nearest Neighbor + 2-opt | 1,807 km | %5.1 |

2-opt, 86 şehirden 62 tanesinde NN rotasını kısalttı, hiçbirinde uzatmadı. Şehir başına süre: ortalama 8 ms, en fazla 319 ms.

## 2. En kısa yolla karşılaştırma (en fazla 9 yerli 44 şehir)

Bütün sıralamalar denenerek aynı başlangıç noktasından en kısa yol bulundu.

| Yöntem | En kısa yoldan ortalama sapma | En kötü sapma | En kısa yolu bulduğu şehir |
|---|---|---|---|
| Nearest Neighbor | %5.8 | %27.8 | 17/44 |
| Nearest Neighbor + 2-opt | %1.5 | %27.2 | 36/44 |

## 3. Uygulamanın planı (3 gün x günde 6 saat)

- Planlara giren yer: 751; süreye sığmayan: 158.
- Günlere bölündükten sonra gün içi sıra: sadece NN 770 km, NN + 2-opt 768 km (%0.2 daha kısa).
- Şehir başına ortalama tahmini yol süresi: 86 dk (3 gün toplam).

## En çok yeri olan 10 şehir

| Şehir | Yer | Sırasız | NN | NN + 2-opt | 2-opt kazancı |
|---|---|---|---|---|---|
| Berlin | 30 | 125.3 km | 48.4 km | 43.6 km | %10.1 |
| Amsterdam | 30 | 65.8 km | 39.5 km | 29.2 km | %26.0 |
| Viyana | 30 | 54.0 km | 24.4 km | 23.6 km | %3.2 |
| İstanbul | 29 | 83.5 km | 33.2 km | 32.6 km | %1.7 |
| Paris | 29 | 72.0 km | 26.1 km | 25.2 km | %3.3 |
| Roma | 14 | 18.8 km | 13.7 km | 11.0 km | %19.4 |
| Lizbon | 14 | 42.1 km | 19.2 km | 19.2 km | %0.0 |
| Barselona | 14 | 67.5 km | 55.9 km | 54.7 km | %2.2 |
| Brüksel | 13 | 82.3 km | 45.1 km | 43.2 km | %4.2 |
| Kahire | 13 | 43.5 km | 26.2 km | 20.6 km | %21.6 |

Şehir şehir ayrıntı: `rota.csv`.
