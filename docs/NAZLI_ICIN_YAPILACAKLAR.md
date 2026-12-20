# Nazlı için: 9. haftada B tarafında kalan işler

Ayşe'nin 9. hafta incelemesinde (bölüm başkanı gözüyle yapılan proje
değerlendirmesi) B'nin alanına giren bulgular. Ayşe bu dosyalara dokunmadı;
karar ve düzeltme senin. Önem sırasına göre:

## 1. Savunmaya hazırlık (en önemlisi)
Commit geçmişinde birçok değişikliğin yazarı "Claude" görünüyor. Jüri bunu
görürse modülleri sana anlattırır. Ayşe'ninki gibi bir rehber
(`docs/SAVUNMA_REHBERI_AYSE.md`) senin modüllerin için de hazırlanabilir:
`ai_cikarim.py`, `rota_planlayici.py` / `rota_algoritmasi.py` (Nearest Neighbor
+ 2-opt), `rota_istek.py`, `masraf_hesap.py` (en az transferle borç sadeleştirme).

## 2. AI asistanın anlatımı
`ai_cikarim.py` bilgiyi önce kurallarla (regex) çıkarıyor, LLM yardımcı. Bu iyi
bir karar ama raporda "hibrit yaklaşım" olarak gerekçesiyle anlatılmalı; yoksa
jüri "yapay zekâ nerede?" diye sorar.

## 3. AI değerlendirme sonuçları (degerlendirme/sonuclar/ai_kural.md)
50 cümlelik test setinde kural tabanlı çıkarım: alan doğruluğu %98, bütün
alanları doğru cümle 40/50. Bulunan hatalar:
- Küçük harfle yazılan varış şehri bulunamıyor: "tek başıma paris", "2 kişi berlin"
- "Barcelona" (İngilizce yazım) tanınmıyor; listede "Barselona"
- "3 kisi" (ş yerine s) kişi sayısı olarak okunmuyor
- "yanımda annem de olacak" → kişi sayısı çıkmıyor (bu zor, kabul edilebilir)
- "tarih 18-21 Nisan" cümlesindeki **"tarih" kelimesi tarih ilgisi sanılıyor**
- Olumsuz ifadeler: "müze gezmek istemiyoruz", "doğa umrumda değil" →
  istenmeyen alana yine de orta ağırlık veriliyor
- "pizza yiyelim", "piramitleri görmek" → ilgi alanı çıkmıyor (kelime listesinde yok)

LLM ile ölçmek için (anahtarın varsa): `python degerlendirme/ai_degerlendir.py --llm`
Rapora iki tabloyu yan yana koymak "kural vs LLM" karşılaştırması olur.

## 4. İki ayrı öneri sistemi
"Bana öner" sayfası `oneri_motoru.py` ile sadece ilgiye bakıyor; seyahat
önerileri `trip_options.py` ile maliyet + ilgiye. Aynı kullanıcıya farklı
şehir önerebilirler. Ya birleştirilmeli ya da raporda/arayüzde farkı açıkça
yazılmalı ("Bana öner: ilgiye göre keşif; Seyahat önerisi: bütçe dahil").
Hangisini yapacağınıza birlikte karar verin.

## 5. Veri
- 64 yerin ücreti belirsiz (48'i `arastirilacak`, 12'sinin `fiyat_turu` boş).
- Az yerli şehirler: Ebu Simbel 1, Lisse 2, Dahşur 3, Zaandam 4, Gize 5.
  Demoda bu şehirlerle 3 günlük rota göstermeyin.
- `yeni_yerler.csv`'deki 560 yerden 19'u yüklenmemiş (yükleme betiği aynı ada ya
  da çok yakındaki bir yere denk geldiği için atlamış olabilir). Örnekler:
  Heidelberg Marktplatz, Brugge Kanal Turu, Keukenhof Şatosu, Miffy Müzesi.
  Bilinçli atlandıysa sorun yok.
- README'deki "88 şehir, 364 gezilecek yer" satırı eskidi; şu an 914 yer var.

## 6. Repo düzeni
- `kisi-b-kodlari/` klasöründe 107 dosya var: `main copy.py`,
  `main_yedek copy.py`, `mainy.py`, UTF-16 kodlu `api_hata.log` ve ara CSV'ler.
  Jüri repoyu açınca ilk bunları görür. Gerekli olanlar `backend/veri/` altına
  alınıp klasör silinebilir ya da `arsiv/` adıyla README'de açıklanabilir.
  (`backend/veri/havalimanlari_hazirla.py` bu klasördeki
  `voyageai_sehirler.csv`'yi okuyor; silmeden önce bunu taşıyın.)
- `backend/llm_dene.py` bir deneme betiği; tutulacaksa README'de adı geçsin.

## 7. Rapor (B bölümleri)
AI, rota ve masraf bölümlerinde "Değerlendirme" alt başlığı olsun:
- AI: yukarıdaki tablo
- Rota: Nearest Neighbor ve 2-opt'un toplam mesafe ve süre karşılaştırması
  (88 şehirde; `rota_algoritmasi.py` ile kısa bir betik yeterli)
- Masraf: `tests/test_masraf.py`'deki senaryolar

---

## Durum (Nazlıcan, 14 Aralık)

| Madde | Durum |
|---|---|
| 1. Savunma rehberi | Yapıldı: `docs/SAVUNMA_REHBERI_NAZLI.md` |
| 2. Hibrit yaklaşımın gerekçesi | Rehberin 2. bölümünde; rapor metnine oradan alınabilir |
| 3. AI hataları | 10 hatanın hepsi düzeltildi (+ ölçümde çıkmayan bir hata: "Barselona" içindeki "bar" gece hayatı sayılıyordu; "4 gece" de gece hayatı sayılıyordu). 50 cümlelik set düzeltmede kullanıldığı için iyimser (%100); düzeltmelerden sonra yazılan 30 cümlelik ayrı set: **%98 alan, 26/30 cümle** (`--set yeni`). Raporda ayrı setin sonucu verilmeli. LLM ölçümü anahtarla yapılacak (`--llm --set yeni`). |
| 4. İki öneri sistemi | Birleştirilmedi; "Bana öner" sayfasına yalnızca ilgiye baktığı ve bütçeli öneri için seyahat oluşturulması gerektiği notu eklendi (20 Aralık) |
| 5. Ücreti belirsiz 64 yer | Tamamlandı (20 Aralık): araştırılacak yer kalmadı. 416 yerin 209'u ücretli, 202'si ücretsiz, 5'i kapalı; resmi kaynağı bulunamayan 25 yer notta TAHMİNİ olarak işaretli |
| 5. Az yerli şehirler | Not alındı; demoda bu şehirlerle rota gösterilmeyecek |
| 5. Yüklenmeyen 19 yer | Bilinçli: her biri kayıtlı bir yere 75 m'den yakın (ör. Brugge Kanal Turu = Rozenhoedkaai, Keukenhof Şatosu = Keukenhof Bahçeleri). Rotada aynı durak sayılırlar. |
| 5. README'deki yer sayısı | Düzeltildi (914) |
| 6. `kisi-b-kodlari/` | Toparlandı: kopyalar, log ve eski frontend silindi; veri hazırlama betikleri README ile `arsiv/veri-hazirlama/` altında. `havalimanlari_hazirla.py` artık `backend/voyageai_sehirler.csv`'yi okuyor. |
| 6. `llm_dene.py` | README'deki modül tablosunda adı geçiyor |
| 7. Rapor değerlendirmeleri | AI: `sonuclar/ai_kural*.md`; rota: `rota_degerlendir.py` → `sonuclar/rota.md`; masraf: `masraf_degerlendir.py` → `sonuclar/masraf.md` |
