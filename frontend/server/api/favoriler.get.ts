// Favori şehirlerim
export default defineEventHandler(event =>
  apiProxy(event, '/favorites', 'GET', 'Favoriler alınamadı.')
)
