<script setup lang="ts">
// Yazdırılabilir seyahat özeti: seyahat bilgileri, seçilen şehrin maliyeti,
// kaydedilen uçuş/otel, kişiler ve gün gün rota. "Yazdır" -> tarayıcının
// yazdırma penceresi (PDF olarak kaydet de seçilebilir).
interface Ozet {
  trip: {
    id: number
    title: string
    destination: string | null
    country: string | null
    selected_destination_id: number | null
    start_date: string
    end_date: string
    origin_city: string | null
    origin_airport_code: string | null
    budget_try: number | string | null
    people_count: number | null
    status: string
  }
  option: Record<string, any> | null
  flights: {
    direction: 'outbound' | 'return'
    airline: string | null
    from_airport: string | null
    to_airport: string | null
    departure_time: string | null
    arrival_time: string | null
    price_per_person: number | string | null
    currency: string | null
  }[]
  accommodation: {
    hotel_name: string
    stars: number | null
    nightly_price: number | string | null
    currency: string | null
  } | null
  members: { email: string | null, role: string, display_name: string | null, is_guest: boolean }[]
}

interface RotaGunu {
  day: number
  total_minutes: number
  places: { place_id: number, name: string, visit_minutes: number }[]
}

const route = useRoute()
const tripId = Number(route.params.id)
const { kullanici, yenile } = useKullanici()

const ozet = ref<Ozet | null>(null)
const rota = ref<RotaGunu[]>([])
const hata = ref('')
const yukleniyor = ref(true)

const KALEMLER = [
  { anahtar: 'flight_cost', ad: 'Uçuş' },
  { anahtar: 'accommodation_cost', ad: 'Konaklama' },
  { anahtar: 'food_cost', ad: 'Yemek' },
  { anahtar: 'activity_cost', ad: 'Aktivite' },
  { anahtar: 'local_transport_cost', ad: 'Şehir içi ulaşım' }
]

const DURUMLAR: Record<string, string> = { taslak: 'Taslak', planlandı: 'Planlandı', tamamlandı: 'Tamamlandı' }

function para(deger: number | string | null | undefined, birim = 'TRY') {
  if (deger === null || deger === undefined || deger === '') return '—'
  try {
    return new Intl.NumberFormat('tr-TR', { style: 'currency', currency: birim || 'TRY', maximumFractionDigits: 0 })
      .format(Number(deger))
  } catch {
    return `${deger} ${birim}`
  }
}

function tarih(t: string | null | undefined, saatli = false) {
  if (!t) return '—'
  const d = new Date(saatli ? t : `${t.slice(0, 10)}T12:00:00`)
  return new Intl.DateTimeFormat('tr-TR', saatli
    ? { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }
    : { day: 'numeric', month: 'long', year: 'numeric' }).format(d)
}

function sure(dk: number) {
  const s = Math.floor(dk / 60)
  const k = dk % 60
  return s ? (k ? `${s} sa ${k} dk` : `${s} sa`) : `${k} dk`
}

const gece = computed(() => {
  if (!ozet.value) return 0
  const t = ozet.value.trip
  return Math.max(0, Math.round((Date.parse(t.end_date.slice(0, 10)) - Date.parse(t.start_date.slice(0, 10))) / 86400000))
})

const gidis = computed(() => ozet.value?.flights.find(f => f.direction === 'outbound'))
const donus = computed(() => ozet.value?.flights.find(f => f.direction === 'return'))

onMounted(async () => {
  if (!(kullanici.value ?? (await yenile()))) {
    await navigateTo({ path: '/login', query: { redirect: route.fullPath } })
    return
  }
  if (!Number.isInteger(tripId) || tripId < 1) {
    showError({ statusCode: 404, statusMessage: 'Böyle bir seyahat bulunamadı.' })
    return
  }
  try {
    ozet.value = await $fetch<Ozet>(`/api/trips/${tripId}/summary`)
    if (ozet.value.trip.selected_destination_id) {
      try {
        const r = await $fetch<any>(`/api/trips/${tripId}/itinerary`)
        if (r?.itinerary && !r.outdated) rota.value = r.itinerary.itinerary ?? []
      } catch {
        // rota yoksa bölüm gösterilmez
      }
    }
  } catch (e: any) {
    if ((e?.statusCode ?? e?.status) === 404) {
      showError({ statusCode: 404, statusMessage: 'Böyle bir seyahat bulunamadı ya da sana ait değil.' })
      return
    }
    hata.value = e?.data?.message || 'Özet alınamadı.'
  } finally {
    yukleniyor.value = false
  }
})

function yazdir() {
  window.print()
}

useHead(() => ({ title: ozet.value ? `${ozet.value.trip.title} · Özet · VoyageAI` : 'Seyahat özeti · VoyageAI' }))
</script>

<template>
  <div class="kap ozet-sayfa">
    <div class="araclar yazdirma-gizle">
      <NuxtLink :to="`/seyahatler/${tripId}`" class="geri">← Seyahate dön</NuxtLink>
      <button v-if="ozet" type="button" class="v-buton" @click="yazdir">🖨 Yazdır / PDF kaydet</button>
    </div>

    <div v-if="yukleniyor" class="v-iskelet iskelet" />
    <p v-else-if="hata" class="v-hata">{{ hata }}</p>

    <article v-else-if="ozet" class="belge">
      <header class="belge-ust">
        <div>
          <span class="v-ust-yazi">VoyageAI · Seyahat özeti</span>
          <h1>{{ ozet.trip.title }}</h1>
          <p class="rota-satiri">
            {{ ozet.trip.origin_city || '—' }} ({{ ozet.trip.origin_airport_code || '—' }})
            → <strong>{{ ozet.trip.destination || 'Şehir seçilmedi' }}</strong>
            <span v-if="ozet.trip.country">, {{ ozet.trip.country }}</span>
          </p>
        </div>
        <span class="durum">{{ DURUMLAR[ozet.trip.status] ?? ozet.trip.status }}</span>
      </header>

      <section class="bilgiler">
        <div><span>Tarihler</span><strong>{{ tarih(ozet.trip.start_date) }} – {{ tarih(ozet.trip.end_date) }}</strong><small>{{ gece + 1 }} gün, {{ gece }} gece</small></div>
        <div><span>Kişi</span><strong>{{ ozet.trip.people_count ?? '—' }}</strong></div>
        <div><span>Bütçe</span><strong>{{ para(ozet.trip.budget_try) }}</strong></div>
        <div v-if="ozet.option">
          <span>Tahmini toplam</span>
          <strong>{{ para(ozet.option.total_cost) }}</strong>
          <small :class="{ eksi: Number(ozet.option.remaining_budget) < 0 }">
            {{ Number(ozet.option.remaining_budget) >= 0 ? `${para(ozet.option.remaining_budget)} kalıyor` : `${para(-Number(ozet.option.remaining_budget))} aşıyor` }}
          </small>
        </div>
      </section>

      <section v-if="ozet.option" class="bolum">
        <h2>Maliyet dökümü</h2>
        <table>
          <tbody>
            <tr v-for="k in KALEMLER" :key="k.anahtar">
              <th scope="row">{{ k.ad }}</th>
              <td>{{ para(ozet.option[k.anahtar]) }}</td>
            </tr>
            <tr class="toplam">
              <th scope="row">Toplam</th>
              <td>{{ para(ozet.option.total_cost) }}</td>
            </tr>
          </tbody>
        </table>
        <p v-if="ozet.option.flight_source !== 'kayitli' || ozet.option.accommodation_source !== 'kayitli'" class="not">
          ≈ Kaydedilmiş uçuş/otel olmayan kalemler tahminidir.
        </p>
      </section>

      <section class="bolum iki">
        <div>
          <h2>Uçuşlar</h2>
          <p v-if="!gidis && !donus" class="not">Kaydedilmiş uçuş yok.</p>
          <dl v-for="u in [gidis, donus].filter(Boolean)" :key="u!.direction" class="kalem">
            <dt>{{ u!.direction === 'outbound' ? 'Gidiş' : 'Dönüş' }}</dt>
            <dd>
              <strong>{{ u!.from_airport || '—' }} → {{ u!.to_airport || '—' }}</strong>
              · {{ u!.airline || 'Havayolu belirtilmedi' }}<br>
              {{ tarih(u!.departure_time, true) }} · kişi başı {{ para(u!.price_per_person, u!.currency || 'TRY') }}
            </dd>
          </dl>
        </div>
        <div>
          <h2>Konaklama</h2>
          <p v-if="!ozet.accommodation" class="not">Kaydedilmiş otel yok.</p>
          <dl v-else class="kalem">
            <dt>Otel</dt>
            <dd>
              <strong>{{ ozet.accommodation.hotel_name }}</strong>
              <span v-if="ozet.accommodation.stars"> · {{ '★'.repeat(ozet.accommodation.stars) }}</span><br>
              Gecelik {{ para(ozet.accommodation.nightly_price, ozet.accommodation.currency || 'TRY') }}
            </dd>
          </dl>
        </div>
      </section>

      <section v-if="rota.length" class="bolum">
        <h2>Gün gün rota</h2>
        <ol class="gunler">
          <li v-for="g in rota" :key="g.day">
            <strong>{{ g.day }}. gün</strong>
            <span class="gun-sure">{{ sure(g.total_minutes) }}</span>
            <span class="yerler">{{ g.places.map(p => p.name).join(' → ') || 'Serbest gün' }}</span>
          </li>
        </ol>
      </section>

      <section class="bolum">
        <h2>Kimler gidiyor?</h2>
        <p>{{ ozet.members.map(m => m.is_guest ? `${m.display_name} (misafir)` : m.role === 'owner' ? `${m.email} (sahip)` : m.email).join(', ') }}</p>
      </section>

      <footer class="belge-alt">VoyageAI · {{ tarih(new Date().toISOString().slice(0, 10)) }} tarihinde oluşturuldu</footer>
    </article>
  </div>
</template>

<style scoped>
.ozet-sayfa {
  max-width: 880px;
  padding-top: 24px;
}

.araclar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 18px;
}

.geri {
  color: var(--v-muted);
  font-size: 14px;
  font-weight: 700;
  text-decoration: none;
}

.iskelet {
  height: 600px;
  border-radius: 24px;
}

.belge {
  padding: clamp(24px, 4vw, 44px);
  border: 1px solid #eeecf4;
  border-radius: 24px;
  background: white;
}

.belge-ust {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 20px;
  border-bottom: 2px solid var(--v-ink);
}

h1 {
  margin: 6px 0 6px;
  font-family: var(--v-font-accent);
  font-size: clamp(28px, 4vw, 40px);
  font-weight: 400;
}

.rota-satiri {
  margin: 0;
  color: var(--v-muted);
}

.durum {
  padding: 5px 12px;
  border: 1px solid var(--v-line);
  border-radius: 999px;
  font-size: 13px;
  font-weight: 800;
  white-space: nowrap;
}

.bilgiler {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 16px;
  padding: 20px 0;
  border-bottom: 1px solid var(--v-line);
}

.bilgiler span,
.bilgiler small {
  display: block;
  color: var(--v-muted);
  font-size: 12px;
}

.bilgiler strong {
  font-size: 16px;
}

.eksi {
  color: var(--v-pink-deep) !important;
}

.bolum {
  padding: 20px 0;
  border-bottom: 1px solid var(--v-line);
  break-inside: avoid;
}

.bolum h2 {
  margin: 0 0 12px;
  font-size: 16px;
  font-weight: 800;
}

.iki {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
}

table {
  width: 100%;
  max-width: 420px;
  border-collapse: collapse;
  font-variant-numeric: tabular-nums;
}

th,
td {
  padding: 6px 0;
  border-bottom: 1px dashed var(--v-line);
}

th {
  color: var(--v-muted);
  font-weight: 600;
  text-align: left;
}

td {
  text-align: right;
}

.toplam th,
.toplam td {
  border-bottom: 0;
  color: var(--v-ink);
  font-weight: 800;
}

.not {
  margin: 8px 0 0;
  color: var(--v-muted);
  font-size: 13px;
}

.kalem {
  margin: 0 0 12px;
}

.kalem dt {
  color: var(--v-muted);
  font-size: 12px;
  font-weight: 700;
}

.kalem dd {
  margin: 2px 0 0;
  font-size: 14px;
  line-height: 1.5;
}

.gunler {
  display: grid;
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.gunler li {
  display: grid;
  grid-template-columns: 70px 80px 1fr;
  gap: 10px;
  font-size: 14px;
}

.gun-sure {
  color: var(--v-muted);
}

.belge-alt {
  padding-top: 18px;
  color: var(--v-soft);
  font-size: 12px;
}

@media (max-width: 640px) {
  .iki {
    grid-template-columns: 1fr;
  }

  .gunler li {
    grid-template-columns: 1fr;
    gap: 2px;
  }
}

@media print {
  .ozet-sayfa {
    max-width: none;
    padding: 0;
  }

  .belge {
    padding: 0;
    border: 0;
  }
}
</style>
