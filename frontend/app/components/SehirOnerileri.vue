<script setup lang="ts">
// 5. Hafta: Sonuç ekranı. Tüm aday şehirlerin maliyeti ve puanı.
// İyileştirmeler: sade kartlar (döküm "Detay"da), fotoğraf, filtre/sıralama,
// en fazla 3 şehri yan yana karşılaştırma, tahmini fiyat rozetleri, eskime uyarısı.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

interface Oneri {
  id: number
  destination_id: number
  city: string
  country: string
  flight_cost: number | string
  accommodation_cost: number | string
  food_cost: number | string
  activity_cost: number | string
  local_transport_cost: number | string
  total_cost: number | string
  remaining_budget: number | string
  preference_score: number | string
  budget_fit_score: number | string
  overall_score: number | string
  is_selected: boolean
  // Fiyatın kaynağı: 'kayitli' (kullanıcının kaydettiği), 'kismen', 'sehir', 'tahmini'
  flight_source?: string | null
  accommodation_source?: string | null
  food_source?: string | null
  // 6. hafta (Kişi B): "Bu şehir neden uygun?"
  ai_explanation?: string | null
  ai_explanation_source?: 'llm' | 'kural' | null
}

const props = defineProps<{ tripId: number; isOwner: boolean }>()
const emit = defineEmits<{ (e: 'secildi', destinationId: number): void }>()

const oneriler = ref<Oneri[]>([])
const yukleniyor = ref(false)
const hesaplaniyor = ref(false)
const secilenId = ref<number | null>(null)
const hata = ref('')
const hepsiniGoster = ref(false)
const aciklamaYaziliyor = ref(false)

const ILK_GOSTERILEN = 6
const KARSILASTIRMA_EN_FAZLA = 3

const eski = ref(false) // seyahat değişti, öneriler yeniden hesaplanmalı
const acikDetay = ref<number | null>(null)
const karsilastirilan = ref<number[]>([])
const karsilastirmaAcik = ref(false)
const sadeceButceyeSiganlar = ref(false)
const siralama = ref<'puan' | 'ucuz' | 'ilgi' | 'ucus'>('puan')
const ulkeFiltresi = ref('')
const { fotolar, getir: fotoGetir } = useSehirFotografi()

const ulkeler = computed(() =>
  [...new Set(oneriler.value.map(o => o.country))].sort((a, b) => a.localeCompare(b, 'tr'))
)

const filtrelenmis = computed(() => {
  let liste = [...oneriler.value]
  if (sadeceButceyeSiganlar.value) liste = liste.filter(o => Number(o.remaining_budget) >= 0)
  if (ulkeFiltresi.value) liste = liste.filter(o => o.country === ulkeFiltresi.value)
  const sayi = (v: number | string) => Number(v)
  const siralayici: Record<typeof siralama.value, (a: Oneri, b: Oneri) => number> = {
    puan: (a, b) => sayi(b.overall_score) - sayi(a.overall_score),
    ucuz: (a, b) => sayi(a.total_cost) - sayi(b.total_cost),
    ilgi: (a, b) => sayi(b.preference_score) - sayi(a.preference_score),
    // Uçuş maliyeti mesafeyle arttığı için "en yakın" yerine geçer
    ucus: (a, b) => sayi(a.flight_cost) - sayi(b.flight_cost)
  }
  return liste.sort(siralayici[siralama.value])
})

const karsilastirmaListesi = computed(() =>
  karsilastirilan.value
    .map(id => oneriler.value.find(o => o.id === id))
    .filter((o): o is Oneri => !!o)
)

function karsilastirmayaEkle(id: number) {
  if (karsilastirilan.value.includes(id)) {
    karsilastirilan.value = karsilastirilan.value.filter(x => x !== id)
  } else if (karsilastirilan.value.length < KARSILASTIRMA_EN_FAZLA) {
    karsilastirilan.value = [...karsilastirilan.value, id]
  }
  if (karsilastirilan.value.length < 2) karsilastirmaAcik.value = false
}

// Karşılaştırma ekranın ortasında açılan pencerede gösterilir
const kapatButonu = ref<HTMLButtonElement | null>(null)

function karsilastirmayiAc() {
  if (karsilastirmaListesi.value.length < 2) return
  karsilastirmaAcik.value = true
  nextTick(() => kapatButonu.value?.focus())
}

function escIleKapat(e: KeyboardEvent) {
  if (e.key === 'Escape') karsilastirmaAcik.value = false
}

watch(karsilastirmaAcik, acik => {
  if (!import.meta.client) return
  document.body.style.overflow = acik ? 'hidden' : ''
  if (acik) window.addEventListener('keydown', escIleKapat)
  else window.removeEventListener('keydown', escIleKapat)
})

onBeforeUnmount(() => {
  document.body.style.overflow = ''
  window.removeEventListener('keydown', escIleKapat)
})

async function karsilastirmadanSec(o: Oneri) {
  await sec(o)
  karsilastirmaAcik.value = false
}

// Karşılaştırma tablosunun satırları; en iyi değer vurgulanır
const KARSILASTIRMA_SATIRLARI = [
  { anahtar: 'total_cost', ad: 'Toplam', para: true, enIyi: 'kucuk' },
  { anahtar: 'flight_cost', ad: 'Uçuş', para: true, enIyi: 'kucuk' },
  { anahtar: 'accommodation_cost', ad: 'Konaklama', para: true, enIyi: 'kucuk' },
  { anahtar: 'food_cost', ad: 'Yemek', para: true, enIyi: 'kucuk' },
  { anahtar: 'activity_cost', ad: 'Aktivite', para: true, enIyi: 'kucuk' },
  { anahtar: 'local_transport_cost', ad: 'Şehir içi', para: true, enIyi: 'kucuk' },
  { anahtar: 'remaining_budget', ad: 'Kalan bütçe', para: true, enIyi: 'buyuk' },
  { anahtar: 'preference_score', ad: 'İlgi uyumu', para: false, enIyi: 'buyuk' },
  { anahtar: 'budget_fit_score', ad: 'Bütçe uyumu', para: false, enIyi: 'buyuk' },
  { anahtar: 'overall_score', ad: 'Genel puan', para: false, enIyi: 'buyuk' }
] as const

function enIyiMi(satir: typeof KARSILASTIRMA_SATIRLARI[number], oneri: Oneri) {
  const degerler = karsilastirmaListesi.value.map(o => Number(o[satir.anahtar]))
  const hedef = satir.enIyi === 'kucuk' ? Math.min(...degerler) : Math.max(...degerler)
  return Number(oneri[satir.anahtar]) === hedef
}

// Hangi kalemler tahmin? (kullanıcının kaydettiği uçuş/otel yoksa tahmin kullanılır)
function tahminiKalemler(o: Oneri) {
  const kalemler: string[] = []
  if (o.flight_source !== 'kayitli') kalemler.push(o.flight_source === 'kismen' ? 'uçuşun bir yönü' : 'uçuş')
  if (o.accommodation_source !== 'kayitli') kalemler.push('konaklama')
  if (o.food_source === 'tahmini') kalemler.push('yemek')
  return kalemler
}

function kaynakYaz(anahtar: string, o: Oneri) {
  if (anahtar === 'flight_cost') {
    return o.flight_source === 'kayitli' ? 'kaydettiğin uçuş' : o.flight_source === 'kismen' ? 'kısmen tahmini' : 'tahmini'
  }
  if (anahtar === 'accommodation_cost') return o.accommodation_source === 'kayitli' ? 'kaydettiğin otel' : 'tahmini'
  if (anahtar === 'food_cost') return o.food_source === 'tahmini' ? 'tahmini' : 'şehir ortalaması'
  if (anahtar === 'activity_cost') return 'gezilecek yer ücretleri'
  return 'şehir ortalaması'
}

watch(karsilastirmaListesi, liste => liste.forEach(o => fotoGetir(o.destination_id, o.city, o.country)))

const PARCALAR = [
  { anahtar: 'flight_cost', ad: 'Uçuş', renk: '#8fa9dc' },
  { anahtar: 'accommodation_cost', ad: 'Konaklama', renk: '#b7a6e0' },
  { anahtar: 'food_cost', ad: 'Yemek', renk: '#eeb3c6' },
  { anahtar: 'activity_cost', ad: 'Aktivite', renk: '#93cbbd' },
  { anahtar: 'local_transport_cost', ad: 'Şehir içi', renk: '#efc98f' }
] as const

const gorunenler = computed(() =>
  hepsiniGoster.value ? filtrelenmis.value : filtrelenmis.value.slice(0, ILK_GOSTERILEN)
)

watch(gorunenler, liste => liste.forEach(o => fotoGetir(o.destination_id, o.city, o.country)))

function tl(deger: number | string) {
  return new Intl.NumberFormat('tr-TR', {
    style: 'currency',
    currency: 'TRY',
    maximumFractionDigits: 0
  }).format(Number(deger))
}

function yuzde(parca: number | string, toplam: number | string) {
  const t = Number(toplam)
  return t > 0 ? (Number(parca) / t) * 100 : 0
}

async function istek(url: string, method: 'GET' | 'POST') {
  const response = await fetch(url, { method, credentials: 'include' })
  const veri = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(veri?.message || `İstek başarısız (${response.status}).`)
  }
  return veri
}

async function getir() {
  yukleniyor.value = true
  hata.value = ''
  try {
    const veri = await istek(`/api/trips/${props.tripId}/options`, 'GET')
    oneriler.value = veri.options ?? []
    eski.value = !!veri.stale
  } catch (e) {
    hata.value = e instanceof Error ? e.message : 'Bir hata oluştu.'
  } finally {
    yukleniyor.value = false
  }
}

async function hesapla() {
  hesaplaniyor.value = true
  hata.value = ''
  try {
    const veri = await istek(`/api/trips/${props.tripId}/options`, 'POST')
    oneriler.value = veri.options ?? []
    eski.value = false
    hepsiniGoster.value = false
    karsilastirilan.value = []
    karsilastirmaAcik.value = false
  } catch (e) {
    hata.value = e instanceof Error ? e.message : 'Bir hata oluştu.'
  } finally {
    hesaplaniyor.value = false
  }
  if (oneriler.value.length) aciklamalariIyilestir()
}

// 6. hafta (Kişi B): kartlar hemen kurallarla yazılmış açıklamayla gelir;
// arkadan yapay zekâ ilk şehirler için daha doğal açıklama yazar.
// Hata olursa kurallarla yazılan açıklama kalır, kullanıcıya hata gösterilmez.
async function aciklamalariIyilestir() {
  aciklamaYaziliyor.value = true
  try {
    const veri = await istek(`/api/trips/${props.tripId}/options/aciklama`, 'POST')
    const yeni = new Map<number, string>(
      (veri.explanations ?? []).map((a: { id: number; ai_explanation: string }) => [a.id, a.ai_explanation])
    )
    oneriler.value = oneriler.value.map(o =>
      yeni.has(o.id) ? { ...o, ai_explanation: yeni.get(o.id), ai_explanation_source: 'llm' } : o
    )
  } catch {
    // sessizce geç
  } finally {
    aciklamaYaziliyor.value = false
  }
}

async function sec(oneri: Oneri) {
  secilenId.value = oneri.id
  hata.value = ''
  try {
    await istek(`/api/trips/${props.tripId}/options/${oneri.id}/select`, 'POST')
    oneriler.value = oneriler.value.map(o => ({ ...o, is_selected: o.id === oneri.id }))
    emit('secildi', oneri.destination_id)
  } catch (e) {
    hata.value = e instanceof Error ? e.message : 'Şehir seçilemedi.'
  } finally {
    secilenId.value = null
  }
}

onMounted(getir)
</script>

<template>
  <div class="oneriler">
    <!-- Seyahat değişti: eski öneriler -->
    <div v-if="eski && oneriler.length" class="eski-uyari" role="status">
      <span>⚠ Seyahat bilgilerin, uçuş/otel seçimin ya da ilgi alanların değişti. Bu öneriler eski bilgilere göre.</span>
      <button v-if="isOwner" type="button" class="v-buton kucuk" :disabled="hesaplaniyor" @click="hesapla">
        {{ hesaplaniyor ? 'Hesaplanıyor…' : 'Yeniden hesapla' }}
      </button>
    </div>

    <div class="ust-bar">
      <div>
        <p v-if="oneriler.length" class="aciklama">
          {{ oneriler.length }} şehir · Genel puan = %60 ilgi alanı uyumu + %40 bütçe uyumu
        </p>
        <p v-if="aciklamaYaziliyor" class="aciklama ai-yaziyor">✨ Yapay zekâ açıklamaları yazıyor…</p>
        <p v-else-if="!oneriler.length && !yukleniyor" class="aciklama">
          Henüz öneri hesaplanmadı. Bütçene ve ilgi alanlarına göre
          tüm şehirleri hesaplamak için butona bas.
        </p>
      </div>

      <button
        v-if="isOwner && (!eski || !oneriler.length)"
        type="button"
        :class="oneriler.length ? 'v-buton-ikincil' : 'v-buton'"
        :disabled="hesaplaniyor"
        @click="hesapla"
      >
        {{ hesaplaniyor ? 'Hesaplanıyor…' : oneriler.length ? '↻ Yeniden hesapla' : 'Önerileri hesapla' }}
      </button>
    </div>

    <div v-if="hata" class="v-hata">{{ hata }}</div>

    <!-- İskelet -->
    <div v-if="yukleniyor || (hesaplaniyor && !oneriler.length)" class="kartlar" aria-busy="true">
      <div v-for="n in 3" :key="n" class="v-iskelet iskelet-kart" />
    </div>

    <!-- Filtre ve sıralama -->
    <div v-if="oneriler.length" class="filtreler">
      <button
        type="button"
        class="v-cip v-cip-kucuk"
        :class="{ aktif: sadeceButceyeSiganlar }"
        :aria-pressed="sadeceButceyeSiganlar"
        @click="sadeceButceyeSiganlar = !sadeceButceyeSiganlar"
      >
        ₺ Bütçeme sığanlar
      </button>
      <label class="secim">
        <span>Sırala</span>
        <select v-model="siralama" class="v-input">
          <option value="puan">En uygun (genel puan)</option>
          <option value="ucuz">En ucuz</option>
          <option value="ilgi">İlgi alanıma en uygun</option>
          <option value="ucus">En yakın (uçuşu en ucuz)</option>
        </select>
      </label>
      <label class="secim">
        <span>Ülke</span>
        <select v-model="ulkeFiltresi" class="v-input">
          <option value="">Tümü</option>
          <option v-for="u in ulkeler" :key="u" :value="u">{{ u }}</option>
        </select>
      </label>
      <span class="sonuc-sayisi">
        {{ filtrelenmis.length }} sonuç · yan yana görmek için kartlarda <strong>+ Karşılaştır</strong>'a bas
      </span>
    </div>

    <p v-if="oneriler.length && !filtrelenmis.length" class="v-bilgi">
      Bu filtrelere uyan şehir yok. Filtreleri gevşetmeyi dene.
    </p>


    <div class="kartlar">
      <article
        v-for="oneri in gorunenler"
        :key="oneri.id"
        class="kart"
        :class="{ secili: oneri.is_selected, listede: karsilastirilan.includes(oneri.id) }"
      >
        <div
          class="kart-foto"
          :style="fotolar[oneri.destination_id]?.url
            ? { backgroundImage: `url(${fotolar[oneri.destination_id]!.url})` }
            : { background: sehirGecisi(oneri.destination_id) }"
        >
          <span class="sira">#{{ oneriler.indexOf(oneri) + 1 }}</span>
          <span class="genel-puan" title="Genel puan (100 üzerinden)">{{ Math.round(Number(oneri.overall_score)) }}</span>
          <span v-if="oneri.is_selected" class="secili-rozet">✓ Seçili şehir</span>
        </div>

        <div class="kart-govde">
          <header class="kart-baslik">
            <div>
              <h4>{{ oneri.city }}</h4>
              <span class="ulke">{{ oneri.country }}</span>
            </div>
            <button
              type="button"
              class="karsilastir-dugme"
              :class="{ ekli: karsilastirilan.includes(oneri.id) }"
              :aria-pressed="karsilastirilan.includes(oneri.id)"
              :disabled="!karsilastirilan.includes(oneri.id) && karsilastirilan.length >= KARSILASTIRMA_EN_FAZLA"
              :title="!karsilastirilan.includes(oneri.id) && karsilastirilan.length >= KARSILASTIRMA_EN_FAZLA ? 'En fazla 3 şehir karşılaştırılabilir' : ''"
              @click="karsilastirmayaEkle(oneri.id)"
            >
              {{ karsilastirilan.includes(oneri.id) ? '✓ Listede' : '+ Karşılaştır' }}
            </button>
          </header>

          <div class="ana-rakam">
            <div>
              <span>Toplam</span>
              <strong>{{ tl(oneri.total_cost) }}</strong>
            </div>
            <span
              v-if="tahminiKalemler(oneri).length"
              class="v-tahmini"
              :title="`Bu tutarda ${tahminiKalemler(oneri).join(', ')} tahmini. Uçuş ya da otel kaydedersen gerçek fiyatın kullanılır.`"
            >
              ≈ tahmini
            </span>
          </div>

          <div class="mini-rakamlar">
            <span :class="{ eksi: Number(oneri.remaining_budget) < 0 }">
              {{ Number(oneri.remaining_budget) < 0 ? 'Bütçeyi aşıyor' : 'Kalan' }}
              <strong>{{ tl(Math.abs(Number(oneri.remaining_budget))) }}</strong>
            </span>
            <span>İlgi uyumu <strong>%{{ Math.round(Number(oneri.preference_score)) }}</strong></span>
          </div>

          <p v-if="oneri.ai_explanation" class="neden">
            <span class="neden-baslik">{{ oneri.ai_explanation_source === 'llm' ? '✨ ' : '' }}Neden {{ oneri.city }}?</span>
            {{ oneri.ai_explanation }}
          </p>

          <button
            type="button"
            class="detay-buton"
            :aria-expanded="acikDetay === oneri.id"
            @click="acikDetay = acikDetay === oneri.id ? null : oneri.id"
          >
            {{ acikDetay === oneri.id ? 'Detayı gizle ▲' : 'Maliyet detayı ▼' }}
          </button>

          <div v-if="acikDetay === oneri.id" class="detay">
            <div class="grafik" role="img" :aria-label="`${oneri.city} maliyet dağılımı`">
              <span
                v-for="p in PARCALAR"
                :key="p.anahtar"
                :style="{ width: yuzde(oneri[p.anahtar], oneri.total_cost) + '%', background: p.renk }"
                :title="`${p.ad}: ${tl(oneri[p.anahtar])}`"
              ></span>
            </div>
            <ul class="dokum">
              <li v-for="p in PARCALAR" :key="p.anahtar">
                <i :style="{ background: p.renk }"></i>
                <span>{{ p.ad }} <small>· {{ kaynakYaz(p.anahtar, oneri) }}</small></span>
                <strong>{{ tl(oneri[p.anahtar]) }}</strong>
              </li>
            </ul>
            <p class="butce-uyum">Bütçe uyumu: %{{ Math.round(Number(oneri.budget_fit_score)) }}</p>
          </div>

          <button
            v-if="isOwner"
            type="button"
            class="sec-buton"
            :disabled="oneri.is_selected || secilenId !== null"
            @click="sec(oneri)"
          >
            {{ oneri.is_selected ? '✓ Seçildi' : secilenId === oneri.id ? 'Seçiliyor…' : 'Bu şehri seç' }}
          </button>
        </div>
      </article>
    </div>

    <button
      v-if="filtrelenmis.length > ILK_GOSTERILEN"
      type="button"
      class="v-buton-ikincil hepsi-buton"
      @click="hepsiniGoster = !hepsiniGoster"
    >
      {{ hepsiniGoster ? 'Daha az göster' : `Tüm şehirleri göster (${filtrelenmis.length})` }}
    </button>

    <!-- Karşılaştırma çubuğu -->
    <div v-if="karsilastirilan.length" class="karsilastir-cubuk" role="region" aria-label="Karşılaştırma">
      <div class="cubuk-sol">
        <span class="cubuk-yazi">
          {{ karsilastirilan.length < 2 ? 'Karşılaştırmak için 1 şehir daha seç' : `${karsilastirilan.length} şehir hazır` }}
          <small>(en fazla {{ KARSILASTIRMA_EN_FAZLA }})</small>
        </span>
        <div class="cubuk-sehirler">
          <span v-for="o in karsilastirmaListesi" :key="o.id" class="cubuk-sehir">
            {{ o.city }}
            <button type="button" :aria-label="`${o.city} listeden çıkar`" @click="karsilastirmayaEkle(o.id)">✕</button>
          </span>
        </div>
      </div>
      <div class="cubuk-butonlar">
        <button type="button" class="temizle" @click="karsilastirilan = []; karsilastirmaAcik = false">Temizle</button>
        <button
          type="button"
          class="v-buton kucuk"
          :disabled="karsilastirilan.length < 2"
          @click="karsilastirmayiAc"
        >
          Karşılaştır ({{ karsilastirilan.length }})
        </button>
      </div>
    </div>

    <!-- Karşılaştırma penceresi (ekranın ortasında açılır) -->
    <Teleport to="body">
      <div
        v-if="karsilastirmaAcik && karsilastirmaListesi.length >= 2"
        class="pencere-arka"
        @click.self="karsilastirmaAcik = false"
      >
        <section
          class="karsilastirma"
          role="dialog"
          aria-modal="true"
          aria-labelledby="karsilastirma-baslik"
        >
      <div class="karsilastirma-ust">
        <div>
          <h4 id="karsilastirma-baslik">Şehirleri karşılaştır</h4>
          <p>Yeşil olan değer o satırdaki en iyisi.</p>
        </div>
        <button ref="kapatButonu" type="button" class="kapat" aria-label="Kapat" @click="karsilastirmaAcik = false">✕</button>
      </div>
      <div class="tablo-kap">
        <table>
          <thead>
            <tr>
              <th scope="col"></th>
              <th v-for="o in karsilastirmaListesi" :key="o.id" scope="col">
                <div
                  class="tablo-foto"
                  :style="fotolar[o.destination_id]?.url
                    ? { backgroundImage: `url(${fotolar[o.destination_id]!.url})` }
                    : { background: sehirGecisi(o.destination_id) }"
                />
                {{ o.city }}
                <small>{{ o.country }}</small>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="satir in KARSILASTIRMA_SATIRLARI" :key="satir.anahtar">
              <th scope="row">{{ satir.ad }}</th>
              <td
                v-for="o in karsilastirmaListesi"
                :key="o.id"
                :class="{ eniyi: enIyiMi(satir, o), eksi: satir.anahtar === 'remaining_budget' && Number(o.remaining_budget) < 0 }"
              >
                {{ satir.para ? tl(o[satir.anahtar]) : `%${Math.round(Number(o[satir.anahtar]))}` }}
              </td>
            </tr>
            <tr v-if="isOwner">
              <th scope="row"></th>
              <td v-for="o in karsilastirmaListesi" :key="o.id">
                <button
                  type="button"
                  class="v-buton kucuk"
                  :disabled="o.is_selected || secilenId !== null"
                  @click="karsilastirmadanSec(o)"
                >
                  {{ o.is_selected ? '✓ Seçili' : secilenId === o.id ? 'Seçiliyor…' : 'Bu şehri seç' }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
        </section>
      </div>
    </Teleport>
  </div>
</template>

<style scoped src="../assets/css/bilesenler/SehirOnerileri.css"></style>
