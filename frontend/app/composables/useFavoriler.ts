// Favori şehirler: Keşfet, şehir sayfası ve panel ortak kullanır.
// Giriş yapılmamışsa kalp tıklanınca giriş sayfasına gidilir.
export interface FavoriSehir {
  destination_id: number
  city: string
  country: string
}

export function useFavoriler() {
  const liste = useState<FavoriSehir[]>('favoriler', () => [])
  const yuklendi = useState<boolean>('favoriler-yuklendi', () => false)
  const { kullanici } = useKullanici()

  const idler = computed(() => new Set(liste.value.map(f => f.destination_id)))

  async function yukle(zorla = false) {
    if (!import.meta.client || (yuklendi.value && !zorla)) return
    try {
      liste.value = await $fetch<FavoriSehir[]>('/api/favoriler')
    } catch {
      liste.value = []
    } finally {
      yuklendi.value = true
    }
  }

  function favoriMi(id: number) {
    return idler.value.has(id)
  }

  async function degistir(sehir: { id: number, name: string, country: string }) {
    if (!kullanici.value) {
      await navigateTo({ path: '/login', query: { redirect: useRoute().fullPath } })
      return
    }
    const onceki = liste.value
    const ekle = !favoriMi(sehir.id)
    // İyimser güncelleme: kalp hemen değişir, hata olursa geri alınır
    liste.value = ekle
      ? [{ destination_id: sehir.id, city: sehir.name, country: sehir.country }, ...onceki]
      : onceki.filter(f => f.destination_id !== sehir.id)
    try {
      await $fetch(`/api/favoriler/${sehir.id}`, { method: ekle ? 'POST' : 'DELETE' })
    } catch {
      liste.value = onceki
    }
  }

  return { liste, yukle, favoriMi, degistir }
}
