import { createError, getRouterParam } from 'h3'

// Şehir bilgisi (havalimanı kodu dahil). Tarayıcı backend'e doğrudan değil,
// Nuxt sunucusu üzerinden gider; böylece CORS/port farkı sorun çıkarmaz.
export default defineEventHandler(async event => {
  const id = getRouterParam(event, 'id')
  if (!id || !/^[1-9]\d*$/.test(id)) {
    throw createError({ statusCode: 400, message: 'Geçersiz şehir ID.' })
  }
  const target = process.env.FASTAPI_URL || 'http://127.0.0.1:8000'
  try {
    return await $fetch(`${target}/destinations/${id}`, { retry: 0, timeout: 10000 })
  } catch (err: any) {
    throw createError({
      statusCode: err?.statusCode || err?.status || 502,
      message: fastapiHataMesaji(err, 'Şehir bilgisi alınamadı.')
    })
  }
})
