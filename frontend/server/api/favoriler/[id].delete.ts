import { getRouterParam } from 'h3'

// Şehri favorilerden çıkar
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz şehir ID.')
  return apiProxy(event, `/favorites/${id}`, 'DELETE', 'Favorilerden çıkarılamadı.')
})
