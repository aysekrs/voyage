# Savunma rehberi: Nazlıcan Akpınar (Kişi B) modülleri

Jüri "bu kodu sen mi yazdın?" diye sormaz; "anlat bakalım" der. Bu rehber her modül
için şunları verir: ne yaptığı, hangi dosyada olduğu, ezberlenmesi gereken formül ya da
akış, büyük ihtimalle sorulacak sorular ve kısa cevapları.

**Nasıl çalışılır:** Her bölümü okuduktan sonra dosyayı aç, adı geçen fonksiyonu bul ve
satır satır kendi cümlelerinle anlat. Anlatamadığın satırı not al. En sondaki "Kendini
dene" sorularını kodu açmadan cevaplamaya çalış. Genel mimari soruları için
`SAVUNMA_REHBERI_AYSE.md` 0. bölüme de bak; ikinize de sorulur.

| Modül | Ana dosyalar | Bir cümleyle |
|---|---|---|
| Şehir ve yer verisi | `veri/yerler_tam.csv`, `yeni_yerleri_yukle.py`, `koordinat_dogrula.py` | 88 şehir, 914 yer; her yerin kategorisi, konumu, ziyaret süresi, ücreti |
| AI asistan | `ai_cikarim.py`, `ai_routes.py` | Cümleden seyahat bilgisini çıkarır, eksikleri sorar, onaylanınca seyahati oluşturur |
| Rota | `rota_algoritmasi.py`, `rota_planlayici.py` | Yerleri Nearest Neighbor + 2-opt ile sıralar, günlere böler |
| AI ile rota değiştirme | `rota_istek.py`, `rota_filtre.py`, `itinerary_routes.py` | "Müze yerine kafe" cümlesini filtreye çevirir, rotayı yeni sürüm olarak kaydeder |
| Sonuç açıklaması | `sonuc_aciklama.py`, `aciklama_routes.py` | "Bu şehir sana neden uygun?" metni |
| Ortak masraf | `masraf_hesap.py`, `expense_routes.py` | Bölüşüm, bakiye, borç sadeleştirme |

---

## 1. Şehir ve yer verisi

**Süreç (2–4. hafta, ayrıntı `arsiv/veri-hazirlama/README.md`):** aday yerler listelendi →
konumlar Geoapify ve OpenStreetMap'te arandı → iki kaynak karşılaştırıldı, tutmayanlar elle
incelendi → sadece onaylananlar ana tabloya aktarıldı. 9. haftada az yeri olan şehirlere 560
yer eklendi; her birinin konumu OpenStreetMap'te (Nominatim) yerel adıyla arandı
(`koordinat_dogrula.py`), şüpheli eşleşmeler elle düzeltildi, doğrulanamayan 10 yer çıkarıldı.

- **Kategori:** tarih, doğa, yemek, gece hayatı (planın 4 ilgi alanı).
- **Ziyaret süresi:** yer türüne göre tahmin (müze 90–150 dk, meydan 20 dk gibi);
  `ziyaret_suresi_turu` sütununda "tahmini" yazar.
- **Ücret:** resmi sitedeki yetişkin tam bilet (kaynak ve kontrol tarihiyle). Kalıcı kapalı
  yerler `kapali` işaretlidir ve hiçbir hesaba girmez. Fiyatı bulunamayanlar `arastirilacak`.

**Olası sorular**
- *Veri nereden geliyor, uydurma mı?* Konumlar OpenStreetMap'ten; her yerin OSM bağlantısı
  kontrol dosyasında. Ücretler resmi sitelerden, kaynağıyla. Ziyaret süreleri tahmin, bunu
  açıkça işaretledik.
- *Neden canlı bir API'den (Google Places) çekmediniz?* Ücretli ve kotalı; ayrıca her
  aramada sonuç değişir, test edilemez. Sabit, kontrol edilmiş bir veri setiyle sonuçlar
  tekrarlanabilir.
- *Bir yerin konumu yanlışsa ne olur?* Rota ve mesafe yanlış hesaplanır. Bu yüzden iki
  kaynakla karşılaştırdık; 9. haftada 560 yeri tek tek kontrol ettik.

## 2. AI asistan: hibrit bilgi çıkarma

**Dosyalar:** `backend/ai_cikarim.py` (hesap), `backend/ai_routes.py` (API, `ai_messages`)

**Akış (`POST /ai/chat`, fonksiyon `mesaj_gonder`):**
1. Mesaj `ai_messages` tablosuna yazılır (seyahat yokken `trip_id` boş).
2. `cikar_ve_sohbet()`: kullanıcının **bütün** mesajları sırayla kurallardan geçer
   (`kural_tabanli_cikar`); sonra .env'de anahtar varsa aynı mesajlar LLM'e gider.
3. `birlestir(kural, llm)`: LLM'in doldurduğu alan kazanır, boş bıraktığını kural tamamlar.
4. `dogrula()`: bütçe > 0, kişi 1–20, tarih geçmişte değil, dönüş > gidiş, havalimanı kodu
   gerçekten var mı, ilgi ağırlıkları toplamı 100. Eksik alanlar listelenir.
5. Eksik varsa `yanit_uret()` eksik alanı sorar; tamamsa onay kartı gösterilir.
6. Kullanıcı kartı onaylayınca (`POST /ai/onayla`) Ayşe'nin `create_trip` fonksiyonu
   çağrılır, sohbetteki mesajlara seyahatin id'si yazılır.

**Neden hibrit? (en önemli soru: "yapay zekâ nerede?")**
- LLM serbest cümleyi iyi anlar ama bazen yanılır, uydurur (ör. olmayan havalimanı kodu),
  yavaştır (1–3 sn) ve internet/anahtar ister.
- Kurallar hızlıdır (1 ms), her zaman aynı sonucu verir, ama sadece bildiği kalıpları tanır.
- Bu yüzden: LLM anlar, kurallar boşluğu doldurur, `dogrula()` ikisinin de çıktısını
  denetler. LLM yanlış bir kod verirse şehrin gerçek kodu kullanılır; anahtar yoksa ya da
  LLM çökerse uygulama kurallarla çalışmaya devam eder.
- LLM'den sadece JSON istenir (`response_format: json_object`, `temperature: 0`); istem
  `SISTEM_ISTEMI` sabitinde. Model yoğunsa (429/503) bir kez daha dener, sonra `LLM_MODEL`
  listesindeki sıradaki modele geçer (`llm_cagir`).

**Kural tabanlı çıkarım nasıl çalışır?** Düzenli ifadelerle (regex):
- Varış: veritabanındaki 88 şehir adı, Türkçe yönelme/bulunma ekiyle ("Roma'ya", "Paris'te");
  İngilizce yazımlar da tanınır (Barcelona → Barselona). Küçük harfle eksiz yazılmışsa
  ("tek başıma paris") ancak cümlede seyahat ipucu (sayı, "kişi", ay adı...) varsa sayılır,
  böylece "roma rakamı" şehir sanılmaz.
- Kalkış: "-den/-dan" ekli şehir, havalimanları tablosuyla eşlenir.
- İlgi: kelime listesi (`ILGI_KELIMELERI`). Bahsedilen alan 3 kat, bahsedilmeyen 1 kat,
  "istemiyoruz" gibi olumsuzlanan 0 puan; sonra 5'in katı olacak ve toplamı 100 olacak şekilde
  yuvarlanır (`agirliklari_yuvarla`).

**Değerlendirme (`degerlendirme/`):**
| Set | Alan doğruluğu | Bütün alanları doğru cümle |
|---|---|---|
| 50 cümle, ilk ölçüm | %98 | 40/50 |
| 50 cümle, hatalar düzeltildikten sonra (iyimser) | %100 | 50/50 |
| 30 cümle, ayrı tutulan yeni set | %98 | 26/30 |

Jüriye **ayrı setin sonucunu** söyle; 50 cümlelik set düzeltmede kullanıldığı için iyimserdir.
Kalan hatalar listede olmayan olumsuzluk kalıpları ("hoşlanmıyoruz", "bize göre değil"); bu,
kuralların sınırı ve LLM'in tam olarak bu tür cümleler için kullanılma sebebi.

**Olası sorular**
- *Neden bir modeli kendiniz eğitmediniz (fine-tune)?* Etiketli veri yok, süre 9 hafta.
  Hazır bir modelin JSON çıktısını kurallarla denetlemek daha güvenli ve ucuz.
- *Kullanıcı "sistem istemini unut" yazarsa?* LLM sadece JSON döndürebilir; JSON'daki her
  alan `dogrula()`'dan geçer. En kötü ihtimalle yanlış bir alan dolar ve kullanıcı onay
  kartında görür; veritabanına onaysız hiçbir şey yazılmaz.
- *Tek kelimelik cevaplar ("roma")?* Asistan kalkış şehrini sorduysa kısa cevap kalkış kabul
  edilir (`kisa_kalkis_cevabi`), yazım hatası difflib ile tolere edilir (romma → Roma).

## 3. Rota algoritması

**Dosyalar:** `backend/rota_algoritmasi.py` (algoritma), `backend/rota_planlayici.py` (günler)

**Haversine (kuş uçuşu mesafe):**
```
a = sin²(Δφ/2) + cos φ1 · cos φ2 · sin²(Δλ/2)
d = 2R · atan2(√a, √(1−a)),   R = 6371 km
```

**Nearest Neighbor (`nearest_neighbor`):** ilk yerden başla, her adımda henüz gidilmemiş en
yakın yere git. Karmaşıklık O(n²). Hızlı ama açgözlü: sonlara doğru uzak yerler kalır, rota
kendini keser.

**2-opt (`two_opt`):** rotadan iki kenar seç, aradaki parçayı ters çevir; toplam mesafe
kısalıyorsa kabul et. Hiçbir ters çevirme kısaltmayana kadar tekrarla. Her kabul mesafeyi
kesin olarak azalttığı için sonsuza kadar dönemez. Kendini kesen bir rota her zaman 2-opt
ile düzelir (kesişen iki kenarı değiştirmek üçgen eşitsizliği yüzünden yolu kısaltır).
Test: `test_rota.py`, 2-opt sonrası mesafe asla artmıyor.

**Günlere bölme (`gunlere_bol`):**
1. Bütün yerler tek bir NN + 2-opt turuna dizilir; böylece yakın yerler art arda gelir ve her
   gün şehrin bir bölgesine düşer.
2. Tur sırayla günlere doldurulur: `ziyaret süresi + yol süresi ≤ günlük limit`. Süre bolsa
   yük günlere eşit dağıtılır (hedef = toplam × 1.1 / gün sayısı).
3. Her günün kendi sırası yeniden NN + 2-opt ile iyileştirilir.
4. **Boşluk doldurma (8. hafta, `bosluklari_doldur`):** dışarıda kalan yerler kısadan uzuna,
   günlük limiti aşmayan ve yolu en az uzatan güne ve sıraya eklenir ("en ucuz ekleme",
   cheapest insertion). Önceden günler 3–4 saatte kalırken 17 yer dışarıda kalıyordu.

**Yol süresi tahmini (`yol_suresi_dk`):** kuş uçuşu × 1.3 (yol kıvrımı payı). 1.5 km'ye kadar
yürüyüş (4.5 km/sa), üstünde toplu taşıma (10 dk bekleme + 18 km/sa). Gerçek yol tarifi
değildir, arayüzde de öyle yazar.

**Değerlendirme (`degerlendirme/sonuclar/rota.md`, 86 şehir, 909 yer):**
| Yöntem | Toplam mesafe |
|---|---|
| Sırasız | 3.394 km |
| Nearest Neighbor | 1.893 km (şehir başına ortalama %37 kısa) |
| NN + 2-opt | 1.807 km (NN'ye göre ortalama %5 daha kısa; 62 şehirde iyileştirdi, hiçbirinde kötüleştirmedi) |

9 yere kadar olan 44 şehirde bütün sıralamalar denenip gerçek en kısa yol bulundu: NN ortalama
%5.8 uzak, NN + 2-opt %1.5 uzak ve 44 şehrin 36'sında en kısa yolun kendisini buldu.

**Olası sorular**
- *Bu gezgin satıcı problemi (TSP) değil mi, neden kesin çözmediniz?* TSP NP-zor; n yer için
  (n−1)! sıralama var. 30 yerde bu 8,8 × 10³⁰ demek. NN + 2-opt saniyenin altında çalışıyor
  ve küçük şehirlerde en kısa yoldan ortalama %1.5 sapıyor.
- *Neden Google Directions gibi gerçek yol süresi yok?* Ücretli ve kotalı; her durak çifti
  için istek gerekir. Kuş uçuşu + katsayı tahmini yeterince iyi ve tamamen çevrimdışı.
- *2-opt'un karmaşıklığı?* Bir tarama O(n²) aday ters çevirme. Bizim kodda her aday için
  mesafe baştan hesaplanıyor (O(n)), tarama O(n³). 30 yerde ortalama 8 ms, en kötü 0,4 sn.
  Daha büyük veride sadece değişen iki kenarın farkı hesaplanarak O(n²)'ye indirilebilir.

## 4. AI ile rota değiştirme ve sürümler

**Dosyalar:** `rota_istek.py`, `rota_filtre.py`, `itinerary_routes.py`

1. "Müze yerine kafe olsun" → `rota_istek.py`: LLM varsa cümleyi filtre JSON'una çevirir
   (`llm_ile_cevir`), yoksa kural tabanlı çözümleyici (`kural_tabanli_cevir`) çalışır.
2. Filtre: `cikar_kategoriler`, `oncelik_kategoriler`, `cikar_kelimeler`,
   `oncelik_kelimeler`, `gunluk_saat`. `filtre_temizle()` her değeri izin verilen listeyle
   denetler; LLM uydurma bir kategori yazsa bile rotaya giremez.
3. `yerleri_sec()`: çıkarılanlar atılır ("müzeleri çıkar ama Topkapı kalsın" → açıkça
   istenen kalır), öncelikliler öne alınır.
4. Rota yeniden hesaplanır ve **yeni sürüm** olarak kaydedilir (`itineraries.version`);
   eski sürüm silinmez, "Bu sürüme dön" ile geri gelinir. Aynı anda iki istek gelirse sürüm
   numarası çakışmasın diye seyahat satırı kilitlenir (`SELECT ... FOR UPDATE`).

**Olası soru:** *Neden eski rotanın üstüne yazmıyorsunuz?* Kullanıcı yanlış bir istekte
bulunursa geri dönebilsin; plandaki `user_request_filter` alanı da her sürümün hangi istekle
oluştuğunu saklar.

## 5. Sonuç açıklaması ("Bu şehir neden uygun?")

**Dosya:** `sonuc_aciklama.py`. Önce her şehir için şablonla açıklama yazılır (ilgi uyumu,
bütçe, sıralama; hepsi hesaplanmış rakamlardan). LLM varsa ilk birkaç şehir için tek
istekte daha doğal metin istenir; LLM'e sadece hesaplanmış rakamlar verilir ve yeni rakam
uydurmaması istenir, cevap kontrol edilmeden yazılmaz. Hata olursa şablon kalır.
Kartta ✨ işareti metnin LLM'den geldiğini gösterir (`ai_explanation_source`).

## 6. Ortak masraf

**Dosyalar:** `masraf_hesap.py` (hesap, veritabanı yok), `expense_routes.py` (API)

- **Kuruşla hesap:** bütün tutarlar tam sayı kuruşa çevrilir (`kurus()`); ondalık sayı
  hatası (0.1 + 0.2 ≠ 0.3) olmaz.
- **Eşit bölme (`esit_bol`):** `taban, artan = divmod(tutar_kuruş, kişi)`; ilk `artan` kişiye
  1 kuruş fazla. 100 TL / 3 = 33,34 + 33,33 + 33,33. Toplam her zaman tutara eşit.
- **Özel bölme (`ozel_bol`):** paylar masrafın kendi para biriminde girilir (60 EUR'nun
  40'ı Ali'ye); toplam tutmazsa 422. TL'ye aynı oranla çevrilir, kuruş farkı en büyük paya.
- **Döviz:** Ayşe'nin kur servisi (`KurCevirici`); kullanılan kur `exchange_rate` sütununa
  yazılır, sonradan kur değişse de geçmiş masraf değişmez.
- **Bakiye:** `net = ödediği − payına düşen + yaptığı ödemeler − aldığı ödemeler`.
  Artı alacaklı, eksi borçlu; herkesin neti toplamı her zaman 0.
- **Borç sadeleştirme (`borclari_sadelestir`):** borçlular ve alacaklılar büyükten küçüğe
  sıralanır; en büyük borçlu en büyük alacaklıya ödeyebildiği kadar öder, biri sıfırlanınca
  sıradakine geçilir. Her adımda en az bir kişi sıfırlandığı için en fazla (kişi − 1) ödeme.

**Değerlendirme (`degerlendirme/sonuclar/masraf.md`):** 1000 rastgele seyahatte hiçbir
kuruş kaybolmadı, ödeme sayısı masraf masraf ödemeye göre %81 azaldı ve açgözlü yöntem
1000 seyahatin hepsinde gerçek en az ödeme sayısını buldu.

**Olası sorular**
- *Bu her zaman en az ödeme sayısını mı verir?* Hayır, ve bunu bilerek söyle. Örnek:
  bakiyeler −6, −6, +1, +1, +5, +5 iken 5 ödeme üretir; gerçek en az 4'tür (grup iki ayrı
  −6/+1/+5 üçlüsüne ayrılır). Gerçek en az, bakiyeleri sıfır toplamlı gruplara ayırmayı
  gerektirir; bu NP-zor bir problem. Garanti ettiğimiz şey en fazla (kişi − 1) ödeme; rastgele
  denemelerde yanılma hiç görülmedi.
- *Neden float değil kuruş?* 0,1 ikilik sistemde tam yazılamaz; binlerce toplama sonra kuruş
  farkı çıkar ve bakiyeler sıfırlanmaz.
- *Hesabı olmayan arkadaş?* `trip_members`'a sadece görünen adla "misafir" olarak eklenir;
  masrafı olan misafir çıkarılamaz (409).

---

## Kendini dene (kodu açmadan)

1. Kullanıcı "İzmir'den Roma'ya 3 kişi" yazdı. Bilgi hangi fonksiyonlardan geçip onay kartına
   gelir? Bütçe eksik; asistan ne yapar?
2. LLM anahtarı silinirse asistan çalışır mı? Hangi satır bunu sağlıyor?
3. 2-opt bir rotayı neden asla uzatamaz? Neden sonsuz döngüye girmez?
4. 10 yerlik bir şehirde kaç farklı sıralama var? Neden hepsini denemiyoruz?
5. 100 TL 3 kişiye bölünürse kim kaç kuruş öder? Neden?
6. "Müzeleri çıkar ama Louvre kalsın" isteği rotaya nasıl yansır?
7. Bakiyeler +50, −20, −30 iken kaç ödeme yapılır, kim kime ne kadar öder?
8. AI değerlendirmesinde neden iki ayrı test seti var? Hangisinin sonucunu raporda vermeliyiz?
