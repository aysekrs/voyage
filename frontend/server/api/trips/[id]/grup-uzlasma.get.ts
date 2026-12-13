// 9. hafta (Ayşe): grup uzlaştırıcı sonucu. LLM'e gidebildiği için süre uzun tutuldu.
export default defineEventHandler(event =>
  tripProxy(event, 'grup-uzlasma', 'GET', 'Grup uzlaştırıcı şu an cevap veremedi.', 30000)
)
