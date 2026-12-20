# Bitirme raporuna eklenecek metinler (taslak)

Bu metinler Proje-II raporundaki ilgili bölümlere kopyalanmak için yazıldı.
Köşeli parantezli yerleri doldurun; kendi cümlelerinizle değiştirmekten
çekinmeyin.

---

## Yöntem → Geliştirme araçları ve yapay zekâ kullanımı

Proje geliştirilirken yapay zekâ destekli kodlama asistanlarından
yararlanılmıştır ([kullanılan araçları yazın, ör. Claude (Anthropic),
ChatGPT (OpenAI)]). Asistanlar kod taslağı yazma, hata ayıklama, test
senaryosu önerme ve belge düzenleme işlerinde kullanılmıştır. Projenin
gereksinimleri, 9 haftalık geliştirme planı, veritabanı şeması, iş bölümü ve
tasarım kararları ekip tarafından belirlenmiştir. Asistanın önerdiği her
değişiklik ekip üyelerince yerel ortamda çalıştırılıp denenmiş, GitHub
üzerinde ayrı dallarda tutulmuş ve çekme isteği (pull request) ile
incelenerek birleştirilmiştir. Depo geçmişinde "Claude" adıyla görünen
commit'ler bu süreçte asistanla hazırlanan değişikliklerdir; son haftada
eklenen özellikler de asistan desteğiyle hazırlanmış ve ekip üyesinin adıyla
commit edilmiştir.

## Değerlendirme

### Otomatik testler
Backend'de 251 test fonksiyonu bulunmaktadır; parametreli testlerle birlikte 505 test
durumu vardır. Son çalıştırmada (20 Aralık 2026) 492 test geçmiş, başarısız test
olmamıştır; 13 durum, ilgili kullanıcı rolü için anlamlı olmadığından atlanmıştır
(ör. katılımcının zaten yapabildiği bir işlemin "yapamaz" senaryosu). Saf hesap
modülleri (maliyet ve puan hesabı, fiyat tahmini, rota algoritması, masraf
bölüşümü, AI bilgi çıkarma) veritabanı olmadan; erişim kontrolü, seyahat API'si,
masraf API'si ve uçtan uca akış testleri ise geçici bir PostgreSQL veritabanında
çalışır. Erişim testleri, seyahate bağlı uç noktaları sahibi olmayan, katılımcı ve
oturumsuz kullanıcıyla dener. Testler her çekme isteğinde GitHub Actions üzerinde
otomatik çalıştırılmaktadır.

### Yapay zekâ asistanının bilgi çıkarma başarısı
Bilgi çıkarma iki katmanlıdır: dil modeli tanımlıysa bilgileri o çıkarır, boş
bıraktığı alanları kurallar tamamlar; dil modeline ulaşılamazsa yalnızca kural
tabanlı çıkarım çalışır. Aşağıdaki ölçümler kural tabanlı çıkarım içindir.

Önce beş gruptan oluşan 50 cümlelik bir geliştirme seti hazırlanmıştır (tam
cümleler, eksik bilgili cümleler, farklı sayı/tarih yazımları, ilgi alanı ve
olumsuz ifadeler, günlük dil ve yazım hataları). İlk ölçümde alan doğruluğu %98,
bütün alanları doğru çıkarılan cümle 40/50'dir. Bulunan hatalar (küçük harfle
yazılan şehir adları, "Barcelona" gibi yabancı yazımlar, Türkçe karakter
kullanılmayan metinler, "tarih 18-21 Nisan" ifadesindeki "tarih" kelimesinin
ilgi alanı sanılması, olumsuz ifadeler) düzeltilmiştir. Bu set düzeltmelerde
kullanıldığı için üzerindeki sonuç artık %100'dür ve genelleme başarısını
göstermez.

Genelleme başarısı, düzeltmeler bittikten sonra yazılan ve sonucuna göre
kurallarda değişiklik yapılmayan 30 cümlelik ayrı bir test setiyle ölçülmüştür:

| Alan | Doğruluk | Kesinlik | Duyarlılık |
|---|---|---|---|
| Kalkış şehri | %100 | %100 | %100 |
| Havalimanı kodu | %100 | %100 | %100 |
| Varış şehri | %100 | %100 | %100 |
| Kişi sayısı | %100 | %100 | %100 |
| Bütçe | %100 | %100 | %100 |
| Başlangıç / bitiş tarihi | %100 | %100 | %100 |
| Baskın ilgi alanı | %97 | %94 | %100 |
| İstenmeyen ilgi alanı | %25 | %25 | %25 |

Genel alan doğruluğu %98 (238/242 alan), bütün alanları doğru çıkarılan cümle
oranı %87'dir (26/30). Hataların biri "4 gece" ifadesinin gece hayatı ilgisi
sanılmasıdır; bu hata ölçümden sonra düzeltilmiştir (tablo düzeltmeden önceki
ölçümdür). Kalan üç hata, kural listesinde bulunmayan olumsuzluk kalıplarıdır
("hoşlanmıyoruz", "bize göre değil", "dışarı çıkmayacağız"). İstenmeyen ilgi
alanı yalnızca dört cümlede geçtiği için bu oran küçük bir örneklemle
hesaplanmıştır; kural tabanlı yaklaşımın sınırını gösterir. Bu nedenle çıkarılan
bilgiler kullanıcıya onay ekranında gösterilir ve kullanıcı bunları
düzeltebilir. [Dil modeliyle ölçüm yapıldıysa sonucu buraya ekleyin:
`python degerlendirme/ai_degerlendir.py --llm --set yeni`.]

Test setleri ekip tarafından hazırlandığı için sonuçların gerçek kullanıcı
cümlelerine göre iyimser olabileceği göz önünde bulundurulmalıdır.

### Rota algoritması
Rota algoritması en az üç gezilecek yeri olan 86 şehirde (909 yer) kuş uçuşu
mesafelerle değerlendirilmiştir (`degerlendirme/rota_degerlendir.py`). Bütün
yerlerin tek turunda en yakın komşu yöntemi toplam mesafeyi sırasız (veritabanı
sırası) hâline göre şehir ortalamasında %37 kısaltmış, 2-opt iyileştirmesi buna ek
olarak %5,1 kısaltma sağlamıştır. 2-opt, 86 şehrin 62'sinde rotayı kısaltmış,
hiçbirinde uzatmamıştır. En fazla dokuz yeri olan 44 şehirde bütün sıralamalar
denenerek en kısa yol bulunmuş; en kısa yoldan ortalama sapma en yakın komşu için
%5,8, en yakın komşu + 2-opt için %1,5'tir ve 2-opt 44 şehrin 36'sında en kısa yolu
bulmuştur. Şehir başına hesaplama süresi ortalama 8 ms'dir.

### Ortak masraf
Masraf bölüşümü, sabit tohumla üretilen 1000 rastgele seyahatte (2-8 kişi, 3-15
masraf, masrafların %30'u özel bölüşümlü) değerlendirilmiştir
(`degerlendirme/masraf_degerlendir.py`). Hiçbir masrafta payların toplamı tutardan
farklı çıkmamış, hiçbir seyahatte kuruş kaybolmamıştır. Borç sadeleştirme, ödeme
sayısını ortalama 20,8'den 3,95'e indirmiş (%81 azalma) ve 1000 seyahatin
hepsinde gerçek en az ödeme sayısına ulaşmıştır. Kullanılan açgözlü yöntem her
zaman en fazla (kişi − 1) ödeme üretir; ancak her durumda en azı garanti etmez
(gerçek en azı bulmak NP-zor bir problemdir). Seyahat grupları küçük olduğu için
bu yöntem yeterli kabul edilmiştir.

## Sınırlılıklar

- Gerçek uçuş ve otel API'sine erişilemediğinde fiyatlar mesafe ve ülke fiyat
  seviyesine dayalı bir tahminle üretilir; bu tahminlerin gerçek fiyatlara
  yakınlığı ölçülmemiştir. Arayüzde bu fiyatlar "tahmini" olarak işaretlenir.
- Ücret bilgisi olan 416 yerin 25'inde resmi kaynak bulunamadığı için ücret tahminidir
  (veride TAHMİNİ olarak işaretli); bazı şehirlerde az sayıda yer bulunmaktadır.
- Genel puandaki %60 ilgi / %40 bütçe oranı ekip kararıyla belirlenmiştir;
  kullanıcı verisiyle ayarlanmamıştır.
- Rota algoritması (en yakın komşu + 2-opt) sezgiseldir; en kısa rotayı garanti
  etmez.
- AI bilgi çıkarmada kural tabanlı yöntem günlük dil ve yazım hatalarında
  zayıftır.
- Canlı yayında backend herkese açık olduğu için istek sınırındaki istemci IP
  tespiti zayıflar (bkz. docs/YAYIN_RENDER.md).
- Kapsamlı bir kullanıcı testi yapılmamıştır.

## Gelecek çalışmalar

- Gerçek fiyat API'leriyle tahmin modelinin doğrulanması ve iyileştirilmesi
- Kullanıcı testleri (ör. SUS anketi) ve puan ağırlıklarının bu verilerle ayarlanması
- Olumsuz ifadeleri ve günlük dili daha iyi anlayan bir çıkarım (LLM'in daha
  büyük payla kullanılması ya da Türkçe bir dil modelinin ince ayarı)
- Yerlerin açılış saatlerinin rotaya dahil edilmesi

## Uygulamanın yayını

Uygulama Render platformunda Docker kapsayıcılarıyla yayınlanmıştır:
[site adresi]. Kurulum `render.yaml` dosyasıyla tanımlıdır; veritabanı
şeması açılışta Alembic migration'larıyla oluşturulur ve şehir/yer verisi
otomatik yüklenir.
