
<script setup lang="ts">
import { ref, computed } from 'vue'

interface Otel {
  hotel_name: string
  stars: number
  total_price: number
  nightly_price: number
  currency: string
  image_url: string | null
}

interface ApiOtel {
  hotel_name?: string
  stars?: number | string
  total_price?: number | string
  nightly_price?: number | string
  currency?: string
  image_url?: string | null
}

const props = defineProps<{
  tripId?: number | null
  destinationId?: number | null
  destination?: string | null
  checkIn?: string | null
  checkOut?: string | null
  adults?: number | null
}>()

const sehir = ref(props.destination || '')
const giris = ref(props.checkIn?.slice(0, 10) || '')
const cikis = ref(props.checkOut?.slice(0, 10) || '')
const yetiskin = ref(props.adults ?? 2)

const oteller = ref<Otel[]>([])
const siralama = ref('varsayilan')
const yildizFiltresi = ref(0)
const yukleniyor = ref(false)
const hata = ref('')
const veriKaynagi = ref('')
const kaydediliyor = ref<string | null>(null)
const kayitMesajlari = ref<Record<string, { text: string, success: boolean }>>({})

const geceSayisi = computed(() => {
  if (!giris.value || !cikis.value) return 0
  const baslangic = Date.parse(`${giris.value}T00:00:00Z`)
  const bitis = Date.parse(`${cikis.value}T00:00:00Z`)
  if (!Number.isFinite(baslangic) || !Number.isFinite(bitis)) return 0
  return Math.max(0, Math.round((bitis - baslangic) / 86400000))
})

const siraliOteller = computed(() => {
  let liste = [...oteller.value]

  if (yildizFiltresi.value > 0) {
    liste = liste.filter(otel => otel.stars === yildizFiltresi.value)
  }

  if (siralama.value === 'artan') {
    liste.sort((a, b) => a.total_price - b.total_price)
  }

  if (siralama.value === 'azalan') {
    liste.sort((a, b) => b.total_price - a.total_price)
  }

  return liste
})

async function otelAra() {
  yukleniyor.value = true
  hata.value = ''
  oteller.value = []
  veriKaynagi.value = ''
  kayitMesajlari.value = {}
  siralama.value = 'varsayilan'
  yildizFiltresi.value = 0

  try {
    if (!sehir.value.trim()) {
      throw new Error('Lütfen şehir girin.')
    }

    if (!giris.value || !cikis.value || cikis.value <= giris.value) {
      throw new Error('Çıkış tarihi giriş tarihinden sonra olmalıdır.')
    }

    if (!Number.isInteger(yetiskin.value) || yetiskin.value < 1 || yetiskin.value > 20) {
      throw new Error('Yetişkin sayısı 1 ile 20 arasında olmalıdır.')
    }

    const params = new URLSearchParams({
      destination: sehir.value.trim(),
      check_in: giris.value,
      check_out: cikis.value,
      adults: String(yetiskin.value)
    })

    const response = await fetch(
      `/api/dis/oteller?${params}`
    )

    if (!response.ok) {
      throw new Error('Otel bilgileri alınamadı.')
    }

    const data = await response.json()
    veriKaynagi.value = data.data_source || ''

    oteller.value = (data.hotels || []).map((otel: ApiOtel) => {
      const toplam = Number(
        otel.total_price ??
        Number(otel.nightly_price || 0) * geceSayisi.value
      )

      return {
        hotel_name: otel.hotel_name || 'İsimsiz otel',
        stars: Number(otel.stars || 0),
        total_price: toplam,
        nightly_price: Number(
          otel.nightly_price ?? toplam / geceSayisi.value
        ),
        currency: otel.currency || 'TRY',
        image_url: otel.image_url || null
      }
    })

    if (!oteller.value.length) {
      hata.value = 'Uygun otel bulunamadı.'
    }
  } catch (error) {
    hata.value = error instanceof Error
      ? error.message
      : 'Otel araması sırasında hata oluştu.'
  } finally {
    yukleniyor.value = false
  }
}

function otelAnahtari(otel: Otel): string {
  return `${otel.hotel_name}|${otel.stars}|${otel.nightly_price}|${otel.currency}`
}

async function otelKaydet(otel: Otel) {
  const anahtar = otelAnahtari(otel)
  if (kaydediliyor.value) return

  if (!props.tripId || !props.destinationId) {
    kayitMesajlari.value[anahtar] = {
      text: 'Seyahat veya şehir ID bilgisi eksik. Kaydedilemedi.',
      success: false
    }
    return
  }

  if (veriKaynagi.value !== 'real' && veriKaynagi.value !== 'mock') {
    kayitMesajlari.value[anahtar] = {
      text: 'Otel verisinin kaynağı bilinmiyor. Kaydedilemedi.',
      success: false
    }
    return
  }

  kaydediliyor.value = anahtar
  delete kayitMesajlari.value[anahtar]

  try {
    const response = await fetch(
      `/api/trips/${props.tripId}/accommodations`,
      {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          destination_id: props.destinationId,
          hotel_name: otel.hotel_name,
          stars: otel.stars || null,
          nightly_price: otel.nightly_price,
          currency: otel.currency,
          data_source: veriKaynagi.value
        })
      }
    )

    if (!response.ok) {
      const details = await response.json().catch(() => null)
      const detailText = typeof details?.detail === 'string'
        ? details.detail
        : ''
      throw new Error(
        detailText || `Otel kaydedilemedi (${response.status}).`
      )
    }

    kayitMesajlari.value[anahtar] = {
      text: 'Otel seyahate kaydedildi. Bu bir rezervasyon değildir.',
      success: true
    }
  } catch (error) {
    kayitMesajlari.value[anahtar] = {
      text: error instanceof Error
        ? error.message
        : 'Otel kaydedilemedi.',
      success: false
    }
  } finally {
    kaydediliyor.value = null
  }
}

function fiyatFormatla(fiyat: number, paraBirimi: string) {
  if (!Number.isFinite(fiyat)) return 'Belirtilmedi'

  try {
    return new Intl.NumberFormat('tr-TR', {
      style: 'currency',
      currency: paraBirimi || 'TRY'
    }).format(fiyat)
  } catch {
    return `${fiyat.toLocaleString('tr-TR')} ${paraBirimi}`
  }
}
</script>

<template>
  <section class="hotel-search">
    <div class="hotel-header">
      <span class="eyebrow">KONAKLAMA SEÇENEKLERİ</span>
      <h2>Kalacak güzel bir yer bul <span>⌂</span></h2>
      <p>Gideceğin şehirdeki otelleri keşfet, karşılaştır ve seyahat planına ekle.</p>
    </div>

    <div class="search-panel">
      <div class="search-grid">
        <label class="field">
          <span>Gidilecek şehir</span>
          <input v-model="sehir" placeholder="Örn. Antalya" />
        </label>

        <label class="field">
          <span>Giriş tarihi</span>
          <input v-model="giris" type="date" />
        </label>

        <label class="field">
          <span>Çıkış tarihi</span>
          <input v-model="cikis" type="date" :min="giris" />
        </label>

        <label class="field">
          <span>Yetişkin sayısı</span>
          <input
            v-model.number="yetiskin"
            type="number"
            min="1"
            max="20"
          />
        </label>
      </div>

      <div class="search-footer">
        <div class="stay-summary">
          <span v-if="geceSayisi > 0">{{ geceSayisi }} gece konaklama</span>
          <span v-else>Konaklama tarihlerini seç</span>
        </div>

        <button
          type="button"
          class="search-button"
          :disabled="yukleniyor"
          @click="otelAra"
        >
          {{ yukleniyor ? 'Oteller aranıyor...' : 'Otelleri listele' }}
          <span aria-hidden="true">↗</span>
        </button>
      </div>
    </div>

    <p v-if="yukleniyor" class="message info">
      Konaklama seçenekleri yükleniyor...
    </p>

    <p v-if="hata" class="message error">{{ hata }}</p>

    <p v-if="veriKaynagi === 'mock'" class="message warning">
      Gerçek otel verilerine ulaşılamadı. API'nin örnek sonuçları gösteriliyor.
    </p>

    <div v-if="oteller.length" class="filters">
      <div class="filters-title">Sonuçları düzenle</div>

      <label>
        Fiyata göre
        <select v-model="siralama">
          <option value="varsayilan">Varsayılan</option>
          <option value="artan">En ucuzdan en pahalıya</option>
          <option value="azalan">En pahalıdan en ucuza</option>
        </select>
      </label>

      <label>
        Otel yıldızı
        <select v-model.number="yildizFiltresi">
          <option :value="0">Tüm oteller</option>
          <option :value="3">3 yıldız</option>
          <option :value="4">4 yıldız</option>
          <option :value="5">5 yıldız</option>
        </select>
      </label>
    </div>

    <div v-if="oteller.length" class="results-heading">
      <div>
        <span class="eyebrow">SENİN İÇİN SEÇENEKLER</span>
        <h3>{{ sehir }} otelleri</h3>
      </div>
      <span class="result-count">{{ siraliOteller.length }} otel</span>
    </div>

    <p
      v-if="oteller.length && !siraliOteller.length"
      class="message warning"
    >
      Seçilen yıldız sayısına uygun otel bulunamadı.
    </p>

    <div v-if="siraliOteller.length" class="hotel-list">
      <article
        v-for="(otel, index) in siraliOteller"
        :key="index"
        class="hotel-card"
      >
        <div class="hotel-image">
          <img
            v-if="otel.image_url"
            :src="otel.image_url"
            :alt="otel.hotel_name"
            loading="lazy"
          />
          <div v-else class="image-placeholder">
            <span class="placeholder-icon">⌂</span>
            <span>Konaklama</span>
          </div>
        </div>

        <div class="hotel-details">
          <div class="hotel-info">
            <span class="hotel-location">{{ sehir }}</span>
            <h4>{{ otel.hotel_name }}</h4>

            <div class="hotel-rating">
              <span v-if="otel.stars > 0" class="stars">
                {{ '★'.repeat(Math.min(5, Math.max(0, Math.floor(otel.stars)))) }}
              </span>
              <span v-else class="no-rating">Yıldız bilgisi yok</span>
              <span v-if="otel.stars > 0" class="star-label">
                {{ otel.stars }} yıldızlı otel
              </span>
            </div>

            <div class="hotel-meta">
              <span>{{ geceSayisi }} gece</span>
              <span>{{ yetiskin }} yetişkin</span>
            </div>

            <p class="nightly-price">
              Gecelik
              <strong>{{ fiyatFormatla(otel.nightly_price, otel.currency) }}</strong>
            </p>
          </div>

          <div class="hotel-booking">
            <span class="price-label">Toplam konaklama</span>
            <strong class="total-price">
              {{ fiyatFormatla(otel.total_price, otel.currency) }}
            </strong>
            <span class="price-note">{{ geceSayisi }} gece için</span>

            <button
              type="button"
              :disabled="!!kaydediliyor || !tripId || !destinationId"
              @click="otelKaydet(otel)"
            >
              {{
                kaydediliyor === otelAnahtari(otel)
                  ? 'Kaydediliyor...'
                  : 'Oteli kaydet'
              }}
            </button>
          </div>

          <div
            v-if="!tripId || !destinationId || kayitMesajlari[otelAnahtari(otel)]"
            class="hotel-notice"
          >
            <p v-if="!tripId || !destinationId" class="notice-warning">
              Otel kaydetmek için seyahat ve şehir bilgisi gerekli.
            </p>
            <p
              v-if="kayitMesajlari[otelAnahtari(otel)]"
              :class="kayitMesajlari[otelAnahtari(otel)]?.success ? 'notice-success' : 'notice-error'"
            >
              {{ kayitMesajlari[otelAnahtari(otel)]?.text }}
            </p>
          </div>
        </div>
      </article>
    </div>
  </section>
</template>

<style scoped src="../assets/css/bilesenler/OtelSonuclari.css"></style>
