import { getRouterParam } from 'h3'

// 7. hafta (Kişi B): masrafı düzenle
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz seyahat ID.')
  const masrafId = sayiParametresi(getRouterParam(event, 'masrafId'), 'Geçersiz masraf ID.')
  return apiProxy(event, `/trips/${id}/expenses/${masrafId}`, 'PUT', 'Masraf güncellenemedi.')
})
