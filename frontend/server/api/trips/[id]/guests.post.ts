import { getRouterParam } from 'h3'

// 7. hafta (Kişi B): hesabı olmayan arkadaşı sadece adıyla ekle
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz seyahat ID.')
  return apiProxy(event, `/trips/${id}/guests`, 'POST', 'Kişi eklenemedi.')
})
