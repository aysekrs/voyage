"""AI bilgi çıkarma için ikinci, BAĞIMSIZ test seti (30 cümle).

İlk 50 cümlelik setteki hatalar düzeltilirken o cümlelere bakıldı; o setteki sonuç
artık iyimser bir ölçümdür. Bu set kural düzeltmeleri bittikten sonra yazıldı ve
sonucuna göre kurallarda hiçbir değişiklik yapılmadı (ayrı tutulan "test" seti).
Rapordaki genelleme başarısı için bu setin sonucu kullanılmalıdır.

Biçim ve kurallar ai_test_seti.py ile aynıdır.
"""
from datetime import date

BUGUN = date(2026, 12, 13)

D = "nature_weight"
Y = "food_weight"
T = "history_weight"
G = "nightlife_weight"

TEST_SETI = [
    # ---------------------------------------------------------------- tam ve düzgün
    {"grup": "tam", "metin": "Trabzon'dan Münih'e 2 kişi gideceğiz, 4-8 Haziran, bütçemiz 85 bin TL. Bira ve yemek kültürünü merak ediyoruz.",
     "beklenen": {"origin_city": "Trabzon", "origin_airport_code": "TZX", "destination": "Münih", "people_count": 2,
                  "budget_try": 85000, "start_date": "2027-06-04", "end_date": "2027-06-08", "ilgi": [Y]}},
    {"grup": "tam", "metin": "Gaziantep'ten Lizbon'a 3 kişilik bir tatil planlıyoruz; 12-17 Eylül, toplam 110.000 TL, sahil ve doğa yürüyüşü istiyoruz.",
     "beklenen": {"origin_city": "Gaziantep", "origin_airport_code": "GZT", "destination": "Lizbon", "people_count": 3,
                  "budget_try": 110000, "start_date": "2027-09-12", "end_date": "2027-09-17", "ilgi": [D]}},
    {"grup": "tam", "metin": "Eşimle Ankara'dan Floransa'ya gitmek istiyoruz, 20 Nisan'dan 25 Nisan'a kadar, bütçe 95 bin lira, sanat ve mimari bizim için önemli.",
     "beklenen": {"origin_city": "Ankara", "origin_airport_code": "ESB", "destination": "Floransa", "people_count": 2,
                  "budget_try": 95000, "start_date": "2027-04-20", "end_date": "2027-04-25", "ilgi": [T]}},
    {"grup": "tam", "metin": "İstanbul'dan Kahire'ye 5 kişi, 2-6 Mart, 150 bin TL bütçe; antik yerler ve müzeler öncelikli.",
     "beklenen": {"origin_city": "İstanbul", "origin_airport_code": "IST", "destination": "Kahire", "people_count": 5,
                  "budget_try": 150000, "start_date": "2027-03-02", "end_date": "2027-03-06", "ilgi": [T]}},
    {"grup": "tam", "metin": "Antalya'dan Madrid'e 2 kişi 10-13 Ekim tarihlerinde gidiyoruz, bütçe 70 bin TL, gece hayatı ve tapas barları olsun.",
     "beklenen": {"origin_city": "Antalya", "origin_airport_code": "AYT", "destination": "Madrid", "people_count": 2,
                  "budget_try": 70000, "start_date": "2027-10-10", "end_date": "2027-10-13", "ilgi": [G]}},
    {"grup": "tam", "metin": "Bursa'dan Zürih'e 4 kişi kayak tatili, 5-10 Ocak, bütçe 200 bin TL.",
     "beklenen": {"origin_city": "Bursa", "origin_airport_code": "YEI", "destination": "Zürih", "people_count": 4,
                  "budget_try": 200000, "start_date": "2027-01-05", "end_date": "2027-01-10", "ilgi": [D]}},

    # ---------------------------------------------------------------- eksik bilgili
    {"grup": "eksik", "metin": "Viyana'ya gitmek istiyorum.",
     "beklenen": {"destination": "Viyana", "ilgi": []}},
    {"grup": "eksik", "metin": "Bütçem 40 bin TL, nereye gidebilirim?",
     "beklenen": {"budget_try": 40000, "ilgi": []}},
    {"grup": "eksik", "metin": "İzmir'den 2 kişi yurt dışına çıkmak istiyoruz, doğası güzel bir yer olsun.",
     "beklenen": {"origin_city": "İzmir", "origin_airport_code": "ADB", "people_count": 2, "ilgi": [D]}},
    {"grup": "eksik", "metin": "7-11 Temmuz arasında boşum, bir yerlere gitmek istiyorum.",
     "beklenen": {"start_date": "2027-07-07", "end_date": "2027-07-11", "ilgi": []}},
    {"grup": "eksik", "metin": "Hamburg'a 3 kişi gideceğiz.",
     "beklenen": {"destination": "Hamburg", "people_count": 3, "ilgi": []}},
    {"grup": "eksik", "metin": "Yemek turu yapabileceğim bir şehir öner, Ankara'dan çıkacağım.",
     "beklenen": {"origin_city": "Ankara", "origin_airport_code": "ESB", "ilgi": [Y]}},

    # ---------------------------------------------------------------- farklı sayı / tarih yazımı
    {"grup": "bicim", "metin": "İstanbul'dan Napoli'ye iki kişi, 14.05.2027 - 19.05.2027, bütçe 75.000 TL.",
     "beklenen": {"origin_city": "İstanbul", "origin_airport_code": "IST", "destination": "Napoli", "people_count": 2,
                  "budget_try": 75000, "start_date": "2027-05-14", "end_date": "2027-05-19", "ilgi": []}},
    {"grup": "bicim", "metin": "Altı kişilik ekibimizle Ankara'dan Berlin'e gidiyoruz, 180k TL ayırdık.",
     "beklenen": {"origin_city": "Ankara", "origin_airport_code": "ESB", "destination": "Berlin", "people_count": 6,
                  "budget_try": 180000, "ilgi": []}},
    {"grup": "bicim", "metin": "İzmir'den Prag değil de Budapeşte değil, Viyana'ya gidelim: 3 Şubat'ta 4 gece, 2 kişi.",
     "beklenen": {"origin_city": "İzmir", "origin_airport_code": "ADB", "destination": "Viyana", "people_count": 2,
                  "start_date": "2027-02-03", "end_date": "2027-02-07", "ilgi": []}},
    {"grup": "bicim", "metin": "Bütçe 1.250.000 TL, 8 kişi, Antalya'dan Venedik'e 22-26 Ağustos.",
     "beklenen": {"origin_city": "Antalya", "origin_airport_code": "AYT", "destination": "Venedik", "people_count": 8,
                  "budget_try": 1250000, "start_date": "2027-08-22", "end_date": "2027-08-26", "ilgi": []}},
    {"grup": "bicim", "metin": "28 Aralık'tan 2 Ocak'a kadar İstanbul'dan Amsterdam'a 2 kişi, yılbaşı eğlencesi için.",
     "beklenen": {"origin_city": "İstanbul", "origin_airport_code": "IST", "destination": "Amsterdam", "people_count": 2,
                  "start_date": "2026-12-28", "end_date": "2027-01-02", "ilgi": [G]}},
    {"grup": "bicim", "metin": "Kayseri'den Roma'ya 3 kişi, 35 bin TL kişi başı değil toplam, 9-12 Kasım.",
     "beklenen": {"origin_city": "Kayseri", "origin_airport_code": "ASR", "destination": "Roma", "people_count": 3,
                  "budget_try": 35000, "start_date": "2027-11-09", "end_date": "2027-11-12", "ilgi": []}},

    # ---------------------------------------------------------------- ilgi alanı ve olumsuz ifade
    {"grup": "ilgi", "metin": "Kalabalık barlardan hoşlanmıyoruz, sakin bir göl kenarı ve yürüyüş rotaları istiyoruz.",
     "beklenen": {"ilgi": [D], "ilgi_istemez": G}},
    {"grup": "ilgi", "metin": "Doğa yürüyüşü bize göre değil; katedraller, saraylar ve müzeler görmek istiyoruz.",
     "beklenen": {"ilgi": [T], "ilgi_istemez": D}},
    {"grup": "ilgi", "metin": "Sokak lezzetleri ve yerel pazarlar en büyük önceliğimiz.",
     "beklenen": {"ilgi": [Y]}},
    {"grup": "ilgi", "metin": "Konser ve festival takvimi olan bir şehir arıyorum, müzeler ilgimi çekmiyor.",
     "beklenen": {"ilgi": [G], "ilgi_istemez": T}},
    {"grup": "ilgi", "metin": "Tarihi yerleri severim ama en çok iyi yemek yemek istiyorum.",
     "beklenen": {"ilgi": [Y, T]}},
    {"grup": "ilgi", "metin": "Antik kentler ve kaleler gezelim, gece dışarı çıkmayacağız.",
     "beklenen": {"ilgi": [T], "ilgi_istemez": G}},

    # ---------------------------------------------------------------- günlük dil, küçük harf, yazım hatası
    {"grup": "gunluk", "metin": "izmirden lizbona 2 kisi gitcez mayısta, butce 80 bin",
     "yoksay": ["start_date", "end_date"],
     "beklenen": {"origin_city": "İzmir", "origin_airport_code": "ADB", "destination": "Lizbon", "people_count": 2,
                  "budget_try": 80000, "ilgi": []}},
    {"grup": "gunluk", "metin": "kankalarla amsterdam'a gidelim mi 4 kişiyiz",
     "beklenen": {"destination": "Amsterdam", "people_count": 4, "ilgi": []}},
    {"grup": "gunluk", "metin": "Rome trip yapmak istiyorum, Ankara çıkışlı, 50k",
     "beklenen": {"origin_city": "Ankara", "origin_airport_code": "ESB", "destination": "Roma", "budget_try": 50000, "ilgi": []}},
    {"grup": "gunluk", "metin": "babamla birlikte münihe gidecegiz, 2-5 nisan",
     "beklenen": {"destination": "Münih", "people_count": 2, "start_date": "2027-04-02", "end_date": "2027-04-05", "ilgi": []}},
    {"grup": "gunluk", "metin": "yaz tatili için deniz kenarı bi yer, 3 kişiyiz, antalyadan çıkarız",
     "beklenen": {"origin_city": "Antalya", "origin_airport_code": "AYT", "people_count": 3, "ilgi": [D]}},
    {"grup": "gunluk", "metin": "PARİS'E GİTMEK İSTİYORUZ 2 KİŞİ 60 BİN TL",
     "beklenen": {"destination": "Paris", "people_count": 2, "budget_try": 60000, "ilgi": []}},
]

assert len(TEST_SETI) == 30, len(TEST_SETI)
