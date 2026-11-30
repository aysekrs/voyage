import { getRouterParam } from 'h3'

// Seyahatteki kişiler
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz seyahat ID.')
  return apiProxy(event, `/trips/${id}/members`, 'GET', 'Katılımcılar alınamadı.')
})
