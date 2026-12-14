# Arşiv: şehir ve yer verisinin hazırlanması (Nazlıcan Akpınar, 2–4. hafta)

Bu klasör uygulamanın çalışması için **gerekli değildir**. Şehir ve gezilecek yer verisinin
nasıl toplanıp doğrulandığını göstermek için saklanır. Uygulamanın kullandığı veri
`backend/veri/sehirler_tam.csv` ve `backend/veri/yerler_tam.csv` dosyalarındadır.

Betiklerin çoğu bir kez çalıştırılmak üzere yazıldı ve o günkü veritabanı yapısına göre
çalışır; bugünkü veritabanında olduğu gibi çalışmaları beklenmez.

## Veri nasıl hazırlandı?

1. **Aday toplama** (`yer_adaylarini_topla.py`, `yer_adaylarini_kontrol_et.py`, `ilk_10_*.py`,
   `voyageai_hafta2_veri_hazirlik.py`): her şehir için gezilecek yer adayları listelendi, önce
   10 yerlik bir denemeyle yöntem sınandı.
2. **Koordinat bulma** (`koordinat_toplu.py`, `geoapify_30_*.py`, `osm_30_*.py`, `koordinat_bul.py`):
   yerlerin konumu Geoapify ve OpenStreetMap (Nominatim) ile arandı. Bulunanlar doğrudan
   kullanılmadı, önce ayrı bir aday tablosuna yazıldı (`koordinat_adaylarini_kaydet.py`,
   `voyageai_adaylari_asamaya_al.py`).
3. **Doğrulama** (`koordinat_on_kontrol.py`, `koordinat_toplu_denetim.py`,
   `koordinat_266_ileri_denetim.py`, `voyageai_osm_*_kontrol.py`, `voyageai_kaynak_dogrulama.py`):
   iki aramanın sonucu ve resmi kaynaklar karşılaştırıldı; birbirini tutmayanlar elle incelendi
   (`*_inceleme*.csv`, `*_kontrol*.csv`).
4. **Aktarma** (`koordinat_genel_aktar.py`, `voyageai_266_onayli_aktar.py`,
   `voyageai_93_kaynak_uyumlu_aktar.py`, `voyageai_onayli_yerleri_yukle.py`): sadece elle
   onaylanmış kayıtlar ana tabloya aktarıldı. Her aktarma önce "deneme" modunda çalışır.
5. **Ziyaret süresi ve ücret** (`ziyaret_suresi_hazirla.py`, `ziyaret_sureleri_aktar.py`,
   `voyageai_34_sure_aktar.py`, `voyageai_ucret_kontrol.py`): yer türüne göre ziyaret süresi
   tahmini ve kaynaklı ücret kontrolü.
6. **Rota denemesi** (`hafta3_aday_rota_test.py`): 3. haftada rota algoritması aday
   koordinatlarla, veritabanını değiştirmeden denendi.

`VoyageAI_Kaynak_Kontrol_364.csv`, 9. haftadan önceki 364 yerin kaynak kontrol listesidir.
9. haftada eklenen 560 yerin konum kontrolü `backend/koordinat_dogrula.py` ile yapıldı.
