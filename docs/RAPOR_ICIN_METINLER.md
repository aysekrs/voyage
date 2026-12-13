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
Backend'de 210 test fonksiyonu bulunmaktadır; parametreli testlerle birlikte 440 test durumu çalıştırılır (son çalıştırmada 431 geçti, 9'u dış servis gerektirdiği için atlandı). Saf hesap modülleri (maliyet
ve puan hesabı, fiyat tahmini, rota algoritması, masraf bölüşümü, AI bilgi
çıkarma) veritabanı olmadan; erişim kontrolü, seyahat API'si, masraf API'si
ve uçtan uca akış testleri ise geçici bir PostgreSQL veritabanında çalışır.
Erişim testleri, seyahate bağlı 26 uç noktayı sahibi olmayan, katılımcı ve
oturumsuz kullanıcıyla dener. Testler her çekme isteğinde GitHub Actions
üzerinde otomatik çalıştırılmaktadır.

### AI asistanın bilgi çıkarma başarısı
Asistanın kullanıcı cümlesinden seyahat bilgilerini çıkarma başarısı, beş
gruptan oluşan 50 cümlelik bir test setiyle ölçülmüştür (tam cümleler, eksik
bilgili cümleler, farklı sayı/tarih yazımları, ilgi alanı ve olumsuz ifadeler,
günlük dil ve yazım hataları). Kural tabanlı çıkarımın sonuçları:

| Alan | Doğruluk | Kesinlik | Duyarlılık |
|---|---|---|---|
| Kalkış şehri | %100 | %100 | %100 |
| Havalimanı kodu | %100 | %100 | %100 |
| Varış şehri | %94 | %100 | %92 |
| Kişi sayısı | %96 | %100 | %94 |
| Bütçe | %100 | %100 | %100 |
| Başlangıç / bitiş tarihi | %100 | %100 | %100 |
| Baskın ilgi alanı | %94 | %96 | %92 |
| İstenmeyen ilgi alanı | %60 | %60 | %60 |

Genel alan doğruluğu %98, bütün alanları doğru çıkarılan cümle oranı %80'dir
(40/50). Düzgün yazılmış ve eksik bilgili cümlelerde başarı %100 iken günlük
dil ve yazım hatası içeren cümlelerde 12 cümlenin 5'i tamamen doğru
çıkarılmıştır. Hataların başlıcaları küçük harfle yazılan şehir adları,
yabancı yazımlar ("Barcelona"), Türkçe karakter kullanılmayan metinler ve
olumsuz ifadelerdir. "tarih 18-21 Nisan" ifadesindeki "tarih" kelimesinin ilgi
alanı olarak algılanması, Türkçedeki çok anlamlılığın kural tabanlı
yaklaşımdaki etkisine bir örnektir. [LLM ile ölçüm yapıldıysa sonucu buraya
ekleyin: `python degerlendirme/ai_degerlendir.py --llm`.]

Test seti ekip tarafından hazırlandığı için sonuçların gerçek kullanıcı
cümlelerine göre iyimser olabileceği göz önünde bulundurulmalıdır.

## Sınırlılıklar

- Gerçek uçuş ve otel API'sine erişilemediğinde fiyatlar mesafe ve ülke fiyat
  seviyesine dayalı bir tahminle üretilir; bu tahminlerin gerçek fiyatlara
  yakınlığı ölçülmemiştir. Arayüzde bu fiyatlar "tahmini" olarak işaretlenir.
- Gezilecek yerlerin bir kısmının giriş ücreti bilinmemekte, bazı şehirlerde az
  sayıda yer bulunmaktadır.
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
