import { getRouterParam } from 'h3'

// Seyahate e-posta ile kişi ekle (sadece sahip)
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz seyahat ID.')
  return apiProxy(event, `/trips/${id}/members`, 'POST', 'Kişi eklenemedi.')
})
