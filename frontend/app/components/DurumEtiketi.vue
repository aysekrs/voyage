<script setup lang="ts">
// 6. hafta: seyahat durumu etiketi (taslak / planlandı / tamamlandı)
import { computed } from 'vue'

const props = defineProps<{ status?: string | null }>()

const bilgi = computed(() => {
  switch (props.status) {
    case 'planlandı':
      return { ad: 'Planlandı', sinif: 'planlandi', ikon: '✓' }
    case 'tamamlandı':
      return { ad: 'Tamamlandı', sinif: 'tamamlandi', ikon: '★' }
    default:
      return { ad: 'Taslak', sinif: 'taslak', ikon: '✎' }
  }
})
</script>

<template>
  <span class="durum" :class="bilgi.sinif">
    <span aria-hidden="true">{{ bilgi.ikon }}</span>
    {{ bilgi.ad }}
  </span>
</template>

<style scoped>
.durum {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 11px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 800;
  line-height: 1.4;
  white-space: nowrap;
}

.taslak {
  background: #f1eef8;
  color: #7a71a8;
}

.planlandi {
  background: #e4ecfb;
  color: #4f68a8;
}

.tamamlandi {
  background: #e3f3ee;
  color: #3f8573;
}
</style>
