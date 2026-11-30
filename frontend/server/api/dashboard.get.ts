import { createError, getCookie } from 'h3'

// 6. hafta: panel (yaklaşan ve geçmiş seyahatler)
export default defineEventHandler(async (event) => {
  const token = getCookie(event, 'voyage_session')

  if (!token) {
    throw createError({ statusCode: 401, message: 'Oturum açılmamış.' })
  }

  const target = process.env.FASTAPI_URL || 'http://127.0.0.1:8000'

  try {
    return await $fetch(`${target}/dashboard`, {
      headers: { cookie: `voyage_session=${encodeURIComponent(token)}` },
      retry: 0
    })
  } catch (err: any) {
    throw createError({
      statusCode: err?.statusCode || err?.status || 502,
      message: fastapiHataMesaji(err, 'Panel bilgileri alınamadı.')
    })
  }
})
