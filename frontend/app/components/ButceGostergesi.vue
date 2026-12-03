<script setup lang="ts">
// Bütçe göstergesi: planlanan bütçe ile seçilen şehrin tahmini toplam maliyeti.
// (Gerçek harcamalar Kişi B'nin 7. hafta masraf modülüyle eklenecek.)
const props = defineProps<{ tripId: number, budget: number | string | null, destinationId: number | null }>()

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
      <span v-if="tahmini" class="v-tahmini" title="Uçuş ya da otel kaydetmediysen tahmini fiyat kullanılır.">≈ tahmini</span>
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
      <p v-if="eski" class="not">Seyahat değişti; güncel tutar için "Şehir seç" sekmesinde yeniden hesapla.</p>
    </template>

    <p v-else class="not">
      Bütçen {{ tl(butce) }}. Şehir önerilerini hesaplayınca tahmini maliyet burada görünür.
    </p>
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
