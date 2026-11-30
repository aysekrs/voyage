// 6. hafta (Kişi B): "müze yerine kafe" gibi isteği AI ile rotaya uygula
export default defineEventHandler(event =>
  tripProxy(event, 'itinerary/istek', 'POST', 'Rota isteği uygulanamadı.', 45000))
