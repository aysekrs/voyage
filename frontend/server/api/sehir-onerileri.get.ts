import { getQuery } from 'h3'

// "Bana öner" sayfası (Kişi B'nin OneriPaneli): ilgi alanına göre şehir önerileri
export default defineEventHandler(event => {
  const sorgu = new URLSearchParams(getQuery(event) as Record<string, string>).toString()
  return apiProxy(event, `/recommendations?${sorgu}`, 'GET', 'Öneriler alınamadı.', false)
})
