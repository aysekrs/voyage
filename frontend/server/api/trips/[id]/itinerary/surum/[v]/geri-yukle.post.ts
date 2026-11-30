import { createError, getRouterParam } from 'h3'

// 6. hafta (Kişi B): eski bir rota sürümüne dön (yeni sürüm olarak)
export default defineEventHandler(event => {
  const v = getRouterParam(event, 'v')
  if (!v || !/^[1-9]\d*$/.test(v)) {
    throw createError({ statusCode: 400, message: 'Geçersiz sürüm.' })
  }
  return tripProxy(event, `itinerary/surum/${v}/geri-yukle`, 'POST', 'Sürüm geri yüklenemedi.')
})
