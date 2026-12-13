
<script setup lang="ts">
import DurumSecici from './DurumSecici.vue'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import UcusSonuclari from './UcusSonuclari.vue'
import OtelSonuclari from './OtelSonuclari.vue'
import SehirOnerileri from './SehirOnerileri.vue'
import SeyahatRotasi from './SeyahatRotasi.vue'
import SeyahatMasraflari from './SeyahatMasraflari.vue'
import SeyahatDuzenle from './SeyahatDuzenle.vue'

interface SeyahatDetay {
  id: number
  title: string
  destination: string | null
  selected_destination_id: number | null
  start_date: string
  end_date: string
  origin_city: string | null
  origin_airport_code: string | null
  budget_try: number | string | null
  people_count: number | null
  status: string
  role: string
  created_at: string
}

const props = defineProps<{ tripId: number }>()
const emit = defineEmits<{ (e: 'kapat'): void }>()

const seyahat = ref<SeyahatDetay | null>(null)
const yukleniyor = ref(false)
const hata = ref('')

async function detayGetir(id: number) {
  yukleniyor.value = true
  hata.value = ''
  seyahat.value = null

  try {
    const response = await fetch(`/api/trips/${id}`, {
      credentials: 'include'
    })

    if (!response.ok) {
      throw new Error(
        response.status === 401
          ? 'Seyahat detaylarını görmek için giriş yapmalısınız.'
          : `Seyahat detayları alınamadı (${response.status}).`
      )
    }

    seyahat.value = await response.json()
  } catch (error) {
    hata.value = error instanceof Error
      ? error.message
      : 'Bir hata oluştu.'
  } finally {
    yukleniyor.value = false
  }
}

// Durum kodunu ekranda düzgün göster (6. haftadan beri taslak/planlandı/tamamlandı)
const DURUM_ADLARI: Record<string, string> = {
  taslak: 'Taslak',
  planlandı: 'Planlandı',
  tamamlandı: 'Tamamlandı'
}

const ROL_ADLARI: Record<string, string> = { owner: 'Sahip', member: 'Katılımcı' }

// Seçilen şehrin fotoğrafı (üst alanda)
const { fotolar, getir: fotoGetir } = useSehirFotografi()
const foto = computed(() =>
  seyahat.value?.selected_destination_id ? fotolar.value[seyahat.value.selected_destination_id] : undefined
)
watch(
  () => [seyahat.value?.selected_destination_id, seyahat.value?.destination] as const,
  ([id, ad]) => { if (id && ad) fotoGetir(id, ad) },
  { immediate: true }
)

function durumYaz(durum: string | null | undefined) {
  if (!durum) return '—'
  return DURUM_ADLARI[durum] ?? durum
}

function tarihFormatla(tarih: string | null | undefined) {
  if (!tarih) return '-'

  const [yil, ay, gun] = tarih.slice(0, 10).split('-')
  return `${gun}.${ay}.${yil}`
}

function butceFormatla(butce: number | string | null) {
  if (butce === null || butce === undefined || butce === '') {
    return 'Belirtilmedi'
  }

  const sayi = Number(butce)

  if (!Number.isFinite(sayi)) {
    return 'Belirtilmedi'
  }

  return new Intl.NumberFormat('tr-TR', {
    style: 'currency',
    currency: 'TRY',
    maximumFractionDigits: 2
  }).format(sayi)
}

const geceSayisi = computed(() => {
  if (!seyahat.value) return null

  const baslangic = Date.parse(
    `${seyahat.value.start_date.slice(0, 10)}T00:00:00Z`
  )

  const bitis = Date.parse(
    `${seyahat.value.end_date.slice(0, 10)}T00:00:00Z`
  )

  if (!Number.isFinite(baslangic) || !Number.isFinite(bitis)) {
    return null
  }

  const fark = Math.round(
    (bitis - baslangic) / (1000 * 60 * 60 * 24)
  )

  return fark >= 0 ? fark : null
})

// Sekmeler: şehir seçilmemişse "Şehir seç", seçilmişse "Uçuşlar" ile açılır
// (6. hafta: adresde ?sekme=rota varsa Rota sekmesi açılır)
type Sekme = 'sehir' | 'ucus' | 'otel' | 'rota' | 'masraf'
const sekme = ref<Sekme | null>(null)
const route = useRoute()

watch(seyahat, yeni => {
  if (yeni && sekme.value === null) {
    if (route.query.sekme === 'rota' && yeni.selected_destination_id) sekme.value = 'rota'
    else if (route.query.sekme === 'masraf') sekme.value = 'masraf'
    else sekme.value = yeni.selected_destination_id ? 'ucus' : 'sehir'
  }
})

// Asistan balonundan rota değiştirilince Rota sekmesine geç (harita orada yenilenir)
const rotaGuncellendi = useState<{ trip_id: number } | null>('rota-guncellendi', () => null)
watch(rotaGuncellendi, yeni => {
  if (yeni && yeni.trip_id === props.tripId && seyahat.value?.selected_destination_id) {
    sekme.value = 'rota'
  }
})

// Seyahati bu sayfadan düzenleme (bütçe, kişi, tarih...): açılır pencere
const duzenleAcik = ref(false)
const yenileme = ref(0) // artınca bütçe ve hava kartları yeniden yüklenir

function escIleKapat(e: KeyboardEvent) {
  if (e.key === 'Escape') duzenleAcik.value = false
}

watch(duzenleAcik, acik => {
  if (!import.meta.client) return
  document.body.style.overflow = acik ? 'hidden' : ''
  if (acik) window.addEventListener('keydown', escIleKapat)
  else window.removeEventListener('keydown', escIleKapat)
})

onBeforeUnmount(() => {
  if (!import.meta.client) return
  document.body.style.overflow = ''
  window.removeEventListener('keydown', escIleKapat)
})

async function duzenlemeSonrasi() {
  duzenleAcik.value = false
  try {
    const response = await fetch(`/api/trips/${props.tripId}`, { credentials: 'include' })
    if (response.ok) seyahat.value = await response.json()
  } catch {
    // kayıt zaten yapıldı; bir sonraki açılışta görünür
  }
  yenileme.value++
}

// Şehir önerilerinden biri seçilince detayı tazele ve uçuşlara geç
async function secimSonrasiYenile() {
  sekme.value = 'ucus'
  try {
    const response = await fetch(`/api/trips/${props.tripId}`, {
      credentials: 'include'
    })
    if (response.ok) seyahat.value = await response.json()
  } catch {
    // sessizce geç; seçim zaten kaydedildi
  }
}

watch(
  () => props.tripId,
  id => detayGetir(id),
  { immediate: true }
)
</script>

<template>
  <section class="trip-detail">

    <div v-if="yukleniyor" class="iskelet-alan" aria-busy="true" aria-label="Seyahat bilgileri yükleniyor">
      <div class="v-iskelet" style="height: 260px; border-radius: 22px" />
      <div class="iskelet-paneller">
        <div v-for="n in 3" :key="n" class="v-iskelet" style="height: 130px; border-radius: 24px" />
      </div>
    </div>

    <div v-else-if="hata" class="detail-state error-state">
      {{ hata }}
    </div>

    <template v-else-if="seyahat">
      <!-- Seyahat özeti -->
      <div class="detail-overview">
        <div class="overview-main">
          <span class="overview-eyebrow">
            SEYAHAT PLANIN
          </span>

          <h2>{{ seyahat.title }}</h2>

          <div class="overview-route">
            <div class="route-place">
              <span class="route-caption">NEREDEN</span>
              <strong>
                {{ seyahat.origin_city || 'Belirtilmedi' }}
              </strong>
              <span>{{ seyahat.origin_airport_code || '—' }}</span>
            </div>

            <div class="route-line" aria-hidden="true">
              <span class="route-circle"></span>
              <span class="route-dashes"></span>
              <span class="route-plane">✈</span>
              <span class="route-dashes"></span>
              <span class="route-circle"></span>
            </div>

            <div class="route-place">
              <span class="route-caption">NEREYE</span>
              <strong>{{ seyahat.destination || 'Henüz seçilmedi' }}</strong>
              <span>Varış noktası</span>
            </div>
          </div>

          <div class="overview-dates">
            <span>
              {{ tarihFormatla(seyahat.start_date) }}
              —
              {{ tarihFormatla(seyahat.end_date) }}
            </span>

            <span v-if="geceSayisi !== null" class="night-badge">
              {{ geceSayisi }} gece
            </span>
          </div>

          <!-- 6. hafta: seyahat durumu -->
          <DurumSecici
            class="overview-status"
            :trip-id="seyahat.id"
            :status="seyahat.status"
            :sehir-secili="!!seyahat.selected_destination_id"
            :is-owner="seyahat.role === 'owner'"
            @degisti="durum => { if (seyahat) seyahat.status = durum }"
          />
        </div>

        <div
          v-if="foto?.url"
          class="overview-decoration overview-photo"
          :style="{ backgroundImage: `url(${foto.url})` }"
          role="img"
          :aria-label="`${seyahat.destination} fotoğrafı`"
        />
        <div v-else class="overview-decoration" aria-hidden="true">
          <div class="decoration-sun"></div>
          <div class="decoration-hill hill-back"></div>
          <div class="decoration-hill hill-front"></div>
        </div>

        <div class="ust-butonlar yazdirma-gizle">
          <button
            v-if="seyahat.role === 'owner'"
            type="button"
            class="ozet-link"
            @click="duzenleAcik = true"
          >
            ✎ Düzenle
          </button>
          <NuxtLink :to="`/seyahatler/${seyahat.id}/ozet`" class="ozet-link">
            🖨 Özeti yazdır
          </NuxtLink>
        </div>
      </div>

      <!-- Seyahati düzenleme penceresi -->
      <Teleport to="body">
        <div v-if="duzenleAcik" class="duzenle-arka" @click.self="duzenleAcik = false">
          <div class="duzenle-pencere" role="dialog" aria-modal="true" aria-label="Seyahati düzenle">
            <SeyahatDuzenle
              :trip-id="seyahat.id"
              @kapat="duzenleAcik = false"
              @guncellendi="duzenlemeSonrasi"
            />
          </div>
        </div>
      </Teleport>

      <!-- Bilgi alanı -->
      <div class="detail-facts">
        <div class="fact">
          <span class="fact-icon fact-blue">₺</span>
          <div>
            <span class="fact-label">Toplam bütçe</span>
            <strong>{{ butceFormatla(seyahat.budget_try) }}</strong>
          </div>
        </div>

        <div class="fact">
          <span class="fact-icon fact-lilac">♙</span>
          <div>
            <span class="fact-label">Yolcu sayısı</span>
            <strong>
              {{ seyahat.people_count ?? 'Belirtilmedi' }}
            </strong>
          </div>
        </div>

        <div class="fact">
          <span class="fact-icon fact-pink">✓</span>
          <div>
            <span class="fact-label">Seyahat durumu</span>
            <strong>{{ durumYaz(seyahat.status) }}</strong>
          </div>
        </div>

        <div class="fact">
          <span class="fact-icon fact-blue">◷</span>
          <div>
            <span class="fact-label">Oluşturulma tarihi</span>
            <strong>
              {{ tarihFormatla(seyahat.created_at) }}
            </strong>
          </div>
        </div>
      </div>

      <!-- Bütçe, hava durumu ve kişiler -->
      <div class="detail-panels">
        <ButceGostergesi
          :key="`butce-${seyahat.selected_destination_id}-${sekme}-${yenileme}`"
          :trip-id="seyahat.id"
          :budget="seyahat.budget_try"
          :destination-id="seyahat.selected_destination_id"
          :duzenlenebilir="seyahat.role === 'owner'"
          @duzenle="duzenleAcik = true"
        />
        <HavaDurumu
          v-if="seyahat.selected_destination_id"
          :key="`hava-${seyahat.selected_destination_id}-${yenileme}`"
          :destination-id="seyahat.selected_destination_id"
          :start-date="seyahat.start_date"
          :end-date="seyahat.end_date"
        />
        <Katilimcilar :trip-id="seyahat.id" />
      </div>

      <div class="detail-role">
        <span>
          Seyahatteki rolün:
          <strong>
            {{ ROL_ADLARI[seyahat.role] ?? seyahat.role }}
          </strong>
        </span>
      </div>

      <!-- Sekmeler -->
      <nav class="sekmeler" aria-label="Seyahat adımları">
        <button
          type="button"
          class="sekme"
          :class="{ aktif: sekme === 'sehir' }"
          @click="sekme = 'sehir'"
        >
          <span class="sekme-no">1</span>
          {{ seyahat.selected_destination_id ? 'Şehri değiştir' : 'Şehir seç' }}
        </button>
        <button
          type="button"
          class="sekme"
          :class="{ aktif: sekme === 'ucus' }"
          @click="sekme = 'ucus'"
        >
          <span class="sekme-no">2</span>
          Uçuşlar
        </button>
        <button
          type="button"
          class="sekme"
          :class="{ aktif: sekme === 'otel' }"
          @click="sekme = 'otel'"
        >
          <span class="sekme-no">3</span>
          Konaklama
        </button>
        <button
          type="button"
          class="sekme"
          :class="{ aktif: sekme === 'rota' }"
          @click="sekme = 'rota'"
        >
          <span class="sekme-no">4</span>
          Rota
        </button>
        <button
          type="button"
          class="sekme"
          :class="{ aktif: sekme === 'masraf' }"
          @click="sekme = 'masraf'"
        >
          <span class="sekme-no">5</span>
          Masraflar
        </button>
      </nav>

      <!-- 5. Hafta: Şehir önerileri -->
      <div v-if="sekme === 'sehir'" class="detail-service">
        <div class="service-heading">
          <div>
            <span class="service-eyebrow">ÖNERİLER</span>
            <h3>Sana uygun şehirler</h3>
            <p>
              Toplam maliyeti, kalan bütçeyi ve ilgi alanlarına uyumu karşılaştır.
            </p>
          </div>

          <span class="service-mark" aria-hidden="true">★</span>
        </div>

        <div class="service-content">
          <SehirOnerileri
            :key="seyahat.id"
            :trip-id="seyahat.id"
            :is-owner="seyahat.role === 'owner'"
            @secildi="secimSonrasiYenile"
          />

          <!-- 9. hafta: önerilerden sonra bütçe koçu ve grup uzlaştırıcı -->
          <div class="ek-araclar">
            <ButceKocu :key="`koc-${seyahat.id}-${yenileme}`" :trip-id="seyahat.id" />
            <GrupUzlastirici :key="`grup-${seyahat.id}`" :trip-id="seyahat.id" />
          </div>
        </div>
      </div>

      <!-- Şehir seçilmeden uçuş/otel aranamaz -->
      <div
        v-if="(sekme === 'ucus' || sekme === 'otel' || sekme === 'rota') && !seyahat.selected_destination_id"
        class="sekme-uyari"
      >
        <p>{{ sekme === 'rota' ? 'Rota oluşturmak' : 'Uçuş ve otel aramak' }} için önce bir şehir seçmelisin.</p>
        <button type="button" class="v-buton" @click="sekme = 'sehir'">Şehir seç</button>
      </div>

      <!-- Uçuşlar -->
      <div v-if="sekme === 'ucus' && seyahat.selected_destination_id" class="detail-service">
        <div class="service-heading">
          <div>
            <span class="service-eyebrow">YOLCULUK</span>
            <h3>Uçuş seçenekleri</h3>
            <p>
              Uygun uçuşları incele ve seyahat planına ekle.
            </p>
          </div>

          <span class="service-mark" aria-hidden="true">✈</span>
        </div>

        <div class="service-content">
          <UcusSonuclari
            :key="`${seyahat.id}-${seyahat.selected_destination_id}`"
            :trip-id="seyahat.id"
            :destination-id="seyahat.selected_destination_id"
            :origin-airport="seyahat.origin_airport_code"
            :start-date="seyahat.start_date"
            :end-date="seyahat.end_date"
          />
        </div>
      </div>

      <!-- Oteller -->
      <div v-if="sekme === 'otel' && seyahat.selected_destination_id" class="detail-service">
        <div class="service-heading hotel-heading">
          <div>
            <span class="service-eyebrow">KONAKLAMA</span>
            <h3>Konaklama seçenekleri</h3>
            <p>
              Otelleri karşılaştır ve beğendiğini planına kaydet.
            </p>
          </div>

          <span class="service-mark" aria-hidden="true">⌂</span>
        </div>

        <div class="service-content">
          <OtelSonuclari
            :key="`${seyahat.id}-${seyahat.selected_destination_id}`"
            :trip-id="seyahat.id"
            :destination-id="seyahat.selected_destination_id"
            :destination="seyahat.destination"
            :check-in="seyahat.start_date"
            :check-out="seyahat.end_date"
            :adults="seyahat.people_count"
          />
        </div>
      </div>

      <!-- 7. hafta (Kişi B): Ortak masraf (şehir seçilmeden de kullanılabilir) -->
      <div v-if="sekme === 'masraf'" class="detail-service">
        <div class="service-heading">
          <div>
            <span class="service-eyebrow">ORTAK MASRAF</span>
            <h3>Kim ne ödedi, kim kime borçlu?</h3>
            <p>
              Yolculuktaki harcamaları ekle; borçlar en az sayıda ödemeyle kapanacak şekilde hesaplanır.
            </p>
          </div>

          <span class="service-mark" aria-hidden="true">₺</span>
        </div>

        <div class="service-content">
          <SeyahatMasraflari :key="seyahat.id" :trip-id="seyahat.id" />
        </div>
      </div>

      <!-- 6. hafta (Kişi B): Gezi rotası -->
      <div v-if="sekme === 'rota' && seyahat.selected_destination_id" class="detail-service">
        <div class="service-heading">
          <div>
            <span class="service-eyebrow">GEZİ PLANI</span>
            <h3>{{ seyahat.destination }} rotası</h3>
            <p>
              Gün gün gezilecek yerler ve haritası. Rotayı yazarak değiştirebilirsin.
            </p>
          </div>

          <span class="service-mark" aria-hidden="true">⌖</span>
        </div>

        <div class="service-content">
          <SeyahatRotasi :key="`${seyahat.id}-${seyahat.selected_destination_id}`" :trip-id="seyahat.id" />
        </div>
      </div>
    </template>
  </section>
</template>

<style scoped src="../assets/css/bilesenler/SeyahatDetay.css"></style>
