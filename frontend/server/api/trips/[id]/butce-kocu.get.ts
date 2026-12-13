// 9. hafta (Ayşe): bütçe koçu. LLM'e gidebildiği için süre uzun tutuldu.
export default defineEventHandler(event =>
  tripProxy(event, 'butce-kocu', 'GET', 'Bütçe koçu şu an cevap veremedi.', 30000)
)
