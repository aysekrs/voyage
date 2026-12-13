import { getRouterParam } from 'h3'

// 9. hafta (Ayşe): grup uzlaştırıcı - üyeler ve ilgi tercihleri
export default defineEventHandler(event => {
  const id = sayiParametresi(getRouterParam(event, 'id'), 'Geçersiz seyahat ID.')
  return apiProxy(event, `/trips/${id}/grup-tercihleri`, 'GET', 'Grup tercihleri alınamadı.')
})
