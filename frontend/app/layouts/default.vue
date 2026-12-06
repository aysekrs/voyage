<script setup lang="ts">
import AppHeader from '~/components/AppHeader.vue'
</script>

<template>
  <div class="site">
    <AppHeader />

    <main class="site-govde">
      <slot />
    </main>

    <footer class="site-alt">
      <div class="kap alt-ic">
        <span>© {{ new Date().getFullYear() }} VoyageAI · Bitirme projesi</span>
        <span>Şehir fotoğrafları: Vikipedi / Wikimedia Commons</span>
      </div>
    </footer>

    <!-- Telefonda alt sekme çubuğu -->
    <AltSekmeCubugu class="yazdirma-gizle" />

    <!-- Sağ alttaki AI asistan (Kişi B, 5. hafta) -->
    <ClientOnly>
      <AsistanBalonu />
    </ClientOnly>
  </div>
</template>

<style>
/* Telefonda asistan balonu alt sekme çubuğunun üstünde dursun */
@media (max-width: 760px) {
  body.alt-cubuk-var .asistan-balonu {
    bottom: calc(78px + env(safe-area-inset-bottom));
  }
}

/* Masaüstünde balon alt bilgideki yazının ve sayfanın son satırlarının
   üstüne binmesin: sağda ve altta balon kadar boşluk bırak (Nazlı, hafta 8) */
@media (min-width: 761px) {
  .site-alt .alt-ic {
    padding-right: 110px;
  }

  .site-govde {
    padding-bottom: 40px;
  }
}

@media print {
  .asistan-balonu {
    display: none !important;
  }
}
</style>

<style scoped>
.site {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  min-height: 100dvh;
}

.site-govde {
  flex: 1;
}

.site-alt {
  margin-top: 56px;
  border-top: 1px solid #eeecf4;
  background: rgba(255, 255, 255, 0.7);
}

.alt-ic {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 8px;
  padding-top: 22px;
  padding-bottom: 22px;
  color: var(--v-soft);
  font-size: 13px;
}
</style>
