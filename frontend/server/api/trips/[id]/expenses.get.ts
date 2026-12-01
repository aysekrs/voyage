import { getRouterParam } from 'h3'

// 7. hafta (Kişi B): seyahatin masrafları, kişiler, bakiyeler ve "kim kime ne kadar"
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz seyahat ID.')
  return apiProxy(event, `/trips/${id}/expenses`, 'GET', 'Masraflar alınamadı.')
})
