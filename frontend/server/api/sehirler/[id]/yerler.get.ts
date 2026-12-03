import { getRouterParam } from 'h3'

// Şehirdeki gezilecek yerler (şehir sayfası)
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz şehir ID.')
  return apiProxy(event, `/destinations/${id}/places`, 'GET', 'Yerler alınamadı.', false)
})
