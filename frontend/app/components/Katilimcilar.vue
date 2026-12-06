<script setup lang="ts">
// Seyahatteki kişiler: sahip e-posta ile VoyageAI üyesi ekleyip çıkarabilir;
// eklenen kişi seyahati kendi "Seyahatlerim" listesinde görür (düzenleyemez).
// 7. hafta: hesabı olmayan arkadaşlar (Kişi B'nin "misafir"leri) da listede;
// e-posta yerine sadece ad yazılırsa misafir olarak eklenir.
const props = defineProps<{ tripId: number }>()

interface Kisi {
  member_id: number
  user_id: number | null
  email: string | null
  role: string
  display_name: string | null
  is_guest: boolean
}

const kisiler = ref<Kisi[]>([])
const rolum = ref<string | null>(null)
const benimId = ref<number | null>(null)
const email = ref('')
const yukleniyor = ref(true)
const ekleniyor = ref(false)
const hata = ref('')
const bilgi = ref('')

const sahipMiyim = computed(() => rolum.value === 'owner')
const epostaMi = computed(() => email.value.includes('@'))

function ad(k: Kisi) {
  return k.is_guest ? (k.display_name || 'Misafir') : (k.email || '')
}

function rolYazisi(k: Kisi) {
  if (k.role === 'owner') return 'Seyahat sahibi'
  if (k.is_guest) return 'Misafir · hesabı yok'
  return 'Katılımcı'
}

function hataMesaji(e: any, varsayilan: string) {
  return e?.data?.message || e?.statusMessage || varsayilan
}

async function getir() {
  try {
    const veri = await $fetch<{ my_role: string, my_user_id: number, members: Kisi[] }>(
      `/api/trips/${props.tripId}/members`
    )
    kisiler.value = veri.members
    rolum.value = veri.my_role
    benimId.value = veri.my_user_id
  } catch (e) {
    hata.value = hataMesaji(e, 'Kişiler alınamadı.')
  } finally {
    yukleniyor.value = false
  }
}

async function ekle() {
  hata.value = ''
  bilgi.value = ''
  ekleniyor.value = true
  const metin = email.value.trim()
  try {
    if (epostaMi.value) {
      await $fetch(`/api/trips/${props.tripId}/members`, { method: 'POST', body: { email: metin } })
    } else {
      // E-posta değil: hesabı olmayan arkadaş, sadece adıyla (Kişi B'nin uç noktası)
      await $fetch(`/api/trips/${props.tripId}/guests`, { method: 'POST', body: { display_name: metin } })
    }
    bilgi.value = `${metin} seyahate eklendi.`
    email.value = ''
    await getir()
  } catch (e) {
    hata.value = hataMesaji(e, 'Kişi eklenemedi.')
  } finally {
    ekleniyor.value = false
  }
}

async function cikar(kisi: Kisi) {
  const kendim = kisi.user_id === benimId.value
  const soru = kendim ? 'Bu seyahatten ayrılmak istiyor musun?' : `${ad(kisi)} seyahatten çıkarılsın mı?`
  if (!window.confirm(soru)) return
  hata.value = ''
  bilgi.value = ''
  try {
    const yol = kisi.is_guest
      ? `/api/trips/${props.tripId}/guests/${kisi.member_id}`
      : `/api/trips/${props.tripId}/members/${kisi.user_id}`
    await $fetch(yol, { method: 'DELETE' })
    if (kendim) {
      await navigateTo('/seyahatler')
      return
    }
    kisiler.value = kisiler.value.filter(k => k.member_id !== kisi.member_id)
  } catch (e) {
    hata.value = hataMesaji(e, 'Kişi çıkarılamadı.')
  }
}

onMounted(getir)
</script>

<template>
  <section class="kisiler v-kart" aria-label="Seyahatteki kişiler">
    <div class="ust">
      <h3>Kimler gidiyor?</h3>
      <span class="sayi">{{ kisiler.length }} kişi</span>
    </div>

    <div v-if="yukleniyor" class="v-iskelet iskelet" />

    <ul v-else class="liste">
      <li v-for="k in kisiler" :key="k.member_id">
        <span class="avatar" :class="{ misafir: k.is_guest }" aria-hidden="true">{{ ad(k)[0]?.toUpperCase() }}</span>
        <span class="ad">
          {{ ad(k) }}
          <small>{{ rolYazisi(k) }}{{ k.user_id !== null && k.user_id === benimId ? ' · sen' : '' }}</small>
        </span>
        <button
          v-if="k.role !== 'owner' && (sahipMiyim || (k.user_id !== null && k.user_id === benimId))"
          type="button"
          class="cikar"
          :aria-label="k.user_id === benimId ? 'Seyahatten ayrıl' : `${ad(k)} kişisini çıkar`"
          @click="cikar(k)"
        >
          {{ k.user_id === benimId ? 'Ayrıl' : 'Çıkar' }}
        </button>
      </li>
    </ul>

    <form v-if="sahipMiyim" class="ekle" @submit.prevent="ekle">
      <label class="sr" for="katilimci-email">Eklenecek kişinin e-postası ya da adı</label>
      <input
        id="katilimci-email"
        v-model="email"
        class="v-input"
        type="text"
        required
        maxlength="60"
        placeholder="E-posta ya da ad"
        autocomplete="off"
      >
      <button type="submit" class="v-buton-ikincil" :disabled="ekleniyor">
        {{ ekleniyor ? '…' : 'Ekle' }}
      </button>
    </form>
    <p v-if="sahipMiyim" class="v-yardim">
      <template v-if="!email || epostaMi">VoyageAI üyesini e-postasıyla ekle: seyahati görür, masraf ekler ama planı değiştiremez.</template>
      <template v-else>Hesabı olmayan arkadaş olarak eklenecek; sadece masraf bölüşümünde yer alır.</template>
    </p>

    <p v-if="hata" class="v-hata">{{ hata }}</p>
    <p v-if="bilgi" class="v-bilgi">{{ bilgi }}</p>
  </section>
</template>

<style scoped>
.kisiler {
  display: grid;
  gap: 12px;
  padding: 18px 20px;
}

.ust {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
}

h3 {
  margin: 0;
  font-size: 16px;
}

.sayi {
  color: var(--v-muted);
  font-size: 13px;
}

.iskelet {
  height: 48px;
}

.liste {
  display: grid;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.liste li {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.avatar {
  display: grid;
  flex: none;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: var(--v-gradient-soft);
  color: var(--v-lilac-deep);
  font-weight: 800;
}

.avatar.misafir {
  background: var(--v-surface-soft);
  color: var(--v-muted);
}

.ad {
  display: grid;
  flex: 1;
  min-width: 0;
  overflow: hidden;
  font-size: 14px;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ad small {
  color: var(--v-muted);
  font-size: 12px;
  font-weight: 600;
}

.cikar {
  padding: 4px 10px;
  border: 1px solid var(--v-line);
  border-radius: 10px;
  background: white;
  color: var(--v-pink-deep);
  font: inherit;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}

.ekle {
  display: flex;
  gap: 8px;
}

.ekle .v-input {
  padding: 10px 12px;
  font-size: 14px;
}

.v-hata,
.v-bilgi,
.v-yardim {
  margin: 0;
}

.sr {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
}
</style>
