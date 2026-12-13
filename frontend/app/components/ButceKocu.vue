<script setup lang="ts">
// 9. hafta (Ayşe Kıraş): bütçe koçu. Seçilen (yoksa en üstteki) şehir bütçeyi aşıyorsa
// somut çözümler gösterir. Hesap backend'de (butce_kocu.py); metni varsa LLM yazar.
import { ref } from 'vue'

const props = defineProps<{ tripId: number }>()

interface Oneri {
  tur: 'kisalt' | 'sehir' | 'kalem' | 'butce'
  gece?: number
  kalan_gece?: number
  tasarruf_try?: number
  yeni_toplam?: number
  butceye_giriyor?: boolean
  sehir?: string
  toplam?: number
  tercih_farki?: number
  benzer?: boolean
  kalem_adi?: string
  oran?: number
  tavsiye?: string
  gereken_artis?: number
  yuzde?: number
}
interface Sonuc {
  sehir: string
  secili_sehir_mi: boolean
  durum: 'yetiyor' | 'asiyor'
  toplam: number
  butce: number
  asim: number
  kalan: number
  oneriler: Oneri[]
  metin: string
  metin_kaynagi: 'llm' | 'sablon'
}

const sonuc = ref<Sonuc | null>(null)
const yukleniyor = ref(false)
const hata = ref('')

function tl(t: number | undefined) {
  return new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 0 }).format(Math.round(t ?? 0)) + ' TL'
}

async function sor() {
  yukleniyor.value = true
  hata.value = ''
  try {
    sonuc.value = await $fetch<Sonuc>(`/api/trips/${props.tripId}/butce-kocu`)
  } catch (e: any) {
    hata.value = e?.data?.message || e?.statusMessage || 'Bütçe koçu şu an cevap veremedi.'
  } finally {
    yukleniyor.value = false
  }
}
</script>

<template>
  <section class="koc v-kart">
    <div class="koc-ust">
      <div>
        <h4><span aria-hidden="true">🧭</span> Bütçe koçu</h4>
        <p class="v-yardim">Bütçeni aşan bir şehir için ne yapabileceğini hesaplar.</p>
      </div>
      <button type="button" class="v-buton-ikincil" :disabled="yukleniyor" @click="sor">
        {{ yukleniyor ? 'Hesaplanıyor…' : sonuc ? 'Yeniden sor' : 'Bütçe koçuna sor' }}
      </button>
    </div>

    <p v-if="hata" class="v-hata">{{ hata }}</p>

    <div v-if="sonuc" class="koc-sonuc">
      <div class="durum" :class="sonuc.durum">
        <span>{{ sonuc.sehir }}{{ sonuc.secili_sehir_mi ? '' : ' (en üstteki öneri)' }}</span>
        <strong v-if="sonuc.durum === 'asiyor'">Bütçeyi {{ tl(sonuc.asim) }} aşıyor</strong>
        <strong v-else>Bütçene sığıyor · {{ tl(sonuc.kalan) }} kalıyor</strong>
      </div>

      <p class="metin">
        {{ sonuc.metin }}
        <span class="kaynak" :title="sonuc.metin_kaynagi === 'llm' ? 'Metni yapay zekâ yazdı; sayılar hesaplandı' : 'Hesaplanan sonuçtan üretilen metin'">
          {{ sonuc.metin_kaynagi === 'llm' ? '✦ AI' : 'Hesap' }}
        </span>
      </p>

      <ul v-if="sonuc.oneriler.length" class="oneriler">
        <li v-for="(o, i) in sonuc.oneriler" :key="i">
          <template v-if="o.tur === 'kisalt'">
            <span class="ikon" aria-hidden="true">🌙</span>
            <div>
              <strong>{{ o.gece }} gece kısalt</strong>
              <p>{{ o.kalan_gece }} gecelik seyahatle yaklaşık {{ tl(o.tasarruf_try) }} tasarruf;
                yeni toplam {{ tl(o.yeni_toplam) }}{{ o.butceye_giriyor ? ', bütçene giriyor.' : '.' }}</p>
            </div>
          </template>
          <template v-else-if="o.tur === 'sehir'">
            <span class="ikon" aria-hidden="true">🗺️</span>
            <div>
              <strong>{{ o.sehir }}: {{ tl(o.toplam) }}</strong>
              <p>Bütçene giriyor ({{ tl(o.tasarruf_try) }} daha ucuz).
                {{ o.benzer ? 'İlgi alanlarına neredeyse aynı ölçüde uyuyor.' : `İlgi uyumu ${o.tercih_farki} puan daha düşük.` }}</p>
            </div>
          </template>
          <template v-else-if="o.tur === 'kalem'">
            <span class="ikon" aria-hidden="true">📊</span>
            <div>
              <strong>En büyük kalem: {{ o.kalem_adi }} (%{{ o.oran }})</strong>
              <p>{{ o.tavsiye }}</p>
            </div>
          </template>
          <template v-else>
            <span class="ikon" aria-hidden="true">₺</span>
            <div>
              <strong>Bütçeyi {{ tl(o.gereken_artis) }} artır</strong>
              <p>Mevcut bütçenin %{{ o.yuzde }}'i kadar.</p>
            </div>
          </template>
        </li>
      </ul>
      <p class="v-yardim">Tutarlar öneri hesabındaki (bir kısmı tahmini) fiyatlara dayanır.</p>
    </div>
  </section>
</template>

<style scoped>
.koc {
  margin-bottom: 18px;
  padding: 18px 20px;
}
.koc-ust {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
h4 {
  margin: 0 0 4px;
  color: var(--v-ink);
  font-size: 17px;
}
.koc-ust p {
  margin: 0;
}
.koc-sonuc {
  margin-top: 16px;
}
.durum {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 14px;
  border-radius: 12px;
  font-size: 14px;
}
.durum.asiyor {
  background: #fbeef2;
  color: var(--v-pink-deep);
}
.durum.yetiyor {
  background: #e9f5f1;
  color: var(--v-mint);
}
.metin {
  margin: 14px 0;
  color: var(--v-ink);
  line-height: 1.55;
}
.kaynak {
  display: inline-block;
  margin-left: 6px;
  padding: 1px 8px;
  border-radius: 99px;
  background: var(--v-surface-soft);
  color: var(--v-lilac-deep);
  font-size: 12px;
  font-weight: 700;
  vertical-align: middle;
}
.oneriler {
  display: grid;
  gap: 10px;
  margin: 0 0 10px;
  padding: 0;
  list-style: none;
}
.oneriler li {
  display: flex;
  gap: 12px;
  padding: 12px 14px;
  border: 1px solid var(--v-line);
  border-radius: 14px;
}
.ikon {
  font-size: 20px;
}
.oneriler strong {
  color: var(--v-ink);
}
.oneriler p {
  margin: 3px 0 0;
  color: var(--v-muted);
  font-size: 14px;
}
</style>
