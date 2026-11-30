<script setup lang="ts">
// 6. hafta (Kişi B): seyahatin kayıtlı rotası.
// Harita + günler, sürüm geçmişi ve "rotada ne değişsin?" kutusu (AI).
// Asistan balonundan rota değiştirilirse 'rota-guncellendi' durumu değişir
// ve bu bileşen haritayı yeniden yükler.
import { computed, onMounted, ref, watch } from 'vue'

interface Durak {
  order: number
  place_id: number
  name: string
  category: string | null
  latitude: number
  longitude: number
  visit_minutes: number
  distance_from_previous_km: number
  travel_minutes: number
}

interface Gun {
  day: number
  places: Durak[]
  visit_minutes: number
  travel_minutes: number
  total_minutes: number
  distance_km: number
}

interface Rota {
  version: number
  city: string
  destination_id: number
  days: number
  hours_per_day: number
  total_distance_km: number
  total_travel_minutes: number
  routed_places: number
  user_request: string | null
  filter_summary: string
  itinerary: Gun[]
}

interface Surum {
  version: number
  user_request: string | null
  filter_summary: string
  city: string
  destination_id: number
  routed_places: number
  created_at: string
}

interface Cevap {
  can_edit: boolean
  outdated: boolean
  selected_destination_id: number | null
  itinerary: Rota | null
  versions: Surum[]
}

const props = defineProps<{ tripId: number }>()

const KATEGORI: Record<string, string> = {
  tarih: '🏛️ Tarih/kültür',
  'doğa': '🌿 Doğa',
  yemek: '🍽️ Yeme-içme',
  gece_hayati: '🌙 Gece hayatı'
}
const ORNEKLER = ['Müze yerine kafe olsun', 'Daha sakin bir program', 'Gece hayatı da ekle', 'Rotayı ilk haline döndür']

const veri = ref<Cevap | null>(null)
const aktifGun = ref(0)
const yukleniyor = ref(true)
const calisiyor = ref(false)
const hata = ref('')
const istek = ref('')
const asistanCevabi = ref<{ metin: string; kaynak: string | null } | null>(null)
const seciliSurum = ref<number | null>(null)

const rota = computed(() => veri.value?.itinerary ?? null)
const sonSurum = computed(() => veri.value?.versions[0]?.version ?? null)
const eskiSurumde = computed(() => rota.value && sonSurum.value !== null && rota.value.version !== sonSurum.value)
const seciliGun = computed(() => rota.value?.itinerary[aktifGun.value] ?? null)

// Asistan balonu rotayı değiştirdiğinde (AiSohbet) burası haberdar olur
const rotaGuncellendi = useState<{ trip_id: number; version: number; zaman: number } | null>('rota-guncellendi', () => null)

function sureYaz(dakika: number) {
  const dk = Math.round(dakika)
  if (dk < 60) return `${dk} dk`
  const saat = Math.floor(dk / 60)
  const kalan = dk % 60
  return kalan ? `${saat} sa ${kalan} dk` : `${saat} sa`
}

function tarihYaz(iso: string) {
  return new Intl.DateTimeFormat('tr-TR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
    .format(new Date(iso))
}

function hataMesaji(err: any, varsayilan: string) {
  return err?.data?.message || err?.message || varsayilan
}

async function yukle(surum?: number | null) {
  hata.value = ''
  try {
    const sorgu = surum ? `?version=${surum}` : ''
    veri.value = await $fetch<Cevap>(`/api/trips/${props.tripId}/itinerary${sorgu}`)
    seciliSurum.value = veri.value.itinerary?.version ?? null
    if (aktifGun.value >= (veri.value.itinerary?.itinerary.length ?? 0)) aktifGun.value = 0
  } catch (err) {
    hata.value = hataMesaji(err, 'Rota yüklenemedi.')
  } finally {
    yukleniyor.value = false
  }
}

async function olustur() {
  calisiyor.value = true
  hata.value = ''
  asistanCevabi.value = null
  try {
    await $fetch(`/api/trips/${props.tripId}/itinerary`, { method: 'POST', body: {} })
    aktifGun.value = 0
    await yukle()
  } catch (err) {
    hata.value = hataMesaji(err, 'Rota oluşturulamadı.')
  } finally {
    calisiyor.value = false
  }
}

async function istekGonder(metin?: string) {
  const mesaj = (metin ?? istek.value).trim()
  if (mesaj.length < 2 || calisiyor.value) return
  calisiyor.value = true
  hata.value = ''
  try {
    const cevap = await $fetch<{ changed: boolean; reply: string; source: string | null }>(
      `/api/trips/${props.tripId}/itinerary/istek`, { method: 'POST', body: { message: mesaj } }
    )
    asistanCevabi.value = { metin: cevap.reply, kaynak: cevap.source }
    if (cevap.changed) {
      istek.value = ''
      await yukle()
    }
  } catch (err) {
    hata.value = hataMesaji(err, 'İstek uygulanamadı.')
  } finally {
    calisiyor.value = false
  }
}

async function surumeDon(surum: number) {
  calisiyor.value = true
  hata.value = ''
  try {
    await $fetch(`/api/trips/${props.tripId}/itinerary/surum/${surum}/geri-yukle`, { method: 'POST' })
    asistanCevabi.value = { metin: `Sürüm ${surum} geri yüklendi; yeni sürüm olarak kaydedildi.`, kaynak: null }
    await yukle()
  } catch (err) {
    hata.value = hataMesaji(err, 'Sürüm geri yüklenemedi.')
  } finally {
    calisiyor.value = false
  }
}

watch(seciliSurum, (yeni, eski) => {
  // Kullanıcı listeden başka bir sürüm seçti
  if (eski !== null && yeni !== null && yeni !== rota.value?.version) yukle(yeni)
})

watch(rotaGuncellendi, yeni => {
  if (yeni && yeni.trip_id === props.tripId) {
    asistanCevabi.value = null
    yukle()
  }
})

onMounted(() => yukle())
</script>

<template>
  <div class="seyahat-rota">
    <p v-if="yukleniyor" class="b-not">Rota yükleniyor…</p>

    <template v-else-if="veri">
      <!-- Henüz rota yok -->
      <div v-if="!rota" class="bos">
        <p class="b-aciklama">
          Seçtiğin şehir için gün gün gezi rotası oluştur. VoyageAI yakın yerleri aynı güne toplar
          ve ziyaret sırasını hesaplar; sonra "müze yerine kafe" gibi isteklerle değiştirebilirsin.
        </p>
        <button v-if="veri.can_edit" type="button" class="v-buton" :disabled="calisiyor" @click="olustur">
          {{ calisiyor ? 'Hesaplanıyor…' : 'Rotayı oluştur' }}
        </button>
        <p v-else class="b-not">Rotayı seyahatin sahibi oluşturabilir.</p>
      </div>

      <template v-else>
        <p v-if="veri.outdated" class="b-uyari">
          Bu rota başka bir şehir ({{ rota.city }}) için oluşturulmuştu. Şehri değiştirdin;
          <button v-if="veri.can_edit" type="button" class="link-buton" :disabled="calisiyor" @click="olustur">
            yeni şehir için rotayı oluştur
          </button>.
        </p>

        <!-- AI ile değiştir -->
        <form v-if="veri.can_edit && !veri.outdated" class="istek" @submit.prevent="istekGonder()">
          <label for="rota-istek" class="b-etiket">Rotada ne değişsin?</label>
          <div class="istek-satir">
            <input id="rota-istek" v-model="istek" type="text" maxlength="500" :disabled="calisiyor"
              placeholder='Örn. "müze yerine kafe olsun" ya da "Galata Kulesi’ni çıkar"' />
            <button type="submit" class="v-buton" :disabled="calisiyor || istek.trim().length < 2">
              {{ calisiyor ? 'Uygulanıyor…' : 'Uygula' }}
            </button>
          </div>
          <div class="ornekler">
            <button v-for="o in ORNEKLER" :key="o" type="button" class="v-cip" :disabled="calisiyor"
              @click="istekGonder(o)">{{ o }}</button>
          </div>
          <p class="b-not">İpucu: Sağ alttaki asistana da bu sayfadayken aynı şekilde yazabilirsin.</p>
        </form>

        <div v-if="asistanCevabi" class="asistan-cevap" role="status">
          <span class="ikon" aria-hidden="true">{{ asistanCevabi.kaynak === 'llm' ? '✨' : '🤖' }}</span>
          <p>{{ asistanCevabi.metin }}</p>
        </div>

        <!-- Sürüm -->
        <div class="surum-bar">
          <label for="rota-surum" class="surum-etiket">Sürüm</label>
          <select id="rota-surum" v-model="seciliSurum" :disabled="calisiyor">
            <option v-for="s in veri.versions" :key="s.version" :value="s.version">
              {{ s.version }}{{ s.version === sonSurum ? ' (güncel)' : '' }} ·
              {{ s.user_request || 'İlk rota' }} · {{ tarihYaz(s.created_at) }}
            </option>
          </select>
          <button v-if="eskiSurumde && veri.can_edit" type="button" class="v-buton-ikincil"
            :disabled="calisiyor" @click="surumeDon(rota.version)">Bu sürüme dön</button>
          <button v-if="!eskiSurumde && veri.can_edit && !veri.outdated" type="button" class="v-buton-ikincil"
            :disabled="calisiyor" @click="olustur">Yeniden hesapla</button>
        </div>
        <p class="filtre-ozet">
          <strong>{{ rota.city }}</strong> · {{ rota.days }} gün × {{ rota.hours_per_day }} saat ·
          {{ rota.filter_summary }}
        </p>
        <p v-if="eskiSurumde" class="b-uyari">Eski bir sürüme bakıyorsun; güncel rota sürüm {{ sonSurum }}.</p>

        <div class="b-ozet">
          <div class="b-ozet-kart"><span>Durak</span><strong>{{ rota.routed_places }}</strong></div>
          <div class="b-ozet-kart"><span>Kuş uçuşu</span><strong>{{ Number(rota.total_distance_km).toFixed(1) }} km</strong></div>
          <div class="b-ozet-kart"><span>Tahmini yol</span><strong>{{ sureYaz(rota.total_travel_minutes) }}</strong></div>
          <div class="b-ozet-kart"><span>Gün</span><strong>{{ rota.days }}</strong></div>
        </div>

        <div class="b-sekmeler">
          <button v-for="(gun, i) in rota.itinerary" :key="gun.day" type="button"
            :class="['v-cip', { aktif: aktifGun === i }]" @click="aktifGun = i">Gün {{ gun.day }}</button>
        </div>

        <div v-if="seciliGun" class="b-gun">
          <p class="b-gun-ozet">
            Ziyaret {{ sureYaz(seciliGun.visit_minutes) }} · Yol ~{{ sureYaz(seciliGun.travel_minutes) }} ·
            <strong>Toplam {{ sureYaz(seciliGun.total_minutes) }}</strong>
          </p>
          <p v-if="!seciliGun.places.length" class="b-not">Bu güne yer kalmadı.</p>
          <div class="gun-izgara">
            <div>
              <div v-for="yer in seciliGun.places" :key="yer.place_id" class="b-durak">
                <span class="b-durak-no">{{ yer.order }}</span>
                <div>
                  <p class="b-durak-ad">{{ yer.name }}</p>
                  <p class="b-durak-alt">{{ KATEGORI[yer.category ?? ''] ?? yer.category ?? '' }}</p>
                  <p v-if="yer.order > 1" class="b-durak-yol">
                    {{ yer.distance_from_previous_km <= 1.5 ? '🚶' : '🚇' }}
                    {{ Number(yer.distance_from_previous_km).toFixed(1) }} km · ~{{ yer.travel_minutes }} dk
                  </p>
                </div>
                <span class="b-durak-sure">{{ sureYaz(yer.visit_minutes) }}</span>
              </div>
            </div>
            <ClientOnly>
              <RotaHaritasi v-if="seciliGun.places.length" :key="`${rota.version}-${seciliGun.day}`"
                :places="seciliGun.places" />
            </ClientOnly>
          </div>
        </div>
      </template>
    </template>

    <p v-if="hata" class="b-hata" role="alert">{{ hata }}</p>
  </div>
</template>

<style scoped>
.seyahat-rota {
  display: grid;
  gap: 16px;
  color: var(--v-ink);
}

.bos {
  display: grid;
  gap: 16px;
  justify-items: start;
}

.istek {
  display: grid;
  gap: 10px;
  padding: 16px;
  border-radius: 18px;
  background: var(--v-surface-soft);
}

.istek-satir {
  display: flex;
  gap: 10px;
}

.istek-satir input {
  flex: 1;
  min-width: 0;
  padding: 11px 14px;
  border: 1px solid #e3e1ec;
  border-radius: 14px;
  background: white;
  color: var(--v-ink);
  font: inherit;
}

.ornekler {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.ornekler .v-cip {
  padding: 6px 12px;
  font-size: 13px;
}

.istek .b-not {
  margin: 0;
}

.asistan-cevap {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  padding: 14px 16px;
  border-radius: 16px;
  background: linear-gradient(110deg, #eef3fc 0%, #f3effb 100%);
}

.asistan-cevap p {
  margin: 0;
  line-height: 1.5;
}

.asistan-cevap .ikon {
  font-size: 18px;
}

.surum-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.surum-etiket {
  color: var(--v-muted);
  font-size: 14px;
  font-weight: 700;
}

.surum-bar select {
  flex: 1;
  min-width: 0;
  max-width: 520px;
  padding: 9px 12px;
  border: 1px solid #e3e1ec;
  border-radius: 12px;
  background: white;
  color: var(--v-ink);
  font: inherit;
  font-size: 14px;
}

.filtre-ozet {
  margin: 0;
  color: var(--v-muted);
  font-size: 14px;
}

.link-buton {
  padding: 0;
  border: 0;
  background: none;
  color: var(--v-lilac-deep);
  font: inherit;
  font-weight: 800;
  text-decoration: underline;
  cursor: pointer;
}

.gun-izgara {
  display: grid;
  gap: 16px;
}

@media (min-width: 1024px) {
  .gun-izgara {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1.2fr);
    align-items: start;
  }
}

@media (max-width: 560px) {
  .istek-satir {
    flex-direction: column;
  }
}
</style>
