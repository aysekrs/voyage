import { getRouterParam } from 'h3'

// 7. hafta (Kişi B): masraf ekle
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz seyahat ID.')
  return apiProxy(event, `/trips/${id}/expenses`, 'POST', 'Masraf eklenemedi.')
})
