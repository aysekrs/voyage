# VoyageAI'yi Render'da yayınlama

Bu rehber siteyi internete koymak için gereken adımları anlatır (9. hafta,
"Siteyi internete koy" maddesi). Ayarların hepsi repodaki `render.yaml`
dosyasında; Render bu dosyayı okuyup üç parçayı birlikte kurar:

| Parça | Render'daki adı | Ne yapar |
|---|---|---|
| PostgreSQL | `voyageai-db` | Veritabanı |
| Backend (FastAPI) | `voyageai-backend` | API; açılışta `kurulum.py` migration'ları çalıştırır, boşsa 88 şehir / 914 yeri ve demo verisini yükler |
| Frontend (Nuxt) | `voyageai-frontend` | Site; tarayıcı sadece bununla konuşur, o da backend'e iletir |

## 1. Hazırlık

1. `a-hafta9` dalı `dev`'e birleşmiş olmalı. Render'da dal olarak `dev`
   (ya da açtıysanız `main`) seçilecek.
2. https://render.com adresinde GitHub hesabıyla kaydolun ve Render'a
   `aysekrs/voyage` reposuna erişim izni verin.

## 2. Blueprint ile kurulum

1. Render panelinde **New → Blueprint**.
2. Repo olarak `aysekrs/voyage`, dal olarak `dev` seçin. Render `render.yaml`'ı bulur
   ve üç parçayı listeler.
3. `sync: false` olan değerleri sorar. İlk kurulumda şöyle doldurun:
   - `CORS_ORIGINS`: şimdilik `https://voyageai-frontend.onrender.com`
   - `FASTAPI_URL`: şimdilik `https://voyageai-backend.onrender.com`
   - `LLM_*`: kendi `.env` dosyanızdaki değerler (Nazlı'nın AI ayarları). Boş bırakılırsa
     asistan kural tabanlı çalışır.
   - `FLIGHT_*`, `HOTEL_*`: RapidAPI anahtarları (boşsa örnek veri gösterilir)
   - `SMTP_*`: kayıt kodunu gönderecek e-posta hesabı (aşağıdaki nota bakın)
4. **Apply**. İlk derleme 5–10 dakika sürer.

## 3. Adresleri kontrol etme

Render servis adlarını başkası almışsa adresin sonuna ek koyar
(ör. `voyageai-backend-x1y2.onrender.com`). Kurulumdan sonra iki servisin
gerçek adresine bakın. Farklıysa:

- `voyageai-backend → Environment → CORS_ORIGINS` = frontend'in gerçek adresi
- `voyageai-frontend → Environment → FASTAPI_URL` = backend'in gerçek adresi

Kaydedince servisler kendiliğinden yeniden başlar.

## 4. Deneme

1. `https://<backend>/health` → `{"ok": true}` dönmeli.
2. Frontend adresini açın, demo kullanıcısıyla giriş yapın (bilgiler
   `backend/demo_veri.py`'nin başında).
3. Tam akışı bir kez deneyin: AI cümlesi → seyahat → şehir seç → rota → masraf.

## Bilinmesi gerekenler

- **Uyku modu:** Ücretsiz servisler 15 dakika istek gelmezse uyur, ilk istek
  yaklaşık 1 dakika bekletir. **Sunumdan 5 dakika önce siteyi açıp bir sayfa
  gezin.**
- **Veritabanı süresi:** Render'ın ücretsiz PostgreSQL'i bir süre sonra
  (şu an 30 gün) silinir. Kurulumu sunum tarihine yakın yapın ya da süreyi
  Render panelinden kontrol edin.
- **Kayıt e-postası:** Canlıda `DEV_MODE=false` olduğu için yeni kayıt, doğrulama
  kodunu e-postayla gönderir. SMTP girilmezse kayıt 503 verir. Demo için hazır
  demo kullanıcısı yeterlidir; jüri kayıt denemek isterse SMTP girin (Gmail için
  "uygulama şifresi" gerekir).
- **Anahtarlar:** Hiçbir anahtar repoya yazılmaz; hepsi Render panelinde durur.
  `JWT_SECRET` Render tarafından rastgele üretilir.
- **İstek sınırı ve IP:** Backend, tarayıcının IP'sini Nuxt'un gönderdiği
  `X-Voyage-Client-IP` başlığından alır ve bu başlığa yalnızca iç ağdan gelen
  isteklerde güvenir. Render'da backend de herkese açık olduğundan bu
  ayrım zayıflar (biri backend'e doğrudan istek atıp başlığı kendisi
  yazabilir). Demo için sorun değil; raporda "sınırlılıklar"a yazıldı.
  Kalıcı çözüm, backend'i özel ağa almak (ücretli plan) ya da Nuxt ile
  backend arasında gizli bir paylaşılan anahtar kullanmaktır.
- **Docker ile yerelde** her şey eskisi gibi: `docker compose up --build`.
