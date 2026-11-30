import { getRouterParam } from 'h3'

// Şehrin orta noktası (hava durumu için)
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz şehir ID.')
  return apiProxy(event, `/explore/cities/${id}/center`, 'GET', 'Şehir konumu alınamadı.', false)
})
