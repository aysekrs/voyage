// 6. hafta: seyahat durumunu elle değiştir (taslak / planlandı / tamamlandı)
export default defineEventHandler(event => tripProxy(event, 'status', 'PATCH', 'Durum değiştirilemedi.'))
