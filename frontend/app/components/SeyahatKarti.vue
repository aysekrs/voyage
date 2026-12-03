<script setup lang="ts">
// 6. hafta: panelde ve profilde kullanılan küçük seyahat kartı
import { computed, onMounted } from 'vue'
import DurumEtiketi from './DurumEtiketi.vue'

interface PanelSeyahati {
  id: number
  title: string
  destination: string | null
  selected_destination_id: number | null
  country: string | null
  start_date: string
  end_date: string
  status: string
  timing: 'yaklasan' | 'devam' | 'gecmis'
  days_left: number
  budget_try: number | string | null
  people_count: number | null
  role: string
}

const props = defineProps<{ seyahat: PanelSeyahati }>()
const { fotolar, getir } = useSehirFotografi()

const foto = computed(() =>
  props.seyahat.selected_destination_id ? fotolar.value[props.seyahat.selected_destination_id]?.url : null
)

const zaman = computed(() => {
  const s = props.seyahat
  if (s.timing === 'gecmis') return 'Tamamlandı'
  if (s.timing === 'devam') return 'Şu an seyahatte'
  if (s.days_left === 0) return 'Bugün başlıyor'
  return `${s.days_left} gün kaldı`
})

function tarih(d: string) {
  return new Date(`${d}T00:00:00`).toLocaleDateString('tr-TR', { day: 'numeric', month: 'short' })
}

onMounted(() => {
  const s = props.seyahat
  if (s.selected_destination_id && s.destination) {
    getir(s.selected_destination_id, s.destination, s.country ?? undefined)
  }
})
</script>

<template>
  <NuxtLink :to="`/seyahatler/${seyahat.id}`" class="kart" :class="{ gecmis: seyahat.timing === 'gecmis' }">
    <div
      class="gorsel"
      :style="foto ? { backgroundImage: `url(${foto})` } : { background: sehirGecisi(seyahat.selected_destination_id ?? seyahat.id) }"
    >
      <span v-if="!foto" class="harf" aria-hidden="true">{{ (seyahat.destination || '?')[0] }}</span>
      <DurumEtiketi class="etiket" :status="seyahat.status" />
    </div>

    <div class="yazi">
      <strong class="baslik">{{ seyahat.title }}</strong>
      <span class="yer">
        {{ seyahat.destination ? `${seyahat.destination}${seyahat.country ? ', ' + seyahat.country : ''}` : 'Şehir henüz seçilmedi' }}
      </span>
      <span class="tarih">{{ tarih(seyahat.start_date) }} – {{ tarih(seyahat.end_date) }} · {{ zaman }}</span>
    </div>
  </NuxtLink>
</template>

<style scoped>
.kart {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid #eeecf4;
  border-radius: 20px;
  background: white;
  color: inherit;
  text-decoration: none;
  transition: transform 0.2s, box-shadow 0.2s;
}

.kart:hover {
  transform: translateY(-2px);
  box-shadow: 0 14px 32px rgba(77, 86, 140, 0.13);
}

.kart.gecmis .gorsel {
  filter: saturate(0.6);
}

.gorsel {
  position: relative;
  height: 140px;
  background-position: center;
  background-size: cover;
}

.harf {
  position: absolute;
  right: 16px;
  bottom: 0;
  color: rgba(255, 255, 255, 0.85);
  font-family: var(--v-font-accent);
  font-size: 78px;
  font-style: italic;
  line-height: 1;
}

.etiket {
  position: absolute;
  top: 12px;
  left: 12px;
  box-shadow: 0 2px 8px rgba(41, 48, 66, 0.12);
}

.yazi {
  display: grid;
  gap: 3px;
  padding: 14px 16px 16px;
}

.baslik {
  overflow: hidden;
  font-size: 15px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.yer {
  color: var(--v-ink);
  font-size: 14px;
}

.tarih {
  color: var(--v-muted);
  font-size: 13px;
}
</style>
