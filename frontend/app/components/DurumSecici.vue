<script setup lang="ts">
// 6. hafta: durum etiketi + (seyahat sahibi için) durumu değiştirme
import { ref } from 'vue'
import DurumEtiketi from './DurumEtiketi.vue'

const props = defineProps<{
  tripId: number
  status?: string | null
  sehirSecili: boolean
  isOwner: boolean
}>()
const emit = defineEmits<{ (e: 'degisti', status: string): void }>()

const kaydediliyor = ref(false)
const hata = ref('')

const SECENEKLER = [
  { deger: 'taslak', ad: 'Taslak' },
  { deger: 'planlandı', ad: 'Planlandı' },
  { deger: 'tamamlandı', ad: 'Tamamlandı' }
]

async function degistir(olay: Event) {
  const yeni = (olay.target as HTMLSelectElement).value
  if (yeni === props.status) return
  kaydediliyor.value = true
  hata.value = ''
  try {
    const cevap = await fetch(`/api/trips/${props.tripId}/status`, {
      method: 'PATCH',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status: yeni })
    })
    const veri = await cevap.json().catch(() => ({}))
    if (!cevap.ok) throw new Error(veri?.message || 'Durum değiştirilemedi.')
    emit('degisti', veri.status)
  } catch (e) {
    hata.value = e instanceof Error ? e.message : 'Durum değiştirilemedi.'
    ;(olay.target as HTMLSelectElement).value = props.status ?? 'taslak'
  } finally {
    kaydediliyor.value = false
  }
}
</script>

<template>
  <div class="durum-secici">
    <DurumEtiketi :status="status" />

    <label v-if="isOwner" class="degistir">
      <span class="gizli">Durumu değiştir</span>
      <select :value="status ?? 'taslak'" :disabled="kaydediliyor" @change="degistir">
        <option
          v-for="s in SECENEKLER"
          :key="s.deger"
          :value="s.deger"
          :disabled="s.deger === 'planlandı' && !sehirSecili"
        >
          {{ s.ad }}{{ s.deger === 'planlandı' && !sehirSecili ? ' (önce şehir seç)' : '' }}
        </option>
      </select>
    </label>

    <span v-if="hata" class="hata">{{ hata }}</span>
  </div>
</template>

<style scoped>
.durum-secici {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.degistir select {
  height: 30px;
  padding: 0 10px;
  border: 1px solid #e3e1ec;
  border-radius: 999px;
  background: white;
  color: var(--v-muted);
  font: inherit;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}

.gizli {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
}

.hata {
  color: var(--v-pink-deep);
  font-size: 12px;
}
</style>
