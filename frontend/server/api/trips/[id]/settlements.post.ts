import { getRouterParam } from 'h3'

// 7. hafta (Kişi B): borcu "ödendi" işaretle
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz seyahat ID.')
  return apiProxy(event, `/trips/${id}/settlements`, 'POST', 'Ödeme kaydedilemedi.')
})
