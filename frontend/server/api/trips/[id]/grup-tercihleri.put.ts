import { getRouterParam } from 'h3'

// 9. hafta (Ayşe): bir üyenin ilgi tercihini kaydet
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz seyahat ID.')
  return apiProxy(event, `/trips/${id}/grup-tercihleri`, 'PUT', 'Tercih kaydedilemedi.')
})
