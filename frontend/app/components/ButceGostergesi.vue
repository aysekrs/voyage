<script setup lang="ts">
// Bütçe göstergesi: planlanan bütçe, seçilen şehrin tahmini toplam maliyeti
// ve 7. haftadan beri Kişi B'nin masraf modülündeki gerçek harcamalar.
const props = defineProps<{
  tripId: number
  budget: number | string | null
  destinationId: number | null
  duzenlenebilir?: boolean
}>()
const emit = defineEmits<{ (e: 'duzenle'): void }>()

interface Secenek {
  destination_id: number
  is_selected: boolean
  total_cost: number | string
  flight_cost: number | string
  accommodation_cost: number | string
  flight_source?: string | null
  accommodation_source?: string | null
}

const secenek = ref<Secenek | null>(null)
const harcanan = ref<number | null>(null)
const harcananOran = computed(() => (butce.value > 0 && harcanan.value ? (harcanan.value / butce.value) * 100 : 0))
const eski = ref(false)
const yukleniyor = ref(true)

const butce = computed(() => Number(props.budget) || 0)
const toplam = computed(() => (secenek.value ? Number(secenek.value.total_cost) : 0))
const oran = computed(() => (butce.value > 0 ? (toplam.value / butce.value) * 100 : 0))
const kalan = computed(() => butce.value - toplam.value)
const tahmini = computed(() =>
  !!secenek.value &&
  (secenek.value.flight_source !== 'kayitli' || secenek.value.accommodation_source !== 'kayitli')
)

function tl(deger: number) {
  return new Intl.NumberFormat('tr-TR', { style: 'currency', currency: 'TRY', maximumFractionDigits: 0 }).format(deger)
}

onMounted(async () => {
  // Masraflar (Kişi B): yoksa ya da alınamazsa satır gösterilmez
  $fetch<{ total_try: number }>(`/api/trips/${props.tripId}/expenses`)
    .then(v => { harcanan.value = Number(v.total_try) || 0 })
    .catch(() => { harcanan.value = null })
  try {
    const veri = await $fetch<{ options: Secenek[], stale: boolean }>(`/api/trips/${props.tripId}/options`)
    secenek.value = veri.options.find(o => o.is_selected)
      ?? veri.options.find(o => o.destination_id === props.destinationId)
      ?? null
    eski.value = veri.stale
  } catch {
    secenek.value = null
  } finally {
    yukleniyor.value = false
  }
})
</script>

<template>
  <section class="butce v-kart" aria-label="Bütçe durumu">
    <div class="ust">
      <h3>Bütçe</h3>
      <div class="ust-sag">
        <span v-if="tahmini" class="v-tahmini" title="Uçuş ya da otel kaydetmediysen tahmini fiyat kullanılır.">≈ tahmini</span>
        <button v-if="duzenlenebilir" type="button" class="degistir" @click="emit('duzenle')">Değiştir</button>
      </div>
    </div>

    <div v-if="yukleniyor" class="v-iskelet iskelet" />

    <template v-else-if="secenek">
      <div class="rakamlar">
        <div>
          <span>Tahmini toplam</span>
          <strong>{{ tl(toplam) }}</strong>
        </div>
        <div class="sag">
          <span>Bütçe</span>
          <strong>{{ tl(butce) }}</strong>
        </div>
      </div>
      <div
        class="cubuk"
        role="meter"
        :aria-valuenow="Math.round(oran)"
        aria-valuemin="0"
        aria-valuemax="100"
        :aria-label="`Bütçenin yüzde ${Math.round(oran)} kadarı`"
      >
        <div :class="{ asim: oran > 100, sinirda: oran > 90 && oran <= 100 }" :style="{ width: `${Math.min(100, oran)}%` }" />
      </div>
      <p class="durum" :class="{ asim: kalan < 0 }">
        {{ kalan >= 0 ? `${tl(kalan)} bütçen kalıyor (%${Math.round(oran)} kullanılıyor)` : `Bütçeyi ${tl(-kalan)} aşıyor` }}
      </p>
      <div v-if="harcanan" class="harcanan">
        <span>Şu ana kadar harcanan</span>
        <strong>{{ tl(harcanan) }}</strong>
        <div class="cubuk ince" :aria-label="`Bütçenin yüzde ${Math.round(harcananOran)} kadarı harcandı`">
          <div class="gercek" :class="{ asim: harcananOran > 100 }" :style="{ width: `${Math.min(100, harcananOran)}%` }" />
        </div>
      </div>
      <p v-if="eski" class="not">Seyahat değişti; güncel tutar için "Şehir seç" sekmesinde yeniden hesapla.</p>
    </template>

    <template v-else>
      <p class="not">
        Bütçen {{ tl(butce) }}. Şehir önerilerini hesaplayınca tahmini maliyet burada görünür.
      </p>
      <p v-if="harcanan" class="not">Şu ana kadar harcanan: <strong>{{ tl(harcanan) }}</strong></p>
    </template>
  </section>
</template>

<style scoped>
.butce {
  padding: 18px 20px;
}

.ust {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.ust-sag {
  display: flex;
  align-items: center;
  gap: 8px;
}

.degistir {
  padding: 3px 10px;
  border: 1px solid var(--v-line);
  border-radius: 999px;
  background: white;
  color: var(--v-lilac-deep);
  font: inherit;
  font-size: 12px;
  font-weight: 800;
  cursor: pointer;
}

.degistir:hover {
  background: var(--v-surface-soft);
}

h3 {
  margin: 0;
  font-size: 16px;
}

.iskelet {
  height: 70px;
}

.rakamlar {
  display: flex;
  justify-content: space-between;
  gap: 10px;
}

.rakamlar span {
  display: block;
  color: var(--v-muted);
  font-size: 12px;
}

.rakamlar strong {
  font-size: 20px;
  font-variant-numeric: tabular-nums;
}

.sag {
  text-align: right;
}

.sag strong {
  color: var(--v-muted);
  font-size: 16px;
}

.cubuk {
  height: 10px;
  margin: 12px 0 8px;
  overflow: hidden;
  border-radius: 99px;
  background: #eceaf3;
}

.cubuk div {
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #8fc8b8, var(--v-mint));
}

.cubuk div.sinirda {
  background: linear-gradient(90deg, #efc98f, #d9a556);
}

.cubuk div.asim {
  background: linear-gradient(90deg, #eeb3c6, var(--v-pink-deep));
}

.harcanan {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 2px 8px;
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px solid var(--v-line);
  font-size: 13px;
}

.harcanan span {
  color: var(--v-muted);
}

.harcanan .cubuk {
  grid-column: 1 / -1;
}

.cubuk.ince {
  height: 6px;
  margin: 4px 0 0;
}

.cubuk div.gercek {
  background: linear-gradient(90deg, #b9b0e0, var(--v-lilac-deep));
}

.durum {
  margin: 0;
  color: var(--v-mint);
  font-size: 14px;
  font-weight: 700;
}

.durum.asim {
  color: var(--v-pink-deep);
}

.not {
  margin: 6px 0 0;
  color: var(--v-muted);
  font-size: 13px;
}
</style>
