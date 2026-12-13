<script setup lang="ts">
// 7. hafta (Kişi B): ortak masraf.
// Masraf ekle / düzenle / sil, "kim kime ne kadar borçlu", "ödendi" işaretleme,
// hesabı olmayan arkadaşı sadece adıyla ekleme. Bütün hesap backend'de
// (masraf_hesap.py); bu bileşen her işlemden sonra gelen özeti gösterir.
import { computed, onMounted, reactive, ref } from 'vue'

interface Uye {
  id: number
  user_id: number | null
  name: string
  email: string | null
  role: string
  is_guest: boolean
}
interface Pay { member_id: number; name: string; share_try: number }
interface Masraf {
  id: number
  description: string
  category: string
  amount: number
  currency: string
  exchange_rate: number
  amount_try: number
  expense_date: string | null
  paid_by_member_id: number
  paid_by_name: string
  shares: Pay[]
  can_edit: boolean
}
interface Bakiye { member_id: number; name: string; paid: number; owed: number; net: number }
interface Transfer { from_member_id: number; from_name: string; to_member_id: number; to_name: string; amount_try: number }
interface Odeme {
  id: number
  debtor_name: string
  creditor_name: string
  amount_try: number
  paid_at: string
  can_undo: boolean
}
interface Ozet {
  my_member_id: number
  my_role: string
  people_count: number | null
  warning: string | null
  categories: Record<string, string>
  members: Uye[]
  expenses: Masraf[]
  total_try: number
  balances: Bakiye[]
  transfers: Transfer[]
  settlements: Odeme[]
}

const props = defineProps<{ tripId: number }>()

const PARA_BIRIMLERI = ['TRY', 'EUR', 'USD', 'GBP', 'CHF', 'EGP']
const KATEGORI_IKON: Record<string, string> = {
  ulasim: '🚕', konaklama: '🏨', yemek: '🍽️', aktivite: '🎟️', alisveris: '🛍️', diger: '🧾'
}

const veri = ref<Ozet | null>(null)
const yukleniyor = ref(true)
const calisiyor = ref(false)
const hata = ref('')
const bilgi = ref('')
const formAcik = ref(false)
const duzenlenen = ref<number | null>(null)
const misafirAdi = ref('')

const bugun = () => new Date().toISOString().slice(0, 10)

const form = reactive({
  description: '',
  amount: null as number | null,
  currency: 'TRY',
  category: 'yemek',
  expense_date: bugun(),
  paid_by_member_id: 0,
  split_mode: 'esit' as 'esit' | 'ozel',
  member_ids: [] as number[],
  ozel: {} as Record<number, number | null>
})

const uyeler = computed(() => veri.value?.members ?? [])
const benimBakiyem = computed(() =>
  veri.value?.balances.find(b => b.member_id === veri.value?.my_member_id)?.net ?? 0
)
const kisiBasi = computed(() =>
  uyeler.value.length ? (veri.value?.total_try ?? 0) / uyeler.value.length : 0
)
const ozelToplam = computed(() =>
  Object.values(form.ozel).reduce<number>((t, v) => t + (Number(v) || 0), 0)
)
const ozelKalan = computed(() => Math.round(((form.amount || 0) - ozelToplam.value) * 100) / 100)

function para(tutar: number, birim = 'TRY') {
  try {
    return new Intl.NumberFormat('tr-TR', { style: 'currency', currency: birim, maximumFractionDigits: 2 }).format(tutar)
  } catch {
    return `${tutar.toFixed(2)} ${birim}`
  }
}

function tarih(iso: string | null) {
  if (!iso) return ''
  return new Intl.DateTimeFormat('tr-TR', { day: 'numeric', month: 'short' }).format(new Date(`${iso}T00:00:00`))
}

function hataMesaji(e: any, varsayilan: string) {
  return e?.data?.message || e?.statusMessage || varsayilan
}

async function yukle() {
  try {
    veri.value = await $fetch<Ozet>(`/api/trips/${props.tripId}/expenses`)
    if (!form.paid_by_member_id) formuSifirla()
  } catch (e) {
    hata.value = hataMesaji(e, 'Masraflar yüklenemedi.')
  } finally {
    yukleniyor.value = false
  }
}

// Her işlem güncel özeti döndürür; ayrıca yükleme gerekmez
async function islem(fn: () => Promise<Ozet>, basari: string) {
  calisiyor.value = true
  hata.value = ''
  bilgi.value = ''
  try {
    veri.value = await fn()
    bilgi.value = basari
    return true
  } catch (e) {
    hata.value = hataMesaji(e, 'İşlem yapılamadı.')
    return false
  } finally {
    calisiyor.value = false
  }
}

function formuSifirla() {
  duzenlenen.value = null
  form.description = ''
  form.amount = null
  form.currency = 'TRY'
  form.category = 'yemek'
  form.expense_date = bugun()
  form.paid_by_member_id = veri.value?.my_member_id ?? 0
  form.split_mode = 'esit'
  form.member_ids = uyeler.value.map(u => u.id)
  form.ozel = {}
}

function yeniMasraf() {
  formuSifirla()
  formAcik.value = true
}

function duzenle(m: Masraf) {
  duzenlenen.value = m.id
  form.description = m.description
  form.amount = m.amount
  form.currency = m.currency
  form.category = m.category
  form.expense_date = m.expense_date ?? bugun()
  form.paid_by_member_id = m.paid_by_member_id
  const tutarlar = m.shares.map(s => s.share_try)
  const esit = tutarlar.length > 0 && Math.max(...tutarlar) - Math.min(...tutarlar) <= 0.011
  if (esit) {
    form.split_mode = 'esit'
    form.member_ids = m.shares.map(s => s.member_id)
    form.ozel = {}
  } else {
    // Paylar TL saklanıyor; masrafın para birimine geri çevir, kuruş farkını son kişiye ver
    form.split_mode = 'ozel'
    form.member_ids = uyeler.value.map(u => u.id)
    const ozel: Record<number, number | null> = {}
    let toplam = 0
    m.shares.forEach((s, i) => {
      const deger = i === m.shares.length - 1
        ? Math.round((m.amount - toplam) * 100) / 100
        : Math.round((s.share_try / m.exchange_rate) * 100) / 100
      ozel[s.member_id] = deger
      toplam += deger
    })
    form.ozel = ozel
  }
  formAcik.value = true
}

// 9. hafta (Ayşe, Nazlı'nın onayıyla): fişin fotoğrafından formu doldur.
// Görüntü önce tarayıcıda küçültülür (en fazla 1600 px, JPEG), sonra LLM'e gider.
// Sonuç kaydedilmez; sadece forma yazılır, kullanıcı kontrol edip kaydeder.
const fisOkunuyor = ref(false)
const fisGirdisi = ref<HTMLInputElement | null>(null)

function gorseliKucult(dosya: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(dosya)
    const img = new Image()
    img.onload = () => {
      const oran = Math.min(1, 1600 / Math.max(img.width, img.height))
      const tuval = document.createElement('canvas')
      tuval.width = Math.round(img.width * oran)
      tuval.height = Math.round(img.height * oran)
      tuval.getContext('2d')!.drawImage(img, 0, 0, tuval.width, tuval.height)
      URL.revokeObjectURL(url)
      resolve(tuval.toDataURL('image/jpeg', 0.85))
    }
    img.onerror = () => {
      URL.revokeObjectURL(url)
      reject(new Error('Görüntü açılamadı.'))
    }
    img.src = url
  })
}

async function fisOku(e: Event) {
  const dosya = (e.target as HTMLInputElement).files?.[0]
  if (!dosya) return
  fisOkunuyor.value = true
  hata.value = ''
  bilgi.value = ''
  try {
    const gorsel = await gorseliKucult(dosya)
    const s = await $fetch<{ description: string | null, amount: number | null, currency: string | null,
      category: string, expense_date: string | null }>(
      `/api/trips/${props.tripId}/expenses/fis-oku`, { method: 'POST', body: { gorsel } }
    )
    if (s.description) form.description = s.description
    if (s.amount) form.amount = s.amount
    if (s.currency) form.currency = s.currency
    if (s.category) form.category = s.category
    if (s.expense_date) form.expense_date = s.expense_date
    bilgi.value = 'Fiş okundu. Bilgileri kontrol edip kaydet.'
  } catch (err: any) {
    hata.value = hataMesaji(err, 'Fiş okunamadı.')
  } finally {
    fisOkunuyor.value = false
    if (fisGirdisi.value) fisGirdisi.value.value = ''
  }
}

function formIptal() {
  formAcik.value = false
  formuSifirla()
}

async function kaydet() {
  const govde: Record<string, unknown> = {
    description: form.description,
    amount: form.amount,
    currency: form.currency.trim().toUpperCase(),
    category: form.category,
    expense_date: form.expense_date || null,
    paid_by_member_id: form.paid_by_member_id,
    split_mode: form.split_mode
  }
  if (form.split_mode === 'esit') {
    govde.member_ids = form.member_ids
  } else {
    govde.shares = Object.entries(form.ozel)
      .filter(([, v]) => Number(v) > 0)
      .map(([id, v]) => ({ member_id: Number(id), amount: Number(v) }))
  }
  const duzenleme = duzenlenen.value
  const tamam = await islem(
    () => $fetch<Ozet>(
      duzenleme ? `/api/trips/${props.tripId}/expenses/${duzenleme}` : `/api/trips/${props.tripId}/expenses`,
      { method: duzenleme ? 'PUT' : 'POST', body: govde }
    ),
    duzenleme ? 'Masraf güncellendi.' : 'Masraf eklendi.'
  )
  if (tamam) {
    formAcik.value = false
    formuSifirla()
  }
}

async function sil(m: Masraf) {
  if (!window.confirm(`"${m.description}" masrafı silinsin mi?`)) return
  await islem(
    () => $fetch<Ozet>(`/api/trips/${props.tripId}/expenses/${m.id}`, { method: 'DELETE' }),
    'Masraf silindi.'
  )
}

async function odendi(t: Transfer) {
  await islem(
    () => $fetch<Ozet>(`/api/trips/${props.tripId}/settlements`, {
      method: 'POST',
      body: { debtor_member_id: t.from_member_id, creditor_member_id: t.to_member_id, amount_try: t.amount_try }
    }),
    `${t.from_name} → ${t.to_name} ödemesi kaydedildi.`
  )
}

async function odemeGeriAl(o: Odeme) {
  await islem(
    () => $fetch<Ozet>(`/api/trips/${props.tripId}/settlements/${o.id}`, { method: 'DELETE' }),
    'Ödeme geri alındı.'
  )
}

async function misafirEkle() {
  const ad = misafirAdi.value.trim()
  if (!ad) return
  const tamam = await islem(
    () => $fetch<Ozet>(`/api/trips/${props.tripId}/guests`, { method: 'POST', body: { display_name: ad } }),
    `${ad} eklendi.`
  )
  if (tamam) {
    misafirAdi.value = ''
    // Yeni kişi açık formda da seçili gelsin
    const yeni = uyeler.value.at(-1)
    if (yeni && form.split_mode === 'esit' && !form.member_ids.includes(yeni.id)) form.member_ids.push(yeni.id)
  }
}

async function misafirCikar(u: Uye) {
  if (!window.confirm(`${u.name} listeden çıkarılsın mı?`)) return
  await islem(
    () => $fetch<Ozet>(`/api/trips/${props.tripId}/guests/${u.id}`, { method: 'DELETE' }),
    `${u.name} çıkarıldı.`
  )
}

onMounted(yukle)
</script>

<template>
  <div class="masraf">
    <p v-if="yukleniyor" class="b-not">Masraflar yükleniyor…</p>

    <template v-else-if="veri">
      <!-- Özet -->
      <div class="b-ozet">
        <div class="b-ozet-kart"><span>Toplam harcama</span><strong>{{ para(veri.total_try) }}</strong></div>
        <div class="b-ozet-kart"><span>Kişi başı ortalama</span><strong>{{ para(kisiBasi) }}</strong></div>
        <div class="b-ozet-kart"><span>Masraf</span><strong>{{ veri.expenses.length }}</strong></div>
        <div class="b-ozet-kart">
          <span>Senin durumun</span>
          <strong :class="benimBakiyem > 0 ? 'arti' : benimBakiyem < 0 ? 'eksi' : ''">
            {{ benimBakiyem > 0 ? `${para(benimBakiyem)} alacaklısın` : benimBakiyem < 0 ? `${para(-benimBakiyem)} borçlusun` : 'Hesap kapalı' }}
          </strong>
        </div>
      </div>

      <p v-if="veri.warning" class="b-uyari">{{ veri.warning }}</p>

      <!-- Kim kime ne kadar borçlu -->
      <section class="blok">
        <h4>Kim kime ne kadar borçlu?</h4>
        <p v-if="!veri.transfers.length" class="b-not">
          {{ veri.expenses.length ? 'Herkesin hesabı kapalı, kimsenin borcu yok. 🎉' : 'Henüz masraf yok.' }}
        </p>
        <ul v-else class="transferler">
          <li v-for="t in veri.transfers" :key="`${t.from_member_id}-${t.to_member_id}`">
            <span class="kisi">{{ t.from_name }}</span>
            <span class="ok" aria-hidden="true">→</span>
            <span class="kisi">{{ t.to_name }}</span>
            <strong class="tutar">{{ para(t.amount_try) }}</strong>
            <button type="button" class="v-buton-ikincil kucuk" :disabled="calisiyor" @click="odendi(t)">
              Ödendi
            </button>
          </li>
        </ul>
        <p class="b-not">Borçlar en az sayıda ödemeyle kapanacak şekilde hesaplanır.</p>

        <details class="bakiye-detay">
          <summary>Kişi kişi hesap</summary>
          <table class="tablo">
            <thead>
              <tr><th>Kişi</th><th>Ödediği</th><th>Payına düşen</th><th>Durum</th></tr>
            </thead>
            <tbody>
              <tr v-for="b in veri.balances" :key="b.member_id">
                <td>{{ b.name }}</td>
                <td>{{ para(b.paid) }}</td>
                <td>{{ para(b.owed) }}</td>
                <td :class="b.net > 0 ? 'arti' : b.net < 0 ? 'eksi' : ''">
                  {{ b.net > 0 ? `+${para(b.net)}` : b.net < 0 ? `−${para(-b.net)}` : '0' }}
                </td>
              </tr>
            </tbody>
          </table>
        </details>
      </section>

      <!-- Masraf ekle / düzenle -->
      <section class="blok">
        <div class="blok-baslik">
          <h4>Masraflar</h4>
          <button v-if="!formAcik" type="button" class="v-buton" @click="yeniMasraf">+ Masraf ekle</button>
        </div>

        <form v-if="formAcik" class="form" @submit.prevent="kaydet">
          <div class="form-ust">
            <p class="form-baslik">{{ duzenlenen ? 'Masrafı düzenle' : 'Yeni masraf' }}</p>
            <label class="v-buton-ikincil fis-dugme" :class="{ pasif: fisOkunuyor }">
              <input ref="fisGirdisi" type="file" accept="image/*" capture="environment" hidden
                :disabled="fisOkunuyor" @change="fisOku" />
              <span aria-hidden="true">📷</span> {{ fisOkunuyor ? 'Fiş okunuyor…' : 'Fişten doldur' }}
            </label>
          </div>
          <div class="izgara">
            <label class="genis">
              <span class="v-etiket">Açıklama</span>
              <input v-model="form.description" class="v-input" type="text" maxlength="200" required
                placeholder="Örn. Akşam yemeği" />
            </label>
            <label>
              <span class="v-etiket">Tutar</span>
              <input v-model.number="form.amount" class="v-input" type="number" min="0.01" step="any" required />
            </label>
            <label>
              <span class="v-etiket">Para birimi</span>
              <input v-model="form.currency" class="v-input" list="masraf-para" maxlength="3" required
                @blur="form.currency = form.currency.toUpperCase()" />
              <datalist id="masraf-para">
                <option v-for="p in PARA_BIRIMLERI" :key="p" :value="p" />
              </datalist>
            </label>
            <label>
              <span class="v-etiket">Kategori</span>
              <select v-model="form.category" class="v-input">
                <option v-for="(ad, kod) in veri.categories" :key="kod" :value="kod">{{ KATEGORI_IKON[kod] }} {{ ad }}</option>
              </select>
            </label>
            <label>
              <span class="v-etiket">Tarih</span>
              <input v-model="form.expense_date" class="v-input" type="date" />
            </label>
            <label class="genis">
              <span class="v-etiket">Kim ödedi?</span>
              <select v-model.number="form.paid_by_member_id" class="v-input" required>
                <option v-for="u in uyeler" :key="u.id" :value="u.id">
                  {{ u.name }}{{ u.id === veri.my_member_id ? ' (sen)' : '' }}
                </option>
              </select>
            </label>
          </div>

          <fieldset class="bolme">
            <legend class="v-etiket">Kimler arasında bölünsün?</legend>
            <div class="secenek">
              <label><input v-model="form.split_mode" type="radio" value="esit" /> Eşit böl</label>
              <label><input v-model="form.split_mode" type="radio" value="ozel" /> Tutarları ben gireyim</label>
            </div>

            <div v-if="form.split_mode === 'esit'" class="kisiler">
              <label v-for="u in uyeler" :key="u.id" class="kisi-sec">
                <input v-model="form.member_ids" type="checkbox" :value="u.id" />
                {{ u.name }}
              </label>
              <p v-if="form.amount && form.member_ids.length" class="b-not">
                Kişi başı yaklaşık {{ para(form.amount / form.member_ids.length, form.currency || 'TRY') }}
              </p>
            </div>

            <div v-else class="kisiler ozel">
              <label v-for="u in uyeler" :key="u.id" class="kisi-tutar">
                <span>{{ u.name }}</span>
                <input v-model.number="form.ozel[u.id]" class="v-input" type="number" min="0" step="any"
                  placeholder="0" />
              </label>
              <p class="b-not" :class="{ 'kalan-hata': ozelKalan !== 0 }">
                {{ ozelKalan === 0 ? 'Tutarlar masrafla eşit ✓' : `Dağıtılmayan: ${ozelKalan} ${form.currency}` }}
              </p>
            </div>
          </fieldset>

          <p v-if="form.currency && form.currency !== 'TRY'" class="b-not">
            {{ form.currency }} tutarı güncel kurla TL'ye çevrilir; borçlar TL hesaplanır.
          </p>

          <div class="form-dugmeler">
            <button type="submit" class="v-buton"
              :disabled="calisiyor || (form.split_mode === 'esit' ? !form.member_ids.length : ozelKalan !== 0)">
              {{ calisiyor ? 'Kaydediliyor…' : duzenlenen ? 'Kaydet' : 'Ekle' }}
            </button>
            <button type="button" class="v-buton-ikincil" :disabled="calisiyor" @click="formIptal">Vazgeç</button>
          </div>
        </form>

        <p v-if="!veri.expenses.length && !formAcik" class="b-not">
          İlk masrafı ekle; kim ne ödedi, kim kime borçlu otomatik hesaplanır.
        </p>
        <ul v-else class="liste">
          <li v-for="m in veri.expenses" :key="m.id" class="masraf-satir">
            <span class="ikon" aria-hidden="true">{{ KATEGORI_IKON[m.category] ?? '🧾' }}</span>
            <div class="bilgi">
              <p class="ad">{{ m.description }}</p>
              <p class="alt">
                {{ tarih(m.expense_date) }} · <strong>{{ m.paid_by_name }}</strong> ödedi ·
                {{ m.shares.length === uyeler.length ? 'herkes arasında' : m.shares.map(s => s.name).join(', ') }}
              </p>
            </div>
            <div class="tutarlar">
              <strong>{{ para(m.amount, m.currency) }}</strong>
              <span v-if="m.currency !== 'TRY'" class="alt">≈ {{ para(m.amount_try) }}</span>
            </div>
            <div v-if="m.can_edit" class="satir-dugme">
              <button type="button" class="link" :disabled="calisiyor" @click="duzenle(m)">Düzenle</button>
              <button type="button" class="link sil" :disabled="calisiyor" @click="sil(m)">Sil</button>
            </div>
          </li>
        </ul>
      </section>

      <!-- Kişiler -->
      <section class="blok">
        <h4>Masrafı paylaşan kişiler</h4>
        <div class="cipler">
          <span v-for="u in uyeler" :key="u.id" class="v-cip uye">
            {{ u.name }}<small v-if="u.is_guest"> · misafir</small>
            <button v-if="u.is_guest" type="button" class="cip-sil" :aria-label="`${u.name} çıkar`"
              :disabled="calisiyor" @click="misafirCikar(u)">×</button>
          </span>
        </div>
        <form class="misafir" @submit.prevent="misafirEkle">
          <input v-model="misafirAdi" class="v-input" type="text" maxlength="60"
            placeholder="VoyageAI hesabı olmayan arkadaşın adı" />
          <button type="submit" class="v-buton-ikincil" :disabled="calisiyor || !misafirAdi.trim()">Ekle</button>
        </form>
        <p class="b-not">Hesabı olan arkadaşları yukarıdaki "Kimler gidiyor?" bölümünden e-postayla ekleyebilirsin.</p>
      </section>

      <!-- Ödeme geçmişi -->
      <section v-if="veri.settlements.length" class="blok">
        <h4>Yapılan ödemeler</h4>
        <ul class="liste">
          <li v-for="o in veri.settlements" :key="o.id" class="odeme-satir">
            <span>✅ {{ o.debtor_name }} → {{ o.creditor_name }}</span>
            <strong>{{ para(o.amount_try) }}</strong>
            <span class="alt">{{ tarih(o.paid_at) }}</span>
            <button v-if="o.can_undo" type="button" class="link" :disabled="calisiyor" @click="odemeGeriAl(o)">
              Geri al
            </button>
          </li>
        </ul>
      </section>
    </template>

    <p v-if="bilgi" class="v-bilgi" role="status">{{ bilgi }}</p>
    <p v-if="hata" class="v-hata" role="alert">{{ hata }}</p>
  </div>
</template>

<style scoped>
.masraf {
  display: grid;
  gap: 18px;
  color: var(--v-ink);
}

.blok {
  display: grid;
  gap: 12px;
  padding: 18px;
  border: 1px solid #ece9f4;
  border-radius: 20px;
  background: white;
}

.blok h4 {
  margin: 0;
  font-size: 17px;
}

.blok-baslik {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.arti { color: #2f8a5b; }
.eksi { color: #b5476b; }

.transferler,
.liste {
  display: grid;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.transferler li {
  display: grid;
  grid-template-columns: auto auto auto 1fr auto;
  align-items: center;
  gap: 10px;
  padding: 12px 14px;
  border-radius: 14px;
  background: var(--v-surface-soft);
}

.transferler .kisi { font-weight: 700; }
.transferler .ok { color: var(--v-muted); }
.transferler .tutar { justify-self: end; }

.kucuk {
  padding: 6px 12px;
  font-size: 13px;
}

.bakiye-detay summary {
  cursor: pointer;
  color: var(--v-lilac-deep);
  font-weight: 700;
  font-size: 14px;
}

.tablo {
  width: 100%;
  margin-top: 10px;
  border-collapse: collapse;
  font-size: 14px;
}

.tablo th,
.tablo td {
  padding: 8px 6px;
  border-bottom: 1px solid #efedf5;
  text-align: left;
}

.tablo th { color: var(--v-muted); font-weight: 700; }

.form {
  display: grid;
  gap: 14px;
  padding: 16px;
  border-radius: 18px;
  background: var(--v-surface-soft);
}

.form-baslik {
  margin: 0;
  font-weight: 800;
}

/* 9. hafta: fişten doldur */
.form-ust {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.fis-dugme {
  padding: 7px 14px;
  font-size: 14px;
  cursor: pointer;
}
.fis-dugme.pasif {
  opacity: 0.6;
  pointer-events: none;
}

.izgara {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.izgara label { display: grid; gap: 6px; }
.izgara .genis { grid-column: span 2; }

.bolme {
  display: grid;
  gap: 10px;
  margin: 0;
  padding: 0;
  border: 0;
}

.secenek,
.kisiler {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 18px;
}

.kisiler .b-not { flex-basis: 100%; margin: 0; }

.kisi-sec {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.ozel {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
}

.kisi-tutar {
  display: grid;
  gap: 4px;
  font-size: 14px;
}

.kalan-hata { color: #b5476b; font-weight: 700; }

.form-dugmeler {
  display: flex;
  gap: 10px;
}

.masraf-satir {
  display: grid;
  grid-template-columns: auto 1fr auto auto;
  align-items: center;
  gap: 12px;
  padding: 12px 4px;
  border-bottom: 1px solid #efedf5;
}

.masraf-satir:last-child { border-bottom: 0; }
.masraf-satir .ikon { font-size: 22px; }
.masraf-satir .ad { margin: 0; font-weight: 700; }

.alt {
  margin: 2px 0 0;
  color: var(--v-muted);
  font-size: 13px;
}

.tutarlar {
  display: grid;
  justify-items: end;
}

.satir-dugme {
  display: flex;
  gap: 10px;
}

.link {
  padding: 0;
  border: 0;
  background: none;
  color: var(--v-lilac-deep);
  font: inherit;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
}

.link.sil { color: #b5476b; }

.cipler {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.uye {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.uye small { color: var(--v-muted); }

.cip-sil {
  margin-left: 2px;
  padding: 0 4px;
  border: 0;
  background: none;
  color: var(--v-muted);
  font-size: 16px;
  line-height: 1;
  cursor: pointer;
}

.misafir {
  display: flex;
  gap: 10px;
}

.misafir .v-input { flex: 1; min-width: 0; }

.odeme-satir {
  display: grid;
  grid-template-columns: 1fr auto auto auto;
  align-items: center;
  gap: 12px;
  font-size: 14px;
}

@media (max-width: 720px) {
  .izgara { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .transferler li { grid-template-columns: 1fr auto; }
  .transferler .ok { display: none; }
  .masraf-satir { grid-template-columns: auto 1fr; }
  .tutarlar, .satir-dugme { grid-column: 2; justify-items: start; }
  .odeme-satir { grid-template-columns: 1fr auto; }
}
</style>
