<script setup lang="ts">
// 9. hafta (Ayşe Kıraş): grup uzlaştırıcı. Her üye kendi ilgi tercihini girer
// (kişilik testiyle); sistem herkesi en az mutsuz eden şehri bulur ve anlatır.
// Hesap backend'de (grup_uzlasma.py).
import { computed, onMounted, ref } from 'vue'
import { ALANLAR, kisilikBul, type Agirliklar, type Kisilik } from '~/utils/kisilik'

const props = defineProps<{ tripId: number }>()

interface Uye {
  member_id: number
  ad: string
  role: string
  is_guest: boolean
  agirliklar: Agirliklar | null
  persona: string | null
  duzenleyebilirim: boolean
}
interface UyeSonucu { member_id: number, ad: string, puan: number, memnuniyet: number }
interface SehirSonucu {
  destination_id: number
  city: string
  total_cost: number
  en_dusuk_memnuniyet: number
  ortalama_puan: number
  adil_genel: number
  ortalama_genel: number
  uyeler: UyeSonucu[]
}
interface Sonuc {
  onerilen: SehirSonucu
  ortalamaya_gore: SehirSonucu
  ayni_sehir: boolean
  siralama: SehirSonucu[]
  tercihi_olmayanlar: string[]
  metin: string
  metin_kaynagi: 'llm' | 'sablon'
}

const uyeler = ref<Uye[]>([])
const yukleniyor = ref(true)
const hesaplaniyor = ref(false)
const hata = ref('')
const sonuc = ref<Sonuc | null>(null)
const testteki = ref<Uye | null>(null)

const tercihli = computed(() => uyeler.value.filter(u => u.agirliklar).length)

function hataMesaji(e: any, varsayilan: string) {
  return e?.data?.message || e?.statusMessage || varsayilan
}

async function getir() {
  try {
    const veri = await $fetch<{ members: Uye[] }>(`/api/trips/${props.tripId}/grup-tercihleri`)
    uyeler.value = veri.members
  } catch (e) {
    hata.value = hataMesaji(e, 'Grup tercihleri alınamadı.')
  } finally {
    yukleniyor.value = false
  }
}

function personaAdi(u: Uye) {
  if (!u.agirliklar) return null
  return u.persona || kisilikBul(u.agirliklar).ad
}
function ikon(u: Uye) {
  return u.agirliklar ? kisilikBul(u.agirliklar).ikon : '…'
}

async function testiUygula(sonucu: { agirliklar: Agirliklar, kisilik: Kisilik }) {
  const uye = testteki.value
  testteki.value = null
  if (!uye) return
  hata.value = ''
  try {
    await $fetch(`/api/trips/${props.tripId}/grup-tercihleri`, {
      method: 'PUT',
      body: {
        member_id: uye.member_id,
        nature_weight: sonucu.agirliklar.nature,
        food_weight: sonucu.agirliklar.food,
        history_weight: sonucu.agirliklar.history,
        nightlife_weight: sonucu.agirliklar.nightlife,
        persona: sonucu.kisilik.ad
      }
    })
    uye.agirliklar = sonucu.agirliklar
    uye.persona = sonucu.kisilik.ad
    sonuc.value = null // tercihler değişti, eski sonuç geçersiz
  } catch (e) {
    hata.value = hataMesaji(e, 'Tercih kaydedilemedi.')
  }
}

async function uzlastir() {
  hesaplaniyor.value = true
  hata.value = ''
  try {
    sonuc.value = await $fetch<Sonuc>(`/api/trips/${props.tripId}/grup-uzlasma`)
  } catch (e) {
    hata.value = hataMesaji(e, 'Grup uzlaştırıcı şu an cevap veremedi.')
  } finally {
    hesaplaniyor.value = false
  }
}

function tl(t: number) {
  return new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 0 }).format(Math.round(t)) + ' TL'
}

onMounted(getir)
</script>

<template>
  <section class="grup v-kart">
    <div class="grup-ust">
      <div>
        <h4><span aria-hidden="true">🤝</span> Grup uzlaştırıcı</h4>
        <p class="v-yardim">
          Herkes kendi kişilik testini çözer; sistem kimseyi geride bırakmayan şehri bulur.
        </p>
      </div>
      <button type="button" class="v-buton" :disabled="hesaplaniyor || tercihli < 2" @click="uzlastir">
        {{ hesaplaniyor ? 'Uzlaştırılıyor…' : 'Grubu uzlaştır' }}
      </button>
    </div>

    <p v-if="yukleniyor" class="v-yardim">Yükleniyor…</p>
    <ul v-else class="uyeler">
      <li v-for="u in uyeler" :key="u.member_id">
        <span class="uye-ikon" aria-hidden="true">{{ ikon(u) }}</span>
        <div class="uye-bilgi">
          <strong>{{ u.ad }}</strong>
          <span v-if="u.agirliklar" class="v-yardim">
            {{ personaAdi(u) }} ·
            <template v-for="(a, i) in ALANLAR" :key="a.key">{{ i ? ' ' : '' }}{{ a.ikon }}{{ u.agirliklar[a.key] }}</template>
          </span>
          <span v-else class="v-yardim">Tercih girilmedi</span>
        </div>
        <button v-if="u.duzenleyebilirim" type="button" class="v-buton-ikincil kucuk" @click="testteki = u">
          {{ u.agirliklar ? 'Değiştir' : 'Testi çöz' }}
        </button>
      </li>
    </ul>
    <p v-if="!yukleniyor && tercihli < 2" class="v-yardim">
      Uzlaştırmak için en az iki kişinin tercihi gerekli. Misafirlerin testini seyahat sahibi çözebilir.
    </p>
    <p v-if="hata" class="v-hata">{{ hata }}</p>

    <KisilikTesti v-if="testteki" :kim-icin="testteki.ad" @uygula="testiUygula" @kapat="testteki = null" />

    <div v-if="sonuc" class="sonuc">
      <div class="kazanan">
        <span class="v-ust-yazi">Grubun için en adil seçim</span>
        <h5>{{ sonuc.onerilen.city }}</h5>
        <span>Herkes en az %{{ sonuc.onerilen.en_dusuk_memnuniyet }} memnun · {{ tl(sonuc.onerilen.total_cost) }}</span>
      </div>

      <p class="metin">
        {{ sonuc.metin }}
        <span class="kaynak">{{ sonuc.metin_kaynagi === 'llm' ? '✦ AI' : 'Hesap' }}</span>
      </p>

      <table class="tablo">
        <thead>
          <tr>
            <th>Şehir</th>
            <th v-for="u in sonuc.onerilen.uyeler" :key="u.member_id">{{ u.ad }}</th>
            <th title="En az memnun kişinin memnuniyeti">En az</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="s in sonuc.siralama" :key="s.destination_id"
            :class="{ secili: s.destination_id === sonuc.onerilen.destination_id }">
            <td>
              {{ s.city }}
              <span v-if="!sonuc.ayni_sehir && s.destination_id === sonuc.ortalamaya_gore.destination_id"
                class="etiket" title="Sadece ortalamaya bakılsaydı bu şehir çıkardı">ortalamanın seçimi</span>
            </td>
            <td v-for="u in s.uyeler" :key="u.member_id">
              <div class="memnuniyet">
                <div :style="{ width: `${u.memnuniyet}%` }" :class="{ dusuk: u.memnuniyet < 60 }" />
              </div>
              <small>%{{ u.memnuniyet }}</small>
            </td>
            <td><strong>%{{ s.en_dusuk_memnuniyet }}</strong></td>
          </tr>
        </tbody>
      </table>
      <p v-if="sonuc.tercihi_olmayanlar.length" class="v-yardim">
        Tercihi olmadığı için hesaba katılmayanlar: {{ sonuc.tercihi_olmayanlar.join(', ') }}
      </p>
      <p class="v-yardim">
        Memnuniyet: kişinin bu şehirdeki ilgi puanının, en sevdiği şehirdeki puanına oranı.
        Sıralama, en az memnun kişinin memnuniyetine ve bütçe uyumuna göre yapılır.
      </p>
    </div>
  </section>
</template>

<style scoped>
.grup {
  margin-bottom: 18px;
  padding: 18px 20px;
}
.grup-ust {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}
h4 {
  margin: 0 0 4px;
  color: var(--v-ink);
  font-size: 17px;
}
.grup-ust p {
  margin: 0;
}
.uyeler {
  display: grid;
  gap: 8px;
  margin: 0 0 10px;
  padding: 0;
  list-style: none;
}
.uyeler li {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 14px;
  border: 1px solid var(--v-line);
  border-radius: 14px;
}
.uye-ikon {
  width: 28px;
  font-size: 20px;
  text-align: center;
}
.uye-bilgi {
  display: grid;
  flex: 1;
  gap: 2px;
}
.uye-bilgi strong {
  color: var(--v-ink);
}
.kucuk {
  padding: 6px 12px;
  font-size: 13px;
}
.sonuc {
  margin-top: 16px;
}
.kazanan {
  padding: 16px 18px;
  border-radius: 16px;
  background: var(--v-gradient-soft);
}
.kazanan h5 {
  margin: 4px 0;
  color: var(--v-ink);
  font-family: var(--v-font-accent);
  font-size: 26px;
}
.kazanan span:last-child {
  color: var(--v-muted);
  font-size: 14px;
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
}
.tablo {
  width: 100%;
  margin-bottom: 10px;
  border-collapse: collapse;
  font-size: 14px;
}
.tablo th,
.tablo td {
  padding: 8px 6px;
  border-bottom: 1px solid var(--v-line);
  text-align: left;
}
.tablo th {
  color: var(--v-muted);
  font-weight: 700;
}
.tablo tr.secili td {
  background: #f4f0fb;
}
.etiket {
  display: inline-block;
  margin-left: 6px;
  padding: 0 6px;
  border-radius: 99px;
  background: #fbeef2;
  color: var(--v-pink-deep);
  font-size: 11px;
}
.memnuniyet {
  width: 70px;
  height: 6px;
  border-radius: 99px;
  background: var(--v-surface-soft);
}
.memnuniyet div {
  height: 100%;
  border-radius: 99px;
  background: var(--v-gradient-button);
}
.memnuniyet div.dusuk {
  background: var(--v-pink);
}
@media (max-width: 640px) {
  .tablo {
    display: block;
    overflow-x: auto;
  }
}
</style>
