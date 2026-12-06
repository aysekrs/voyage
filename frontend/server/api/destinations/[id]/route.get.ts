import { createError, getQuery, getRouterParam } from 'h3'

// Şehir sayfasındaki rota paneli için: tarayıcı backend'e doğrudan değil,
// Nuxt sunucusu üzerinden gider (port/CORS farkı sorun çıkarmaz).
export default defineEventHandler(async event => {
  const id = getRouterParam(event, 'id')
  if (!id || !/^[1-9]\d*$/.test(id)) {
    throw createError({ statusCode: 400, message: 'Geçersiz şehir ID.' })
  }
  const q = getQuery(event)
  const days = Number(q.days ?? 3)
  const hours = Number(q.hours_per_day ?? 5)
  if (!Number.isInteger(days) || days < 1 || days > 7 || !Number.isInteger(hours) || hours < 1 || hours > 12) {
    throw createError({ statusCode: 400, message: 'Gün 1-7, günlük saat 1-12 arasında olmalı.' })
  }
  const target = process.env.FASTAPI_URL || 'http://127.0.0.1:8000'
  try {
    return await $fetch(`${target}/destinations/${id}/route`, {
      query: { days, hours_per_day: hours, include_candidates: q.include_candidates === 'true' },
      retry: 0,
      timeout: 20000
    })
  } catch (err: any) {
    throw createError({
      statusCode: err?.statusCode || err?.status || 502,
      message: fastapiHataMesaji(err, 'Rota oluşturulamadı.')
    })
  }
})
