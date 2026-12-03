import { createError, getQuery } from 'h3'

// Şehir haritasındaki konumlar (Kişi B'nin /map/places uç noktası, ana backend'de 8000)
export default defineEventHandler(event => {
  const id = String(getQuery(event).city_id ?? '')
  if (!/^[1-9]\d*$/.test(id)) {
    throw createError({ statusCode: 400, message: 'Geçersiz şehir ID.' })
  }
  return apiProxy(event, `/map/places?city_id=${id}`, 'GET', 'Harita verileri alınamadı.', false)
})
