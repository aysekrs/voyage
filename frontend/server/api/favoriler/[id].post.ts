import { getRouterParam } from 'h3'

// Şehri favorilere ekle
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz şehir ID.')
  return apiProxy(event, `/favorites/${id}`, 'POST', 'Favorilere eklenemedi.')
})
