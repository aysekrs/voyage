<script setup lang="ts">
// 6. hafta: hata sayfası (404 ve diğer hatalar). Nuxt bir hata olduğunda
// sayfanın yerine bunu gösterir; üst bar ve tema aynı kalır.
import { computed } from 'vue'
import type { NuxtError } from '#app'

const props = defineProps<{ error: NuxtError }>()

const kod = computed(() => props.error?.statusCode ?? 500)
const bulunamadi = computed(() => kod.value === 404)

const baslik = computed(() =>
  bulunamadi.value ? 'Bu sayfa haritada yok' : 'Bir şeyler ters gitti'
)

const aciklama = computed(() => {
  if (bulunamadi.value) {
    return props.error?.statusMessage && props.error.statusMessage !== 'Page Not Found'
      ? props.error.statusMessage
      : 'Aradığın sayfa taşınmış ya da hiç var olmamış olabilir.'
  }
  return 'Beklenmedik bir hata oluştu. Biraz sonra tekrar dene; sorun sürerse sayfayı yenile.'
})

useHead({ title: computed(() => `${kod.value} · VoyageAI`) })

function anaSayfa() {
  clearError({ redirect: '/' })
}

function tekrarDene() {
  clearError()
  if (import.meta.client) window.location.reload()
}
</script>

<template>
  <NuxtLayout>
    <section class="kap hata-sayfa">
      <div class="sanat" aria-hidden="true">
        <span class="gunes"></span>
        <span class="ucak">✈</span>
        <span class="yol"></span>
        <span class="kod">{{ kod }}</span>
      </div>

      <span class="v-ust-yazi">{{ bulunamadi ? 'Sayfa bulunamadı' : 'Sunucu hatası' }}</span>
      <h1>{{ baslik }}</h1>
      <p>{{ aciklama }}</p>

      <div class="butonlar">
        <button type="button" class="v-buton" @click="anaSayfa">Ana sayfaya dön</button>
        <button v-if="!bulunamadi" type="button" class="v-buton-ikincil" @click="tekrarDene">Tekrar dene</button>
        <NuxtLink v-else to="/seyahatler" class="v-buton-ikincil" @click="clearError()">Seyahatlerim</NuxtLink>
      </div>
    </section>
  </NuxtLayout>
</template>

<style scoped>
.hata-sayfa {
  display: grid;
  justify-items: center;
  max-width: 640px;
  padding-top: 48px;
  padding-bottom: 24px;
  text-align: center;
}

.sanat {
  position: relative;
  width: min(100%, 420px);
  height: 200px;
  margin-bottom: 24px;
  overflow: hidden;
  border-radius: 28px;
  background: var(--v-gradient-soft);
}

.gunes {
  position: absolute;
  top: 28px;
  right: 56px;
  width: 84px;
  height: 84px;
  border-radius: 50%;
  background: #f9cfdb;
}

.ucak {
  position: absolute;
  top: 36px;
  left: 64px;
  color: #7c86bb;
  font-size: 40px;
  transform: rotate(-18deg);
}

.yol {
  position: absolute;
  top: 78px;
  left: 104px;
  width: 140px;
  height: 60px;
  border-bottom: 2px dashed #a9a1d4;
  border-radius: 50%;
  transform: rotate(14deg);
}

.kod {
  position: absolute;
  right: 0;
  bottom: -14px;
  left: 0;
  color: rgba(255, 255, 255, 0.9);
  font-family: var(--v-font-accent);
  font-size: 108px;
  font-style: italic;
  line-height: 1;
}

h1 {
  margin: 10px 0 8px;
  font-size: clamp(28px, 4vw, 40px);
  font-weight: 800;
  letter-spacing: -1px;
}

p {
  max-width: 460px;
  margin: 0 0 24px;
  color: var(--v-muted);
  line-height: 1.6;
}

.butonlar {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
}
</style>
