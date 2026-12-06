import { getQuery } from 'h3'

// 8. hafta: tarayıcı backend'e (localhost:8000) doğrudan gitmesin; canlıda
// backend dışarıya açık olmayacak. Sorgu parametreleri aynen iletilir.
export default defineEventHandler(event => {
  const sorgu = new URLSearchParams(getQuery(event) as Record<string, string>).toString()
  return apiProxy(event, `/external/flights/real?${sorgu}`, 'GET', 'Uçuş servisi yanıt vermedi.', false)
})
