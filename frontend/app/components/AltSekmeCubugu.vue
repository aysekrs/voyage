<script setup lang="ts">
// Telefonda ekranın altında duran sekme çubuğu (Keşfet / Bana öner / Seyahatlerim / Profil)
const route = useRoute()
const { kullanici } = useKullanici()

const sekmeler = computed(() => [
  { yol: '/', ad: 'Keşfet', ikon: '⌕', aktif: route.path === '/' || route.path.startsWith('/sehir') },
  { yol: '/oneriler', ad: 'Bana öner', ikon: '✦', aktif: route.path === '/oneriler' },
  { yol: '/seyahatler', ad: 'Seyahatler', ikon: '✈', aktif: route.path.startsWith('/seyahatler') },
  kullanici.value
    ? { yol: '/profil', ad: 'Profil', ikon: '☺', aktif: route.path === '/profil' }
    : { yol: '/login', ad: 'Giriş', ikon: '☺', aktif: route.path === '/login' }
])

// Sayfanın alt kısmı çubuğun altında kalmasın diye gövdeye boşluk sınıfı
onMounted(() => document.body.classList.add('alt-cubuk-var'))
onBeforeUnmount(() => document.body.classList.remove('alt-cubuk-var'))
</script>

<template>
  <nav class="alt-cubuk" aria-label="Alt menü">
    <NuxtLink
      v-for="s in sekmeler"
      :key="s.yol"
      :to="s.yol"
      class="sekme"
      :class="{ aktif: s.aktif }"
      :aria-current="s.aktif ? 'page' : undefined"
    >
      <span class="ikon" aria-hidden="true">{{ s.ikon }}</span>
      <span>{{ s.ad }}</span>
    </NuxtLink>
  </nav>
</template>

<style scoped>
.alt-cubuk {
  display: none;
}

@media (max-width: 760px) {
  .alt-cubuk {
    position: fixed;
    right: 0;
    bottom: 0;
    left: 0;
    z-index: 55;
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    padding: 6px 6px calc(6px + env(safe-area-inset-bottom));
    border-top: 1px solid #eeecf4;
    background: rgba(255, 255, 255, 0.96);
    backdrop-filter: blur(10px);
  }

  .sekme {
    display: grid;
    justify-items: center;
    gap: 2px;
    padding: 6px 0;
    border-radius: 12px;
    color: var(--v-muted);
    font-size: 11px;
    font-weight: 700;
    text-decoration: none;
  }

  .ikon {
    font-size: 19px;
    line-height: 1.2;
  }

  .sekme.aktif {
    color: var(--v-ink);
    background: var(--v-surface-soft);
  }
}
</style>
