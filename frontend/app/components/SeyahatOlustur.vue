<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import type { Agirliklar, Kisilik } from '~/utils/kisilik'

const emit = defineEmits<{ (e: 'olusturuldu', id: number): void }>()
const route = useRoute()

// Kalkış havalimanı: HavalimaniSecici (dünyadaki tarifeli havalimanları, airports tablosu)

type Agirlik =
  | 'nature_weight'
  | 'food_weight'
  | 'history_weight'
  | 'nightlife_weight'

const ilgiAlanlari: { key: Agirlik; label: string; icon: string }[] = [
  { key: 'nature_weight', label: 'Doğa', icon: '🌿' },
  { key: 'food_weight', label: 'Yeme & içme', icon: '🍝' },
  { key: 'history_weight', label: 'Kültür & tarih', icon: '🏛️' },
  { key: 'nightlife_weight', label: 'Gece hayatı', icon: '🌙' }
]

const form = reactive({
  title: '',
  destination: '',
  start_date: '',
  end_date: '',
  origin_city: '',
  origin_airport_code: '',
  budget_try: 10000,
  people_count: 1,
  nature_weight: 25,
  food_weight: 25,
  history_weight: 25,
  nightlife_weight: 25
})

const yukleniyor = ref(false)
const mesaj = ref('')

// 9. hafta: seyahat kişiliği testi ağırlıkları doldurur
const testAcik = ref(false)
const kisilik = ref<Kisilik | null>(null)
function testiUygula(sonuc: { agirliklar: Agirliklar, kisilik: Kisilik }) {
  form.nature_weight = sonuc.agirliklar.nature
  form.food_weight = sonuc.agirliklar.food
  form.history_weight = sonuc.agirliklar.history
  form.nightlife_weight = sonuc.agirliklar.nightlife
  kisilik.value = sonuc.kisilik
  testAcik.value = false
}
const basarili = ref(false)

const toplamAgirlik = computed(() =>
  Number(form.nature_weight) +
  Number(form.food_weight) +
  Number(form.history_weight) +
  Number(form.nightlife_weight)
)

// Ana sayfadaki arama çubuğundan gelen bilgilerle formu doldur
onMounted(() => {
  const q = route.query
  const metin = (v: unknown) => (typeof v === 'string' ? v : '')
  // Ana sayfada seçilen kalkış havalimanı
  if (/^[A-Z]{3}$/.test(metin(q.origin_airport_code))) {
    form.origin_airport_code = metin(q.origin_airport_code)
    form.origin_city = metin(q.origin_city)
  }
  if (metin(q.destination)) form.destination = metin(q.destination)
  if (metin(q.start_date)) form.start_date = metin(q.start_date)
  if (metin(q.end_date)) form.end_date = metin(q.end_date)
  if (Number(q.people_count) > 0) form.people_count = Number(q.people_count)
  if (Number(q.budget_try) > 0) form.budget_try = Number(q.budget_try)
})

// Kaydırıcıları toplam 100 olacak şekilde orantılı ayarlar
function dengele() {
  const toplam = toplamAgirlik.value
  if (toplam <= 0) {
    for (const a of ilgiAlanlari) form[a.key] = 25
    return
  }
  let kalan = 100
  ilgiAlanlari.forEach((a, i) => {
    const yeni = i === ilgiAlanlari.length - 1
      ? kalan
      : Math.round((Number(form[a.key]) / toplam) * 100)
    form[a.key] = Math.max(0, yeni)
    kalan -= form[a.key]
  })
}

const gunSayisi = computed(() => {
  if (!form.start_date || !form.end_date) return 0
  const fark = (Date.parse(form.end_date) - Date.parse(form.start_date)) / 86400000
  return fark > 0 ? Math.round(fark) + 1 : 0
})

const bugun = new Date().toISOString().slice(0, 10)

async function seyahatOlustur() {
  mesaj.value = ''
  basarili.value = false

  if (toplamAgirlik.value !== 100) {
    mesaj.value = 'İlgi alanlarının toplamı 100 olmalıdır.'
    return
  }

  if (!/^[A-Z]{3}$/.test(form.origin_airport_code)) {
    mesaj.value = 'Kalkış şehrini listeden seç.'
    return
  }

  if (form.end_date <= form.start_date) {
    mesaj.value = 'Dönüş tarihi gidiş tarihinden sonra olmalıdır.'
    return
  }

  yukleniyor.value = true

  try {
    const response = await fetch('/api/trips', {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(form)
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({}))

      throw new Error(
        error.message || error.statusMessage ||
          (typeof error.detail === 'string' ? error.detail : '') ||
          `Seyahat oluşturulamadı (${response.status})`
      )
    }

    const yeniSeyahat = await response.json()
    basarili.value = true
    mesaj.value = 'Seyahatin başarıyla oluşturuldu!'
    emit('olusturuldu', yeniSeyahat.id)
  } catch (error) {
    mesaj.value = error instanceof Error
      ? error.message
      : 'Bir hata oluştu.'
  } finally {
    yukleniyor.value = false
  }
}
</script>

<template>
  <section class="yeni">
    <header class="yeni-ust">
      <span class="v-ust-yazi">Yeni seyahat</span>
      <h1 class="v-baslik">Sıradaki durağın <em>neresi?</em></h1>
      <p>Tarihlerini ve bütçeni gir; şehir seçmediysen sana en uygun şehirleri biz önerelim.</p>
    </header>

    <form class="yeni-izgara" @submit.prevent="seyahatOlustur">
      <div class="v-kart bolum">
        <h2>Seyahat bilgileri</h2>

        <div class="alan">
          <label class="v-etiket" for="trip-title">Seyahatin adı</label>
          <input id="trip-title" v-model="form.title" class="v-input" required maxlength="150"
            placeholder="Örn. Arkadaşlarla yaz tatili">
        </div>

        <div class="alan">
          <span class="v-etiket">Nereye?</span>
          <SehirSecici v-model="form.destination" id-on-eki="yeni-seyahat" />
          <p class="v-yardim">Karar vermediysen boş bırak; sana uygun şehirleri biz önerelim.</p>
        </div>

        <div class="ikili">
          <div class="alan">
            <label class="v-etiket" for="trip-start">Gidiş</label>
            <input id="trip-start" v-model="form.start_date" class="v-input" type="date" :min="bugun" required>
          </div>
          <div class="alan">
            <label class="v-etiket" for="trip-end">Dönüş</label>
            <input id="trip-end" v-model="form.end_date" class="v-input" type="date"
              :min="form.start_date || bugun" required>
          </div>
        </div>
        <p v-if="gunSayisi" class="v-yardim gun">{{ gunSayisi }} gün, {{ gunSayisi - 1 }} gece</p>

        <div class="alan">
          <label class="v-etiket" for="trip-origin">Nereden kalkıyorsun?</label>
          <HavalimaniSecici id="trip-origin" v-model="form.origin_airport_code"
            v-model:sehir="form.origin_city" required />
          <p v-if="form.origin_airport_code" class="v-yardim">
            Havalimanı: <strong>{{ form.origin_airport_code }}</strong>
          </p>
        </div>

        <div class="ikili">
          <div class="alan">
            <label class="v-etiket" for="trip-budget">Toplam bütçe (₺)</label>
            <input id="trip-budget" v-model.number="form.budget_try" class="v-input" type="number"
              min="0.01" step="any" inputmode="decimal" required>
          </div>
          <div class="alan">
            <label class="v-etiket" for="trip-people">Kişi sayısı</label>
            <input id="trip-people" v-model.number="form.people_count" class="v-input" type="number"
              min="1" step="1" required>
          </div>
        </div>
      </div>

      <aside class="v-kart bolum yan">
        <h2>Nelerden hoşlanırsın?</h2>
        <p class="v-yardim ust-not">Şehir önerileri bu dağılıma göre puanlanır.</p>

        <button type="button" class="kisilik-dugme" @click="testAcik = true">
          <span aria-hidden="true">✦</span>
          {{ kisilik ? 'Testi yeniden çöz' : 'Emin değil misin? 5 soruluk kişilik testini çöz' }}
        </button>
        <p v-if="kisilik" class="kisilik-etiket">
          {{ kisilik.ikon }} <strong>{{ kisilik.ad }}</strong> · ağırlıklar testine göre ayarlandı
        </p>
        <KisilikTesti v-if="testAcik" @uygula="testiUygula" @kapat="testAcik = false" />

        <label v-for="alan in ilgiAlanlari" :key="alan.key" class="ilgi" :for="`weight-${alan.key}`">
          <span class="ilgi-ad"><span class="ilgi-ikon">{{ alan.icon }}</span>{{ alan.label }}</span>
          <strong>{{ form[alan.key] }}</strong>
          <input :id="`weight-${alan.key}`" v-model.number="form[alan.key]" type="range"
            min="0" max="100" step="5" :aria-label="alan.label">
        </label>

        <div class="toplam">
          <span>Toplam</span>
          <strong :class="toplamAgirlik === 100 ? 'iyi' : 'kotu'">{{ toplamAgirlik }} / 100</strong>
        </div>
        <div class="cubuk"><div :style="{ width: `${Math.min(100, toplamAgirlik)}%` }" /></div>
        <button v-if="toplamAgirlik !== 100" type="button" class="v-buton-ikincil dengele" @click="dengele">
          Toplamı 100 yap
        </button>

        <button type="submit" class="v-buton gonder" :disabled="yukleniyor || toplamAgirlik !== 100">
          {{ yukleniyor ? 'Oluşturuluyor…' : 'Seyahatimi oluştur' }}
        </button>

        <p v-if="mesaj" role="status" :class="basarili ? 'v-bilgi' : 'v-hata'">{{ mesaj }}</p>
      </aside>
    </form>
  </section>
</template>

<style scoped>
.kisilik-dugme {
  width: 100%;
  margin: 4px 0 14px;
  padding: 11px 14px;
  border: 1px dashed var(--v-lilac);
  border-radius: 14px;
  background: var(--v-surface-soft);
  color: var(--v-lilac-deep);
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}
.kisilik-dugme:hover {
  background: #f0ebf9;
}
.kisilik-etiket {
  margin: -6px 0 14px;
  color: var(--v-muted);
  font-size: 14px;
}
.yeni-ust {
  max-width: 680px;
  margin-bottom: 24px;
}

.yeni-ust h1 {
  margin-top: 8px;
}

.yeni-ust h1 em {
  color: var(--v-lilac-deep);
  font-family: var(--v-font-accent);
  font-weight: 400;
}

.yeni-ust p {
  margin: 10px 0 0;
  color: var(--v-muted);
  line-height: 1.6;
}

.yeni-izgara {
  display: grid;
  grid-template-columns: minmax(0, 1.6fr) minmax(280px, 1fr);
  gap: 24px;
  align-items: start;
}

.bolum {
  display: grid;
  gap: 18px;
  padding: clamp(20px, 3vw, 30px);
}

.bolum h2 {
  margin: 0;
  font-size: 18px;
  font-weight: 800;
}

.ikili {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.gun {
  margin-top: -8px;
}

.yan {
  position: sticky;
  top: 90px;
  gap: 14px;
}

.ust-not {
  margin-top: -10px;
}

.ilgi {
  display: grid;
  grid-template-columns: 1fr auto;
  align-items: center;
  gap: 6px 10px;
  cursor: pointer;
}

.ilgi-ad {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-size: 14px;
  font-weight: 700;
}

.ilgi-ikon {
  display: inline-grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 10px;
  background: var(--v-surface-soft);
}

.ilgi strong {
  color: var(--v-lilac-deep);
}

.ilgi input {
  grid-column: 1 / -1;
  width: 100%;
  accent-color: var(--v-lilac);
}

.toplam {
  display: flex;
  justify-content: space-between;
  padding-top: 12px;
  border-top: 1px solid var(--v-line);
  font-size: 14px;
}

.iyi { color: var(--v-mint); }
.kotu { color: var(--v-pink-deep); }

.cubuk {
  height: 6px;
  overflow: hidden;
  border-radius: 99px;
  background: #eceaf3;
}

.cubuk div {
  height: 100%;
  background: var(--v-gradient-button);
  transition: width 0.2s;
}

.dengele {
  justify-content: center;
}

.gonder {
  width: 100%;
  margin-top: 4px;
}

@media (max-width: 900px) {
  .yeni-izgara { grid-template-columns: 1fr; }
  .yan { position: static; }
}

@media (max-width: 520px) {
  .ikili { grid-template-columns: 1fr; }
}
</style>
