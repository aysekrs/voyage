# VoyageAI

Yapay zekâ destekli seyahat ve bütçe planlayıcı (bitirme projesi).

[![Testler](https://github.com/aysekrs/voyage/actions/workflows/testler.yml/badge.svg)](https://github.com/aysekrs/voyage/actions/workflows/testler.yml)

Kullanıcı ne istediğini cümleyle yazar ("3 kişiyiz, 40 bin TL bütçeyle tarih ve yemek
ağırlıklı bir yere gitmek istiyoruz"); VoyageAI seyahati oluşturur, bütçeye ve ilgi
alanlarına göre şehir önerir, seçilen şehir için günlük gezi rotası çıkarır ve yolculuk
boyunca ortak masrafları kişiler arasında böler.

| | |
|---|---|
| **Ayşe Kıraş** | Giriş ve güvenlik, seyahatler, uçuş/otel ve kur servisleri, maliyet ve puanlama, arayüz tasarımı |
| **Nazlıcan Akpınar** (1230606024) | Şehir/yer verisi ve ücretler, AI asistan, rota planlama, ortak masraf modülü |

## Akış

```
AI cümlesi ─► seyahat ─► şehir önerileri (maliyet + ilgi puanı) ─► şehir seç
          ─► günlük rota (AI ile değiştirilebilir, sürümlü) ─► ortak masraflar
```

## Teknolojiler

- **Backend:** Python, FastAPI, PostgreSQL (psycopg 3, SQLAlchemy), Alembic, Pydantic
- **Frontend:** Nuxt 4 (Vue 3), Tailwind, Leaflet (harita)
- **AI:** OpenAI uyumlu bir dil modeli (Gemini / Groq); anahtar yoksa kural tabanlı yedek
- **Test:** pytest

## Kurulum (Windows)

Gerekenler: Python 3.12+, Node.js 20+, Docker Desktop.

1. **Veritabanı** (Docker Desktop açıkken):
   ```
   docker start voyageai-postgres
   ```
   İlk kurulumda konteyneri oluşturmak ve veriyi yüklemek için ekipten yardım alın
   (`backend/yerel_veritabani_hazirla.py`).

2. **Backend** (`backend` klasöründe):
   ```
   pip install -r requirements.txt
   copy .env.example .env          (sonra .env içini doldurun)
   python -m alembic upgrade head
   python ucretleri_yukle.py       (gezilecek yerlerin giriş ücretleri)
   python -m uvicorn main:app --reload --port 8000
   ```

3. **Frontend** (`frontend` klasöründe, yeni terminal):
   ```
   npm install
   npm run dev
   ```
   Site: http://localhost:3005

## Docker ile tek komutta çalıştırma

Veritabanı, backend ve frontend birlikte açılır; boş veritabanı ilk açılışta kendiliğinden
hazırlanır (tablolar, migration'lar, 88 şehir, gezilecek yerler, giriş ücretleri).

1. `backend/.env` dosyasını hazırlayın (`.env.example`'dan kopyalayıp `JWT_SECRET` ve
   istenirse API anahtarlarını doldurun). `DATABASE_URL`'yi Docker kendisi ayarlar.
2. Proje klasöründe:
   ```
   docker compose up --build
   ```
3. Site: http://localhost:3005

Demo kullanıcısıyla açmak için: `DEMO_VERI=true docker compose up --build`
(PowerShell'de önce `$env:DEMO_VERI="true"`). Veritabanı `veritabani` adlı Docker
biriminde durur; `docker compose down` veriyi silmez, `docker compose down -v` siler.

Backend dışarıya açılmaz; tarayıcı yalnızca Nuxt ile konuşur, Nuxt backend'e
konteynerler arası ağdan (`http://backend:8000`) gider. İnternete koyarken site https
üzerindeyse `COOKIE_SECURE=true` ve `SITE_ADRESI=https://...` verin.

Elle kurulumda boş bir veritabanını hazırlamak için de aynı betik kullanılabilir:
`python kurulum.py` (`--demo` ile demo verisi).

## Demo verisi

Sunum için hazır kullanıcı ve seyahatler (backend açık olmasına gerek yok, Docker açık olmalı):

```
cd backend
python demo_veri.py
```

Giriş: `demo@example.com` / `VoyageDemo2026!`. İki seyahat kurulur: Roma seçilmiş, rotası ve
ortak masrafları hazır bir seyahat; bir de yalnızca şehir önerileri hesaplanmış bir taslak.
Betik tekrar çalıştırılabilir; her seferinde demo seyahatlerini baştan kurar.

## Testler

```
cd backend
python -m pytest tests -v
```

Veritabanı gerektiren testler (`test_uctan_uca`, `test_erisim`, `test_masraf_api`) Docker
kapalıysa atlanır. AI asistanın gerçek modelle denemesi: `python ai_test.py`.

## Modüller (Nazlıcan Akpınar)

| Konu | Dosyalar | Ne yapar |
|---|---|---|
| Şehir ve yer verisi | `veri/sehirler_tam.csv`, `veri/yerler_tam.csv`, `voyageai_seed.py` | 88 şehir, 914 gezilecek yer; kategori, koordinat, ziyaret süresi, ilgi puanları |
| Yer ekleme ve konum kontrolü | `veri/yeni_yerler.csv`, `yeni_yerleri_yukle.py`, `koordinat_dogrula.py`, `koordinat_ikinci_tur.py` | Az yeri olan şehirlere 9. haftada eklenen 560 yer; her konum OpenStreetMap ile doğrulandı |
| Giriş ücretleri | `veri/yer_ucretleri.csv`, `ucretleri_yukle.py` | Resmi sitelerden yetişkin tam bilet fiyatı, kaynak ve kontrol tarihiyle; kapanmış yerler `kapali` |
| AI asistan | `ai_cikarim.py`, `ai_routes.py`, `rota_istek.py`, `llm_dene.py` (LLM bağlantı denemesi) | Cümleden seyahat bilgisi çıkarma, sohbet, "müze yerine kafe" gibi rota isteklerini anlama |
| Rota | `rota_planlayici.py`, `rota_algoritmasi.py`, `rota_filtre.py`, `rota_servisi.py`, `itinerary_routes.py` | En yakın komşu + 2-opt, yakın yerleri aynı güne toplama, filtreli ve sürümlü rota |
| Sonuç açıklaması | `sonuc_aciklama.py`, `aciklama_routes.py` | Şehrin neden önerildiğini sade dille anlatma |
| Ortak masraf | `masraf_hesap.py`, `expense_routes.py` | Eşit / özel bölme, döviz çevirme, bakiyeler, borç sadeleştirme (en fazla kişi − 1 ödeme) |

Hesaplar kuruş cinsinden tam sayıyla yapılır; bölüşümde kuruş kaybolmaz.

Verinin 2–4. haftalarda nasıl toplanıp doğrulandığını gösteren betikler `arsiv/veri-hazirlama/`
altındadır; uygulamanın çalışması için gerekli değildir.

## Modüller (Ayşe Kıraş)

| Konu | Dosyalar | Ne yapar |
|---|---|---|
| Giriş ve hesap güvenliği | `auth_routes.py`, `cekirdek.py`, `frontend/app/pages/login.vue`, `server/utils/authProxy.ts` | E-posta doğrulamalı kayıt, argon2 şifre, HttpOnly JWT çerezi, oturum iptali, giriş kilidi, istek sınırı, güvenlik kayıtları, KVKK onayı |
| Seyahatler ve üyeler | `trip_routes.py`, `trip_durumu.py`, `dashboard_routes.py`, `ek_routes.py` | Seyahat oluşturma/düzenleme/silme, taslak → planlandı → tamamlandı, panel, katılımcı ekleme, favori şehirler, yazdırılabilir özet |
| Uçuş, otel, kur | `external_api.py`, `rapidapi_service.py`, `kur_servisi.py` | RapidAPI ile canlı uçuş/otel (yoksa örnek veri), Frankfurter kurları; önbellek (`api_cache`), zaman aşımı, tekrar deneme, devre kesici |
| Maliyet ve puanlama | `cost_calculator.py`, `fiyat_tahmini.py`, `trip_options.py` | Her aday şehir için uçuş + konaklama + yemek + aktivite + ulaşım; kayıtlı fiyat yoksa mesafe ve ülke seviyesine göre tahmin; genel puan = %60 ilgi + %40 bütçe uyumu |
| Arayüz | `frontend/app/` (Keşfet, öneriler, seyahat sayfası, panel, profil) | Ortak tasarım bileşenleri, şehir fotoğrafları (Vikipedi), hava durumu (Open-Meteo), karşılaştırma, telefon uyumu |
| Güvenlik ve test | `tests/test_erisim.py`, `tests/test_uctan_uca.py`, `guvenlik_kontrol.py` | Seyahate bağlı 26 uç noktada yabancı/katılımcı/oturumsuz erişim testi, baştan sona akış testi, anahtar sızıntısı kontrolü |
| Kurulum ve yayın | `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `kurulum.py`, `render.yaml` | Tek komutla production kurulumu, boş veritabanını otomatik hazırlama, Render'da yayın |
| Bütçe koçu | `butce_kocu.py`, `ButceKocu.vue` | Bütçe aşılınca kaç gece kısaltılacağını, bütçeye giren en uygun şehri, en büyük maliyet kalemini ve gereken artışı hesaplar; LLM sonucu doğal dille anlatır |
| Grup uzlaştırıcı | `grup_uzlasma.py`, `GrupUzlastirici.vue` | Her üyenin ilgi ağırlıklarından şehirleri ortalama ve "en az mutsuzluk" yöntemleriyle sıralar; kimseyi geride bırakmayan şehri önerir |
| Seyahat kişiliği testi | `app/utils/kisilik.ts`, `KisilikTesti.vue` | 5 soruyla ilgi ağırlıklarını ve bir kişilik kartı ("Kültür Kâşifi") üretir; yeni seyahat formunda ve grup uzlaştırıcıda kullanılır |
| Fişten masraf okuma | `fis_okuma.py`, `SeyahatMasraflari.vue` (Nazlı'nın onayıyla) | Fiş fotoğrafından açıklama, tutar, para birimi, kategori ve tarih; LLM cevabı kurallarla doğrulanır, sadece formu doldurur |
| Sürekli entegrasyon | `.github/workflows/testler.yml` | Her push/PR'da PostgreSQL üzerinde backend testleri ve frontend build |

Para hesapları Decimal ile yapılır, kuruşa yuvarlanır; bütün dış servisler çökse de site
yedek veriyle çalışmaya devam eder.

## Backend dosya düzeni

`main.py` yalnızca uygulamayı kurar ve router'ları bağlar. Ortak altyapı
(veritabanı bağlantısı, oturum doğrulama, istek sınırı) `cekirdek.py`'dedir;
her özellik kendi `*_routes.py` dosyasındadır. Tablolar yalnızca Alembic
migration'larıyla oluşturulur (`python -m alembic upgrade head`).

**Adlandırma:** Veritabanı tablo ve sütun adları İngilizce, snake_case (plan
belgesindeki şema tek kaynaktır). Python dosya ve fonksiyon adları
geliştirme sırasında Türkçe ve İngilizce karışık verilmiştir; iki kişinin
kodunu kırmamak için toplu yeniden adlandırma yapılmadı. Yeni kodda dosya
adları Türkçe, API ve veritabanı adları İngilizce tutulur.

## Yayın

Render'da yayın için: [`docs/YAYIN_RENDER.md`](docs/YAYIN_RENDER.md).

## Değerlendirme

AI asistanın cümleden bilgi çıkarma başarısı iki test setiyle ölçülür:

```
python degerlendirme/ai_degerlendir.py                # 50 cümle, kural tabanlı
python degerlendirme/ai_degerlendir.py --set yeni     # 30 cümle, ayrı tutulan test seti
python degerlendirme/ai_degerlendir.py --llm          # backend/.env'deki LLM ile
```

Sonuçlar `degerlendirme/sonuclar/` altına yazılır. 50 cümlelik setteki ilk ölçüm %98 alan
doğruluğu, 40/50 tam doğru cümleydi; bulunan hatalar düzeltildi. Bu set düzeltmede kullanıldığı
için genelleme başarısı, düzeltmelerden sonra yazılan 30 cümlelik ayrı setle ölçüldü:
**alan doğruluğu %98, bütün alanları doğru cümle 26/30** (kural tabanlı).

Rota ve ortak masraf da veritabanı gerekmeden ölçülür:

```
python degerlendirme/rota_degerlendir.py      # 86 şehirde sırasız / NN / NN + 2-opt, küçük şehirlerde en kısa yol
python degerlendirme/masraf_degerlendir.py    # 1000 rastgele seyahatte kuruş korunumu ve ödeme sayısı
```

## Geliştirme süreci ve yapay zekâ araçları

Geliştirmede yapay zekâ destekli kodlama asistanları kullanıldı; depo
geçmişinde "Claude" yazarlı commit'ler bu asistanla hazırlanan değişikliklerdir.
9. haftadaki özellikler (bütçe koçu, grup uzlaştırıcı, kişilik testi, fiş okuma)
de asistan desteğiyle hazırlanıp ekip üyesinin adıyla commit edilmiştir.
Gereksinimler, 9 haftalık plan, veritabanı şeması, iş bölümü ve tasarım
kararları ekibe aittir. Her değişiklik ayrı bir dalda tutulup çalıştırılarak
denendi ve pull request ile incelenip birleştirildi.

## Belgeler

| Belge | İçerik |
|---|---|
| [`docs/YAYIN_RENDER.md`](docs/YAYIN_RENDER.md) | Render'da yayın adımları |
| [`docs/RAPOR_ICIN_METINLER.md`](docs/RAPOR_ICIN_METINLER.md) | Rapora eklenecek değerlendirme, sınırlılıklar ve beyan metinleri |
| [`docs/SAVUNMA_REHBERI_AYSE.md`](docs/SAVUNMA_REHBERI_AYSE.md) | Kişi A modülleri için sözlü savunma hazırlığı |
| [`docs/NAZLI_ICIN_YAPILACAKLAR.md`](docs/NAZLI_ICIN_YAPILACAKLAR.md) | Kişi B alanında kalan işler |
