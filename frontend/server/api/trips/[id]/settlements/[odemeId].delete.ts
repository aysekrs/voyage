import { getRouterParam } from 'h3'

// 7. hafta (Kişi B): "ödendi" işaretini geri al
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz seyahat ID.')
  const odemeId = sayiParametresi(getRouterParam(event, 'odemeId'), 'Geçersiz ödeme ID.')
  return apiProxy(event, `/trips/${id}/settlements/${odemeId}`, 'DELETE', 'Ödeme geri alınamadı.')
})
