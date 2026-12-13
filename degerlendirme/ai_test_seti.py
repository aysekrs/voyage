"""AI asistanın cümleden bilgi çıkarma başarısını ölçmek için 50 cümlelik test seti.

9. hafta, rapordaki "Değerlendirme" bölümü için. Kişi B'nin kodunu değiştirmez;
sadece backend/ai_cikarim.py'yi dışarıdan çağırıp sonucu beklenenle karşılaştırır.

Kurallar:
* Bugünün tarihi BUGUN kabul edilir (sonuçlar her gün aynı çıksın diye).
* Bir alan sözlükte yoksa "cümlede bu bilgi yok" demektir; sistem o alanı
  doldurursa yanlış pozitif sayılır.
* "ilgi": cümlede öne çıkarılan ilgi alanları. Sistemin en yüksek ağırlık
  verdiği alan bu listedeyse doğru sayılır. Liste boşsa cümlede ilgi yoktur.
* "ilgi_istemez": kullanıcının istemediğini söylediği alan; sistem ona en
  düşük ağırlığı vermelidir.
* "yoksay": cümlede belirsiz bir bilgi var ("Haziranın başında", "hafta sonu");
  sistemin bu alanı doldurup doldurmaması değerlendirmeye katılmaz.
* "destination" liste olabilir: listedeki şehirlerden herhangi biri doğru sayılır.
* Cümleler 5 gruba ayrıldı (grup alanı); sonuç tablosu gruplara göre de verilir.
"""
from datetime import date

BUGUN = date(2026, 12, 13)

D = "nature_weight"
Y = "food_weight"
T = "history_weight"
G = "nightlife_weight"

TEST_SETI = [
    # ---------------------------------------------------------------- 1. tam ve düzgün cümleler
    {"grup": "tam", "metin": "İzmir'den 15-18 Mart arası 2 kişi Roma'ya gitmek istiyoruz, bütçemiz 60 bin TL, tarih ve yemek önemli.",
     "beklenen": {"origin_city": "İzmir", "origin_airport_code": "ADB", "destination": "Roma", "people_count": 2,
                  "budget_try": 60000, "start_date": "2027-03-15", "end_date": "2027-03-18", "ilgi": [T, Y]}},
    {"grup": "tam", "metin": "Ankara'dan 3 kişi 10-14 Nisan tarihleri arasında Paris'e gideceğiz. Bütçe 90.000 TL, müzeleri çok seviyoruz.",
     "beklenen": {"origin_city": "Ankara", "origin_airport_code": "ESB", "destination": "Paris", "people_count": 3,
                  "budget_try": 90000, "start_date": "2027-04-10", "end_date": "2027-04-14", "ilgi": [T]}},
    {"grup": "tam", "metin": "İstanbul'dan Barselona'ya 4 kişi gidiyoruz, 1-5 Mayıs, bütçemiz 120 bin, gece hayatı ve deniz olsun.",
     "beklenen": {"origin_city": "İstanbul", "origin_airport_code": "IST", "destination": "Barselona", "people_count": 4,
                  "budget_try": 120000, "start_date": "2027-05-01", "end_date": "2027-05-05", "ilgi": [G, D]}},
    {"grup": "tam", "metin": "Antalya'dan Amsterdam'a 20-23 Şubat arası 2 kişilik bir gezi, 70 bin TL bütçe, yemek ve gece hayatı.",
     "beklenen": {"origin_city": "Antalya", "origin_airport_code": "AYT", "destination": "Amsterdam", "people_count": 2,
                  "budget_try": 70000, "start_date": "2027-02-20", "end_date": "2027-02-23", "ilgi": [Y, G]}},
    {"grup": "tam", "metin": "Adana'dan Viyana'ya 5 kişi, 8-12 Haziran arası, bütçemiz 150 bin TL, tarih ve kültür turu istiyoruz.",
     "beklenen": {"origin_city": "Adana", "origin_airport_code": "COV", "destination": "Viyana", "people_count": 5,
                  "budget_try": 150000, "start_date": "2027-06-08", "end_date": "2027-06-12", "ilgi": [T]}},
    {"grup": "tam", "metin": "Trabzon'dan Münih'e 2 kişi gideceğiz, 3-7 Ekim, bütçe 80 bin TL, doğa yürüyüşü ve göller.",
     "beklenen": {"origin_city": "Trabzon", "origin_airport_code": "TZX", "destination": "Münih", "people_count": 2,
                  "budget_try": 80000, "start_date": "2027-10-03", "end_date": "2027-10-07", "ilgi": [D]}},
    {"grup": "tam", "metin": "Gaziantep'ten Lizbon'a 3 kişiyiz, 12-16 Temmuz arası, 100 bin TL, yemek ve sahil.",
     "beklenen": {"origin_city": "Gaziantep", "origin_airport_code": "GZT", "destination": "Lizbon", "people_count": 3,
                  "budget_try": 100000, "start_date": "2027-07-12", "end_date": "2027-07-16", "ilgi": [Y, D]}},
    {"grup": "tam", "metin": "İzmir'den Kahire'ye 2 kişi, 25-29 Ocak arası, bütçemiz 55 bin TL, antik yerleri görmek istiyoruz.",
     "beklenen": {"origin_city": "İzmir", "origin_airport_code": "ADB", "destination": "Kahire", "people_count": 2,
                  "budget_try": 55000, "start_date": "2027-01-25", "end_date": "2027-01-29", "ilgi": [T]}},
    {"grup": "tam", "metin": "Ankara çıkışlı, Zürih'e 2 kişi, 14-18 Ağustos, bütçe 130 bin TL, dağ ve doğa manzarası.",
     "beklenen": {"origin_city": "Ankara", "origin_airport_code": "ESB", "destination": "Zürih", "people_count": 2,
                  "budget_try": 130000, "start_date": "2027-08-14", "end_date": "2027-08-18", "ilgi": [D]}},
    {"grup": "tam", "metin": "İstanbul'dan Berlin'e 3 kişi, 2-6 Mart, 75 bin TL bütçe, gece hayatı ve müzeler.",
     "beklenen": {"origin_city": "İstanbul", "origin_airport_code": "IST", "destination": "Berlin", "people_count": 3,
                  "budget_try": 75000, "start_date": "2027-03-02", "end_date": "2027-03-06", "ilgi": [G, T]}},

    # ---------------------------------------------------------------- 2. eksik bilgili cümleler
    {"grup": "eksik", "metin": "Roma'ya gitmek istiyorum.",
     "beklenen": {"destination": "Roma", "ilgi": []}},
    {"grup": "eksik", "metin": "İzmir'den bir yerlere gitmek istiyoruz, 2 kişiyiz.",
     "beklenen": {"origin_city": "İzmir", "origin_airport_code": "ADB", "people_count": 2, "ilgi": []}},
    {"grup": "eksik", "metin": "Bütçem 40 bin TL, nereye gidebilirim?",
     "beklenen": {"budget_try": 40000, "ilgi": []}},
    {"grup": "eksik", "metin": "10-13 Nisan arası tatil yapmak istiyorum, doğa olsun.",
     "beklenen": {"start_date": "2027-04-10", "end_date": "2027-04-13", "ilgi": [D]}},
    {"grup": "eksik", "metin": "Ankara'dan Paris'e gideceğim.",
     "beklenen": {"origin_city": "Ankara", "origin_airport_code": "ESB", "destination": "Paris", "ilgi": []}},
    {"grup": "eksik", "metin": "4 kişilik bir aile tatili planlıyoruz, yemek kültürü önemli.",
     "beklenen": {"people_count": 4, "ilgi": [Y]}},
    {"grup": "eksik", "metin": "Tarihi bir şehre gitmek istiyorum, bütçe 50 bin.",
     "beklenen": {"budget_try": 50000, "ilgi": [T]}},
    {"grup": "eksik", "metin": "Antalya'dan çıkıp 3 kişi Napoli'ye gitmeyi düşünüyoruz.",
     "beklenen": {"origin_city": "Antalya", "origin_airport_code": "AYT", "destination": "Napoli", "people_count": 3, "ilgi": []}},
    {"grup": "eksik", "metin": "Sevilla'ya 20-24 Mayıs arası gitmek istiyorum.",
     "beklenen": {"destination": "Sevilla", "start_date": "2027-05-20", "end_date": "2027-05-24", "ilgi": []}},
    {"grup": "eksik", "metin": "Gece hayatı güzel bir yer arıyorum.",
     "beklenen": {"ilgi": [G]}},

    # ---------------------------------------------------------------- 3. farklı sayı ve tarih yazımları
    {"grup": "bicim", "metin": "İzmir'den Milano'ya 2 kişi, bütçe 45.000 TL, 5-8 Mart.",
     "beklenen": {"origin_city": "İzmir", "origin_airport_code": "ADB", "destination": "Milano", "people_count": 2,
                  "budget_try": 45000, "start_date": "2027-03-05", "end_date": "2027-03-08", "ilgi": []}},
    {"grup": "bicim", "metin": "Ankara'dan Prag değil Viyana'ya gidelim, iki kişiyiz, 60k bütçe.",
     "beklenen": {"origin_city": "Ankara", "origin_airport_code": "ESB", "destination": "Viyana", "people_count": 2,
                  "budget_try": 60000, "ilgi": []}},
    {"grup": "bicim", "metin": "İstanbul'dan Madrid'e üç kişi gidiyoruz, bütçemiz 85000 TL.",
     "beklenen": {"origin_city": "İstanbul", "origin_airport_code": "IST", "destination": "Madrid", "people_count": 3,
                  "budget_try": 85000, "ilgi": []}},
    {"grup": "bicim", "metin": "Antalya'dan Floransa'ya beş kişi, 70 bin lira, 11-15 Eylül.",
     "beklenen": {"origin_city": "Antalya", "origin_airport_code": "AYT", "destination": "Floransa", "people_count": 5,
                  "budget_try": 70000, "start_date": "2027-09-11", "end_date": "2027-09-15", "ilgi": []}},
    {"grup": "bicim", "metin": "Bodrum'dan Nice'e 2 kişi, 1 Haziran - 4 Haziran, 95 bin TL.",
     "beklenen": {"origin_city": "Bodrum", "origin_airport_code": "BJV", "destination": "Nice", "people_count": 2,
                  "budget_try": 95000, "start_date": "2027-06-01", "end_date": "2027-06-04", "ilgi": []}},
    {"grup": "bicim", "metin": "İzmir'den Porto'ya 3 kişi, bütçe: 65.000, tarih 18-21 Nisan.",
     "beklenen": {"origin_city": "İzmir", "origin_airport_code": "ADB", "destination": "Porto", "people_count": 3,
                  "budget_try": 65000, "start_date": "2027-04-18", "end_date": "2027-04-21", "ilgi": []}},
    {"grup": "bicim", "metin": "Kayseri'den Hamburg'a tek başıma gideceğim, 35 bin TL, 9-12 Kasım.",
     "beklenen": {"origin_city": "Kayseri", "origin_airport_code": "ASR", "destination": "Hamburg", "people_count": 1,
                  "budget_try": 35000, "start_date": "2027-11-09", "end_date": "2027-11-12", "ilgi": []}},
    {"grup": "bicim", "metin": "Trabzon'dan Brüksel'e 2 kişi, 50 bin TL bütçeyle, 22-25 Ocak 2027.",
     "beklenen": {"origin_city": "Trabzon", "origin_airport_code": "TZX", "destination": "Brüksel", "people_count": 2,
                  "budget_try": 50000, "start_date": "2027-01-22", "end_date": "2027-01-25", "ilgi": []}},
    {"grup": "bicim", "metin": "Ankara'dan Salzburg'a 4 kişilik, bütçemiz 140.000 TL, 3-6 Temmuz.",
     "beklenen": {"origin_city": "Ankara", "origin_airport_code": "ESB", "destination": "Salzburg", "people_count": 4,
                  "budget_try": 140000, "start_date": "2027-07-03", "end_date": "2027-07-06", "ilgi": []}},
    {"grup": "bicim", "metin": "İstanbul'dan Venedik'e iki kişi, 30-31 Aralık, 80 bin.",
     "beklenen": {"origin_city": "İstanbul", "origin_airport_code": "IST", "destination": "Venedik", "people_count": 2,
                  "budget_try": 80000, "start_date": "2026-12-30", "end_date": "2026-12-31", "ilgi": []}},

    # ---------------------------------------------------------------- 4. ilgi alanları ve olumsuz ifadeler
    {"grup": "ilgi", "metin": "İzmir'den Atina yerine Roma'ya gidelim, müze sevmiyorum ama yemek çok önemli.",
     "beklenen": {"origin_city": "İzmir", "origin_airport_code": "ADB", "destination": "Roma", "ilgi": [Y], "ilgi_istemez": T}},
    {"grup": "ilgi", "metin": "Gece hayatı istemiyorum, sakin doğa ve göl manzarası arıyorum.",
     "beklenen": {"ilgi": [D], "ilgi_istemez": G}},
    {"grup": "ilgi", "metin": "Tarih ve müzeler bizim için her şey, gece hayatı hiç önemli değil.",
     "beklenen": {"ilgi": [T], "ilgi_istemez": G}},
    {"grup": "ilgi", "metin": "Deniz, plaj ve güneş istiyoruz, müze gezmek istemiyoruz.",
     "beklenen": {"ilgi": [D], "ilgi_istemez": T}},
    {"grup": "ilgi", "metin": "Yemek turu yapmak istiyorum, restoranlar ve sokak lezzetleri.",
     "beklenen": {"ilgi": [Y]}},
    {"grup": "ilgi", "metin": "Barlar, kulüpler ve konserler olsun, doğa umrumda değil.",
     "beklenen": {"ilgi": [G], "ilgi_istemez": D}},
    {"grup": "ilgi", "metin": "Antik kentler, kaleler ve saraylar görmek istiyorum.",
     "beklenen": {"ilgi": [T]}},
    {"grup": "ilgi", "metin": "Kamp, yürüyüş ve şelaleler; şehir kalabalığı istemiyorum.",
     "beklenen": {"ilgi": [D]}},

    # ---------------------------------------------------------------- 5. günlük dil, küçük harf, yazım hatası
    {"grup": "gunluk", "metin": "izmirden paris'e gitcez 2 kişi 50 bin",
     "beklenen": {"origin_city": "İzmir", "origin_airport_code": "ADB", "destination": "Paris", "people_count": 2,
                  "budget_try": 50000, "ilgi": []}},
    {"grup": "gunluk", "metin": "ankaradan romaya 3 kisi gidecegiz butce 90 bin",
     "beklenen": {"origin_city": "Ankara", "origin_airport_code": "ESB", "destination": "Roma", "people_count": 3,
                  "budget_try": 90000, "ilgi": []}},
    {"grup": "gunluk", "metin": "tek başıma paris",
     "beklenen": {"destination": "Paris", "people_count": 1, "ilgi": []}},
    {"grup": "gunluk", "metin": "Eşimle Amsterdam'a gitmek istiyoruz, 60 bin TL ayırdık.",
     "beklenen": {"destination": "Amsterdam", "people_count": 2, "budget_try": 60000, "ilgi": []}},
    {"grup": "gunluk", "metin": "Arkadaşlarla 4 kişi İstanbul'dan Barcelona'ya, gece hayatı şart!",
     "beklenen": {"origin_city": "İstanbul", "origin_airport_code": "IST", "destination": "Barselona", "people_count": 4,
                  "ilgi": [G]}},
    {"grup": "gunluk", "metin": "Antalyadan Londra ya da Berline gitsek mi, 2 kişiyiz",
     "beklenen": {"origin_city": "Antalya", "origin_airport_code": "AYT", "destination": "Berlin", "people_count": 2, "ilgi": []}},
    {"grup": "gunluk", "metin": "Merhaba! Haziranın başında İzmir'den Lizbon'a gitmeyi düşünüyorum, yanımda annem de olacak.",
     "yoksay": ["start_date", "end_date"],
     "beklenen": {"origin_city": "İzmir", "origin_airport_code": "ADB", "destination": "Lizbon", "people_count": 2, "ilgi": []}},
    {"grup": "gunluk", "metin": "Viyanaya gitmek istiyom ama çok param yok, 30 bin falan",
     "beklenen": {"destination": "Viyana", "budget_try": 30000, "ilgi": []}},
    {"grup": "gunluk", "metin": "Bi hafta sonu kaçamağı: Ankara'dan Prag'a 2 kişi",
     "yoksay": ["start_date", "end_date"],
     "beklenen": {"origin_city": "Ankara", "origin_airport_code": "ESB", "people_count": 2, "ilgi": []}},
    {"grup": "gunluk", "metin": "SAW'dan kalkıp Napoliye gidelim 3 kişi pizza yiyelim",
     "beklenen": {"origin_airport_code": "SAW", "destination": "Napoli", "people_count": 3, "ilgi": [Y]}},
    {"grup": "gunluk", "metin": "selam, 2 kişi berlin, 15 şubattan 18 şubata kadar",
     "beklenen": {"destination": "Berlin", "people_count": 2, "start_date": "2027-02-15", "end_date": "2027-02-18", "ilgi": []}},
    {"grup": "gunluk", "metin": "Kahire Gize piramitleri görmek istiyorum, İstanbul'dan, 45 bin TL",
     "beklenen": {"origin_city": "İstanbul", "origin_airport_code": "IST", "destination": ["Kahire", "Gize"],
                  "budget_try": 45000, "ilgi": [T]}},
]

assert len(TEST_SETI) == 50, len(TEST_SETI)
