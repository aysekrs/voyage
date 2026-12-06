import { createError, getCookie, getHeader, getRequestURL, readBody, type H3Event } from 'h3'

// Genel FastAPI aktarıcısı: oturum çerezi (varsa) ile isteği backend'e iletir.
// yol: FastAPI tarafındaki yol, örn. '/favorites' ya da '/trips/5/members'
export async function apiProxy(
  event: H3Event,
  yol: string,
  method: 'GET' | 'POST' | 'PUT' | 'DELETE',
  varsayilanHata: string,
  oturumGerekli = true
) {
  if (method !== 'GET') {
    // Başka sitelerden gelen istekleri reddet (CSRF koruması)
    const origin = getHeader(event, 'origin')
    if (origin && new URL(origin).origin !== getRequestURL(event).origin) {
      throw createError({ statusCode: 403, message: 'Geçersiz istek kaynağı.' })
    }
  }
  const token = getCookie(event, 'voyage_session')
  if (oturumGerekli && !token) {
    throw createError({ statusCode: 401, message: 'Oturum açılmamış.' })
  }
  const target = process.env.FASTAPI_URL || 'http://127.0.0.1:8000'
  try {
    return await $fetch(`${target}${yol}`, {
      method,
      body: method === 'POST' || method === 'PUT' ? ((await readBody(event).catch(() => null)) ?? {}) : undefined,
      headers: {
        ...istemciBasligi(event),
        ...(token ? { cookie: `voyage_session=${encodeURIComponent(token)}` } : {})
      },
      timeout: 15000,
      retry: 0
    })
  } catch (err: any) {
    throw createError({
      statusCode: err?.statusCode || err?.status || 502,
      message: fastapiHataMesaji(err, varsayilanHata)
    })
  }
}

// URL'deki sayısal parametreyi doğrular (1, 2, 3 ...)
export function sayiParametresi(deger: string | undefined, hata: string): string {
  if (!deger || !/^[1-9]\d*$/.test(deger)) {
    throw createError({ statusCode: 400, message: hata })
  }
  return deger
}
