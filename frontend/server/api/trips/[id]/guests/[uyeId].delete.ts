import { getRouterParam } from 'h3'

// 7. hafta (Kişi B): misafiri çıkar (masrafı yoksa)
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz seyahat ID.')
  const uyeId = sayiParametresi(getRouterParam(event, 'uyeId'), 'Geçersiz kişi ID.')
  return apiProxy(event, `/trips/${id}/guests/${uyeId}`, 'DELETE', 'Kişi çıkarılamadı.')
})
