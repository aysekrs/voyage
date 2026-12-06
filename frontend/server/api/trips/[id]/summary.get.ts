import { getRouterParam } from 'h3'

// Yazdırılabilir seyahat özeti için toplu bilgi
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz seyahat ID.')
  return apiProxy(event, `/trips/${id}/summary`, 'GET', 'Seyahat özeti alınamadı.')
})
