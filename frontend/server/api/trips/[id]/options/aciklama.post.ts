// 6. hafta (Kişi B): şehir önerilerinin "neden uygun?" açıklamalarını AI ile yenile
export default defineEventHandler(event =>
  tripProxy(event, 'options/aciklama', 'POST', 'Açıklamalar alınamadı.', 45000))
