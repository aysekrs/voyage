<script setup lang="ts">
// Şehri favorilere ekleyen/çıkaran kalp düğmesi
const props = defineProps<{ sehir: { id: number, name: string, country: string }, buyuk?: boolean }>()
const { favoriMi, degistir, yukle } = useFavoriler()
const aktif = computed(() => favoriMi(props.sehir.id))
onMounted(() => yukle())
</script>

<template>
  <button
    type="button"
    class="favori"
    :class="{ aktif, buyuk }"
    :aria-pressed="aktif"
    :aria-label="aktif ? `${sehir.name} favorilerden çıkar` : `${sehir.name} favorilere ekle`"
    :title="aktif ? 'Favorilerden çıkar' : 'Favorilere ekle'"
    @click.prevent.stop="degistir(sehir)"
  >
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M12 20.5s-7.5-4.4-9.3-9.4C1.5 7.6 3.8 4.5 7.1 4.5c2 0 3.6 1.1 4.9 2.9 1.3-1.8 2.9-2.9 4.9-2.9 3.3 0 5.6 3.1 4.4 6.6-1.8 5-9.3 9.4-9.3 9.4z" />
    </svg>
    <span v-if="buyuk">{{ aktif ? 'Favorilerde' : 'Favorilere ekle' }}</span>
  </button>
</template>

<style scoped>
.favori {
  display: inline-grid;
  place-items: center;
  width: 36px;
  height: 36px;
  padding: 0;
  border: 0;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.92);
  box-shadow: 0 4px 14px rgba(41, 48, 66, 0.14);
  color: var(--v-ink);
  cursor: pointer;
  transition: transform 0.15s;
}

.favori:hover { transform: scale(1.08); }

.favori svg {
  width: 19px;
  height: 19px;
  fill: transparent;
  stroke: currentColor;
  stroke-width: 2;
}

.favori.aktif svg {
  fill: #e0607e;
  stroke: #e0607e;
}

.favori.buyuk {
  display: inline-flex;
  gap: 8px;
  width: auto;
  height: auto;
  padding: 12px 18px;
  border-radius: 14px;
  font: inherit;
  font-weight: 800;
}
</style>
