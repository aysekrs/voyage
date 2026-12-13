# Savunma rehberi: Ayşe Kıraş (Kişi A) modülleri

Jüri "bu kodu sen mi yazdın?" diye sormaz; "anlat bakalım" der. Bu rehber her
modül için şunları verir: ne yaptığı, hangi dosyada olduğu, ezberlenmesi gereken
formül ya da akış, büyük ihtimalle sorulacak sorular ve kısa cevapları.

**Nasıl çalışılır:** Her bölümü okuduktan sonra dosyayı açın ve adı geçen
fonksiyonu bulup satır satır kendi cümlelerinizle anlatın. Anlatamadığınız
satır varsa not alın, birlikte üzerinden geçeriz. En sonda "Kendini dene"
sorularını kodu açmadan cevaplamaya çalışın.

---

## 0. Genel mimari (ikinize de sorulur)

```
Tarayıcı ──> Nuxt (frontend, :3005) ──> FastAPI (backend, :8000) ──> PostgreSQL
                │ server/api/*.ts             │ main.py router'ları bağlar
                │ (aktarıcı/proxy)            │ cekirdek.py: bağlantı, oturum, istek sınırı
                                              │ dış servisler: RapidAPI, Frankfurter, LLM
```

- **Neden tarayıcı backend'e doğrudan gitmiyor?** Oturum çerezi HttpOnly; Nuxt
  sunucusu isteği backend'e iletir. Böylece backend dışarı açılmaz (Docker'da port
  yayınlanmaz), CORS sorunu olmaz, anahtarlar tarayıcıya hiç gelmez.
- **Neden FastAPI?** Pydantic ile giriş doğrulaması otomatik (ör. bütçe > 0),
  `/docs` sayfası kendiliğinden oluşur, Python'da hem API hem algoritma yazılır.
- **Veritabanı şeması:** 16 tablo, Alembic migration'larıyla oluşturulur
  (`backend/alembic/versions`). Tablo adları İngilizce, snake_case.
- **İş bölümü:** Özelliğe göre (dikey). Siz seyahat ve fiyat hattı; Nazlı AI,
  rota ve masraf hattı. Her PR'ı diğeri inceledi.

## 1. Giriş ve hesap güvenliği

**Dosyalar:** `backend/auth_routes.py`, `backend/cekirdek.py`,
`frontend/app/pages/login.vue`, `frontend/server/utils/authProxy.ts`

**Akış:** Kayıt → 6 haneli kod e-postayla gelir (`pending_signups`) → kod
doğrulanınca `users` tablosuna yazılır → giriş → JWT imzalanır, HttpOnly çereze
konur → her istekte `current_user()` çerezi çözer.

| Konu | Ne yaptınız | Neden |
|---|---|---|
| Şifre | Argon2 (`pwdlib`) | Bilinçli olarak yavaş ve bellek isteyen bir hash; GPU ile kaba kuvveti zorlaştırır. MD5/SHA tek başına şifre için uygun değildir. |
| Var olmayan e-posta | Yine de `DUMMY_HASH` ile doğrulama yapılır | Cevap süresinden "bu e-posta kayıtlı mı" anlaşılmasın (zamanlama saldırısı). |
| Oturum | JWT, HttpOnly + SameSite=Lax çerez | JavaScript çereze erişemez (XSS ile çalınamaz); Lax, başka siteden gelen POST'larda çerezi göndermez (CSRF'e karşı). |
| Çıkış | JWT'nin `jti`'si `revoked_sessions`'a yazılır | JWT kendiliğinden iptal edilemez; bu "kara liste" ile edilir. |
| Şifre değişimi | `users.session_version` artar | Token içindeki `sv` eşleşmezse bütün eski oturumlar geçersiz olur. |
| Kaba kuvvet | 5 hatalı girişte 15 dk kilit; IP ve hesap başına istek sınırı (`enforce_rate_limit`) | Sınır sayaçları veritabanında; e-posta düz değil HMAC ile saklanır. |
| OTP | Kod düz değil `digest()` (HMAC-SHA256) ile saklanır | Veritabanı sızsa kod okunamaz. |

**Olası sorular**
- *JWT ile session farkı nedir?* JWT durumsuzdur, sunucu her istekte veritabanına
  bakmadan imzayı doğrular. Biz iptal ve `session_version` için yine de bir kez
  bakıyoruz; yani saf durumsuz değil, güvenlik için bilinçli bir taviz.
- *JWT_SECRET sızarsa ne olur?* Herkes geçerli oturum üretebilir. Bu yüzden en az
  32 karakter zorunlu, örnek değerle sunucu başlamaz, anahtar `.env`'de/Render
  panelinde, repoda değil.

## 2. Seyahat CRUD ve üyeler

**Dosyalar:** `backend/trip_routes.py`, `backend/trip_durumu.py`,
`backend/dashboard_routes.py`, `backend/ek_routes.py`

- `TripCreate` (Pydantic) kontrolleri: bütçe > 0, bitiş ≥ başlangıç, 4 ilgi
  ağırlığının toplamı 100, kalkış havalimanı kodu gerçekten var mı
  (`check_origin_airport`).
- Seyahati açan kişi `trip_members`'a otomatik eklenir (masraf bölüşümü için).
- Durum makinesi (`trip_durumu.py`): taslak → planlandı → tamamlandı; şehir
  seçilmeden "planlandı" olmaz.
- **Yetki:** Her uç noktada "bu seyahatin sahibi ya da üyesi misin" kontrolü.
  `tests/test_erisim.py` 26 uç noktayı yabancı, katılımcı ve oturumsuz
  kullanıcıyla dener.

**Olası soru:** *Başkasının seyahatini id'yi değiştirerek görebilir miyim?*
Hayır; sorgular `trip_id` ile birlikte kullanıcı id'sine göre filtrelenir, yoksa
404 döner (403 değil: seyahatin varlığı bile sızmasın). Testi göstermeye hazır olun.

## 3. Uçuş, otel ve kur

**Dosyalar:** `backend/external_api.py`, `backend/rapidapi_service.py`,
`backend/kur_servisi.py`

- RapidAPI anahtarı varsa canlı uçuş/otel, yoksa ya da hata verirse örnek veri.
  Kaynak `data_source` alanında saklanır, arayüzde "tahmini" etiketi çıkar.
- Kur: Frankfurter API. Sıra: **bellek önbelleği → `api_cache` tablosu → canlı istek → sabit yedek kur**.
  Geçmiş tarihin kuru 30 gün, bugünün kuru 6 saat saklanır. Zaman aşımı 5 sn;
  429/5xx'te en fazla 2 kez daha denenir. Hata olursa **devre kesici** 5 dakika boyunca ağa hiç
  gitmez (`DEVRE_KESIK_SN`); her istek 5 sn beklemesin diye.
- Para hesapları `Decimal` ile, kuruşa yuvarlanarak yapılır.

**Olası soru:** *Neden float değil Decimal?* 0.1 + 0.2 ≠ 0.3; float ikili
tabanda ondalık kesirleri tam tutamaz. Para hesabında kuruş kaybı olmasın.

## 4. Maliyet ve puan hesabı (en çok sorulacak yer)

**Dosyalar:** `backend/cost_calculator.py` (saf hesap, veritabanı yok),
`backend/fiyat_tahmini.py`, `backend/trip_options.py`

**Maliyet (beş parça, hepsi TL):**
- Uçuş = (gidiş kişi başı + dönüş kişi başı) × kişi
- Konaklama = gecelik × gece × oda; oda = ⌈kişi / 2⌉
- Yemek = şehrin günlük yemek maliyeti × gün × kişi
- Şehir içi ulaşım = günlük ulaşım × gün × kişi
- Aktivite = rotadaki yerlerin ücretleri toplamı × kişi

**Puan:**
- Tercih puanı = Σ (kullanıcı ağırlığı × şehir puanı) / 100
  (ör. doğa 40×80 + yemek 30×60 + tarih 20×50 + gece 10×20 = 62)
- Bütçe uyumu = bütçe içindeyse 100; aşarsa her %1 aşım için 2 puan düşer
- **Genel puan = 0,6 × tercih + 0,4 × bütçe uyumu** (sabitler dosyanın başında)

**Fiyat tahmini (kayıtlı fiyat yoksa):** uçuş = 1200 TL + 1,6 TL × km (en az
1200), mesafe Haversine ile; otel/yemek/ulaşım = taban fiyat × ülke fiyat seviyesi.

**Olası sorular**
- *0,6 / 0,4'ü nereden buldunuz?* Ekip kararı; kullanıcı önce ilgisine uyan yeri
  ister, bütçe ikinci sırada. Tek sabitte tutulduğu için değiştirmek bir satır.
  (Dürüst cevap: deneysel olarak ayarlanmadı; gelecek çalışma olarak kullanıcı
  testiyle ayarlanabilir.)
- *Bütçeyi aşan şehir neden listede?* Elenmiyor, puanı düşüyor; kullanıcı biraz
  aşan ama çok uygun bir şehri görmek isteyebilir.
- *Tahmini fiyatlar ne kadar doğru?* Ölçülmedi; bu bir sınırlılık. Arayüzde ve
  raporda "tahmini" olarak açıkça belirtiliyor.
- *Bu hesabı nasıl test ettiniz?* `tests/test_cost_calculator.py`: elle
  hesaplanmış örnekler; kod aynı sonucu vermeli. Bir örneği tahtada hesaplamaya
  hazır olun.

## 5. Rota (Nazlı'nın modülü, ama ikinize de sorulabilir)

- **Haversine:** küre üzerinde iki koordinat arası kuş uçuşu mesafe.
- **Nearest Neighbor:** bulunduğun yerden en yakın ziyaret edilmemiş yere git.
  Hızlı (O(n²)) ama en iyi sonucu garanti etmez.
- **2-opt:** rotadaki iki kenarı seç, aradaki parçayı ters çevir; toplam mesafe
  kısalıyorsa kabul et, iyileşme kalmayana kadar tekrarla. Kesişen yolları açar.
- *Neden en iyi rotayı bulmadınız?* Bu Gezgin Satıcı Problemi, NP-zor. Günde
  5–10 yer için sezgisel yöntem yeterince iyi ve milisaniyeler içinde çalışıyor.

## 6. Altyapı

- `docker compose up --build`: veritabanı + backend + frontend. Backend açılırken
  `kurulum.py` migration'ları çalıştırır, veritabanı boşsa 88 şehir ve 914 yeri yükler.
- **CI:** `.github/workflows/testler.yml`: her PR'da testler ve frontend build.
- **Yayın:** Render (`render.yaml`, `docs/YAYIN_RENDER.md`).
- **9. haftada yapılan düzenleme:** 1200 satırlık `main.py` üçe bölündü
  (`cekirdek.py`, `auth_routes.py`, `trip_routes.py`); tablolar artık yalnızca
  Alembic'ten oluşturuluyor. *Neden?* Tek dosyada her şey olunca okunmuyordu;
  tablo tanımı iki yerde olunca (uygulama açılışı + migration) birbirinden
  farklılaşmıştı.

## 7. Yapay zekâ araçlarının kullanımı (mutlaka sorulur)

Kısa ve dürüst cevap verin: "Geliştirmede yapay zekâ kodlama asistanı kullandık;
commit geçmişinde 'Claude' yazarlı commit'ler onlar. Gereksinimler, plan, şema ve
iş bölümü bizim; asistanın önerdiği her değişikliği çalıştırıp denedik ve PR
ile inceleyip birleştirdik. Raporda bunu beyan ettik." Sonra savunmanın
geri kalanında kodu sizin anladığınızı gösterin; asıl ikna eden bu olur.

---

## Kendini dene (kodu açmadan cevapla)

1. Kullanıcı şifresini yanlış girdi. Hangi tabloda ne değişir? 5. denemede ne olur?
2. Çıkış yapan birinin eski çerezi neden artık çalışmaz?
3. 3 kişi, 4 gece, gecelik 2.000 TL. Konaklama maliyeti kaç?
4. Ağırlıklar doğa 10, yemek 20, tarih 60, gece 10; şehir puanları 50, 70, 90, 30.
   Tercih puanı kaç?
5. Toplam maliyet 66.000 TL, bütçe 60.000 TL, tercih puanı 80. Genel puan kaç?
6. Kur servisi Frankfurter'a ulaşamadı. Sonraki 5 dakikada ne olur?
7. Bir kullanıcı başkasının seyahat id'sini adres çubuğuna yazdı. Ne döner, neden?
8. Yeni bir tablo eklemek gerekse hangi adımları izlersin?

<details><summary>Cevaplar</summary>

1. `users.failed_logins` 1 artar; 5'e ulaşınca `locked_until` = şimdi + 15 dk.
2. `jti` `revoked_sessions`'a yazıldı; `current_user()` orada bulunca 401 verir.
3. Oda = ⌈3/2⌉ = 2 → 2.000 × 4 × 2 = 16.000 TL.
4. (10×50 + 20×70 + 60×90 + 10×30)/100 = (500+1400+5400+300)/100 = 76.
5. Aşım %10 → bütçe uyumu 100 − 10×2 = 80; genel = 0,6×80 + 0,4×80 = 80.
6. Devre kesik: ağa gitmez; önbellekte varsa o, yoksa yedek kur kullanılır.
7. 404; sorgu kullanıcıya göre filtreli, seyahatin varlığı bile söylenmez.
8. Şemayı (plan belgesi) güncelle → `alembic revision` ile migration yaz →
   `alembic upgrade head` → modeli/API'yi ekle → test yaz → PR.

</details>
