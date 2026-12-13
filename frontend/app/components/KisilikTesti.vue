<script setup lang="ts">
// 9. hafta (Ayşe Kıraş): seyahat kişiliği testi (5 soru -> ilgi ağırlıkları + kişilik kartı).
// Hesap app/utils/kisilik.ts'de. "Uygula" denince ağırlıklar çağıran yere gönderilir.
import { computed, ref } from 'vue'
import { ALANLAR, SORULAR, testiHesapla, type Agirliklar, type Kisilik } from '~/utils/kisilik'

const props = defineProps<{ kimIcin?: string }>()
const emit = defineEmits<{
  (e: 'uygula', sonuc: { agirliklar: Agirliklar, kisilik: Kisilik }): void
  (e: 'kapat'): void
}>()

const cevaplar = ref<number[]>([])
const sira = computed(() => cevaplar.value.length)
const bitti = computed(() => sira.value >= SORULAR.length)
const sonuc = computed(() => (bitti.value ? testiHesapla(cevaplar.value) : null))

function sec(i: number) {
  cevaplar.value = [...cevaplar.value, i]
}
function geri() {
  cevaplar.value = cevaplar.value.slice(0, -1)
}
function bastan() {
  cevaplar.value = []
}
</script>

<template>
  <div class="kt-arka" role="dialog" aria-modal="true" aria-labelledby="kt-baslik" @click.self="emit('kapat')">
    <div class="kt-kart">
      <button type="button" class="kt-kapat" aria-label="Kapat" @click="emit('kapat')">×</button>

      <template v-if="!bitti">
        <p class="kt-ust">
          Seyahat kişiliği{{ props.kimIcin ? ` · ${props.kimIcin}` : '' }} · {{ sira + 1 }}/{{ SORULAR.length }}
        </p>
        <div class="kt-ilerleme"><div :style="{ width: `${(sira / SORULAR.length) * 100}%` }" /></div>
        <h3 id="kt-baslik">{{ SORULAR[sira]!.soru }}</h3>
        <div class="kt-secenekler">
          <button v-for="(s, i) in SORULAR[sira]!.secenekler" :key="i" type="button" class="kt-secenek" @click="sec(i)">
            {{ s.metin }}
          </button>
        </div>
        <button v-if="sira > 0" type="button" class="kt-geri" @click="geri">← Önceki soru</button>
      </template>

      <template v-else-if="sonuc">
        <p class="kt-ust">Seyahat kişiliğin{{ props.kimIcin ? ` · ${props.kimIcin}` : '' }}</p>
        <div class="kt-sonuc">
          <span class="kt-ikon" aria-hidden="true">{{ sonuc.kisilik.ikon }}</span>
          <h3 id="kt-baslik">{{ sonuc.kisilik.ad }}</h3>
          <p>{{ sonuc.kisilik.aciklama }}</p>
        </div>
        <ul class="kt-dagilim">
          <li v-for="a in ALANLAR" :key="a.key">
            <span>{{ a.ikon }} {{ a.ad }}</span>
            <div class="kt-cubuk"><div :style="{ width: `${sonuc.agirliklar[a.key]}%` }" /></div>
            <strong>%{{ sonuc.agirliklar[a.key] }}</strong>
          </li>
        </ul>
        <div class="kt-dugmeler">
          <button type="button" class="v-buton-ikincil" @click="bastan">Tekrar çöz</button>
          <button type="button" class="v-buton" @click="emit('uygula', sonuc)">Bu dağılımı kullan</button>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.kt-arka {
  position: fixed;
  inset: 0;
  z-index: 60;
  display: grid;
  place-items: center;
  padding: 16px;
  background: rgba(41, 48, 66, 0.45);
}
.kt-kart {
  position: relative;
  width: min(480px, 100%);
  max-height: calc(100vh - 32px);
  overflow-y: auto;
  padding: 28px 26px 24px;
  border-radius: 24px;
  background: white;
  box-shadow: var(--v-shadow);
}
.kt-kapat {
  position: absolute;
  top: 12px;
  right: 14px;
  border: 0;
  background: none;
  color: var(--v-muted);
  font-size: 26px;
  line-height: 1;
  cursor: pointer;
}
.kt-ust {
  margin: 0 0 10px;
  color: var(--v-lilac-deep);
  font-size: 13px;
  font-weight: 700;
}
.kt-ilerleme {
  height: 6px;
  margin-bottom: 18px;
  border-radius: 99px;
  background: var(--v-surface-soft);
}
.kt-ilerleme div {
  height: 100%;
  border-radius: 99px;
  background: var(--v-gradient-button);
  transition: width 0.25s;
}
h3 {
  margin: 0 0 16px;
  color: var(--v-ink);
  font-size: 21px;
}
.kt-secenekler {
  display: grid;
  gap: 10px;
}
.kt-secenek {
  padding: 13px 16px;
  border: 1px solid var(--v-line);
  border-radius: 14px;
  background: var(--v-surface-soft);
  color: var(--v-ink);
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}
.kt-secenek:hover,
.kt-secenek:focus-visible {
  border-color: var(--v-lilac);
  background: #f0ebf9;
}
.kt-geri {
  margin-top: 14px;
  border: 0;
  background: none;
  color: var(--v-muted);
  font: inherit;
  font-size: 14px;
  cursor: pointer;
}
.kt-sonuc {
  text-align: center;
}
.kt-ikon {
  display: block;
  font-size: 44px;
}
.kt-sonuc h3 {
  margin: 6px 0 8px;
  font-family: var(--v-font-accent);
  font-size: 26px;
}
.kt-sonuc p {
  margin: 0 0 18px;
  color: var(--v-muted);
}
.kt-dagilim {
  display: grid;
  gap: 8px;
  margin: 0 0 20px;
  padding: 0;
  list-style: none;
}
.kt-dagilim li {
  display: grid;
  grid-template-columns: 130px 1fr 44px;
  align-items: center;
  gap: 10px;
  font-size: 14px;
}
.kt-cubuk {
  height: 8px;
  border-radius: 99px;
  background: var(--v-surface-soft);
}
.kt-cubuk div {
  height: 100%;
  border-radius: 99px;
  background: var(--v-gradient-button);
}
.kt-dagilim strong {
  text-align: right;
}
.kt-dugmeler {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}
</style>
