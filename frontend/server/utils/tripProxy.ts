import { createError, getCookie, getHeader, getQuery, getRequestURL, getRouterParam, readBody, type H3Event } from 'h3'

// 6. hafta (Kişi B): /trips/{id}/... isteklerini oturum çereziyle FastAPI'ye aktarır.
// altYol: seyahat id'sinden sonraki kısım, örn. 'itinerary' ya da 'itinerary/istek'
export async function tripProxy(
  event: H3Event,
  altYol: string,
  method: 'GET' | 'POST' | 'PATCH',
  varsayilanHata: string,
  zamanAsimi = 20000
) {
  if (method !== 'GET') {
    const origin = getHeader(event, 'origin')
    if (origin && new URL(origin).origin !== getRequestURL(event).origin) {
      throw createError({ statusCode: 403, message: 'Geçersiz istek kaynağı.' })
    }
  }
  const token = getCookie(event, 'voyage_session')
  if (!token) {
    throw createError({ statusCode: 401, message: 'Oturum açılmamış.' })
  }
  const id = getRouterParam(event, 'id')
  if (!id || !/^[1-9]\d*$/.test(id)) {
    throw createError({ statusCode: 400, message: 'Geçersiz seyahat ID.' })
  }
  // Sadece bilinen sorgu parametresi (sürüm numarası) aktarılır
  const sorgu: Record<string, string> = {}
  const surum = getQuery(event).version
  if (typeof surum === 'string' && /^[1-9]\d*$/.test(surum)) sorgu.version = surum

  const target = process.env.FASTAPI_URL || 'http://127.0.0.1:8000'
  try {
    return await $fetch(`${target}/trips/${id}/${altYol}`, {
      method,
      query: sorgu,
      body: method !== 'GET' ? ((await readBody(event).catch(() => null)) ?? {}) : undefined,
      headers: { ...istemciBasligi(event), cookie: `voyage_session=${encodeURIComponent(token)}` },
      // AI isteği LLM'e gider; yoğunlukta yedek modele geçiş sürebilir
      timeout: zamanAsimi,
      retry: 0
    })
  } catch (err: any) {
    throw createError({
      statusCode: err?.statusCode || err?.status || 502,
      message: fastapiHataMesaji(err, varsayilanHata)
    })
  }
}
