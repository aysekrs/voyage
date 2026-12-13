// 9. hafta: fişten masraf okuma (Nazlı'nın masraf modülü). Görüntü LLM'e gider; süre uzun tutuldu.
export default defineEventHandler(event =>
  tripProxy(event, 'expenses/fis-oku', 'POST', 'Fiş okunamadı.', 45000)
)
