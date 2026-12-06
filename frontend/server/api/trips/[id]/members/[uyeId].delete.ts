import { getRouterParam } from 'h3'

// Seyahatten kişi çıkar
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz seyahat ID.')
  const uyeId = sayiParametresi(getRouterParam(event, 'uyeId'), 'Geçersiz kullanıcı ID.')
  return apiProxy(event, `/trips/${id}/members/${uyeId}`, 'DELETE', 'Kişi çıkarılamadı.')
})
