<script setup lang="ts">
// 6. hafta: Profil sayfası — hesap bilgileri, ayarlar ve geçmiş seyahatler
import { computed, onMounted, ref } from 'vue'
import ProfileModal from '~/components/ProfileModal.vue'
import ActiveSessionsModal from '~/components/ActiveSessionsModal.vue'
import AuditLogsModal from '~/components/AuditLogsModal.vue'
import SeyahatKarti from '~/components/SeyahatKarti.vue'

interface Ben {
  kullanici: string
  email: string
  olusturulma: string
}

const { kullanici, yenile, cikisYap } = useKullanici()

const ben = ref<Ben | null>(null)
const panel = ref<any>(null)
const hata = ref('')
const profilAcik = ref(false)
const oturumlarAcik = ref(false)
const loglarAcik = ref(false)

const ad = computed(() => (ben.value?.email ?? kullanici.value ?? '').split('@')[0])
const ulkeSayisi = computed(() => {
  if (!panel.value) return 0
  const hepsi = [...panel.value.upcoming, ...panel.value.past]
  return new Set(hepsi.map((s: any) => s.country).filter(Boolean)).size
})
const uyelik = computed(() =>
  ben.value
    ? new Date(ben.value.olusturulma).toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', year: 'numeric' })
    : ''
)

async function getir() {
  hata.value = ''
  try {
    const [b, p] = await Promise.all([$fetch<Ben>('/api/ben'), $fetch('/api/dashboard')])
    ben.value = b
    panel.value = p
  } catch {
    hata.value = 'Profil bilgileri yüklenemedi.'
  }
}

onMounted(async () => {
  if (!(kullanici.value ?? (await yenile()))) {
    await navigateTo({ path: '/login', query: { redirect: '/profil' } })
    return
  }
  await getir()
})
</script>

<template>
  <div v-if="kullanici" class="kap profil">
    <p v-if="hata" class="hata">{{ hata }}</p>

    <!-- Hesap kartı -->
    <section class="hesap v-kart">
      <span class="avatar" aria-hidden="true">{{ ad[0]?.toUpperCase() }}</span>
      <div class="hesap-yazi">
        <span class="v-ust-yazi">Profil</span>
        <h1>{{ ad }}</h1>
        <p>{{ ben?.email }}<span v-if="uyelik"> · {{ uyelik }} tarihinden beri üye</span></p>
      </div>

      <div class="hesap-butonlar">
        <button type="button" class="v-buton-ikincil" @click="profilAcik = true">Profil ayarları</button>
        <button type="button" class="v-buton-ikincil" @click="oturumlarAcik = true">Aktif oturumlar</button>
        <button type="button" class="v-buton-ikincil" @click="loglarAcik = true">Güvenlik kayıtları</button>
        <button type="button" class="v-buton-ikincil cikis" @click="cikisYap">Çıkış yap</button>
      </div>
    </section>

    <!-- Sayılar -->
    <section v-if="panel" class="sayilar">
      <div class="sayi v-kart">
        <strong>{{ panel.stats.total }}</strong>
        <span>toplam seyahat</span>
      </div>
      <div class="sayi v-kart">
        <strong>{{ panel.stats.completed }}</strong>
        <span>tamamlanan</span>
      </div>
      <div class="sayi v-kart">
        <strong>{{ panel.stats.upcoming }}</strong>
        <span>yaklaşan</span>
      </div>
      <div class="sayi v-kart">
        <strong>{{ ulkeSayisi }}</strong>
        <span>farklı ülke</span>
      </div>
    </section>

    <!-- Geçmiş seyahatler -->
    <section v-if="panel" class="bolum">
      <div class="bolum-ust">
        <h2 class="v-baslik">Geçmiş seyahatlerim</h2>
        <NuxtLink to="/seyahatler" class="baglanti">Panele git →</NuxtLink>
      </div>
      <p v-if="!panel.past.length" class="bos">Henüz tamamlanmış bir seyahatin yok. Bitirdiğin seyahatler burada birikecek.</p>
      <div v-else class="izgara">
        <SeyahatKarti v-for="s in panel.past" :key="s.id" :seyahat="s" />
      </div>
    </section>

    <ProfileModal v-model="profilAcik" @profile-updated="getir" />
    <ActiveSessionsModal v-model="oturumlarAcik" @all-revoked="cikisYap" />
    <AuditLogsModal v-model="loglarAcik" />
  </div>
</template>

<style scoped>
.profil {
  padding-top: 32px;
}

.hata {
  color: var(--v-pink-deep);
}

.hesap {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 22px;
  padding: clamp(22px, 3vw, 32px);
  border-radius: 28px;
  background: var(--v-gradient-soft);
}

.avatar {
  display: grid;
  flex: none;
  place-items: center;
  width: 84px;
  height: 84px;
  border-radius: 50%;
  background: var(--v-gradient-button);
  color: white;
  font-size: 36px;
  font-weight: 800;
  box-shadow: 0 10px 24px rgba(133, 114, 183, 0.3);
}

.hesap-yazi {
  flex: 1;
  min-width: 220px;
}

.hesap-yazi h1 {
  margin: 4px 0;
  font-size: clamp(26px, 3vw, 36px);
  font-weight: 800;
  letter-spacing: -0.8px;
}

.hesap-yazi p {
  margin: 0;
  color: #5f6a82;
}

.hesap-butonlar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.cikis {
  color: var(--v-pink-deep);
}

.sayilar {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 14px;
  margin-top: 18px;
}

.sayi {
  display: grid;
  gap: 2px;
  padding: 18px 20px;
  border-radius: 20px;
}

.sayi strong {
  font-size: 28px;
}

.sayi span {
  color: var(--v-muted);
  font-size: 13px;
  font-weight: 700;
}

.bolum {
  margin-top: 40px;
}

.bolum-ust {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}

.baglanti {
  color: var(--v-lilac-deep);
  font-size: 14px;
  font-weight: 800;
  text-decoration: none;
}

.bos {
  color: var(--v-muted);
}

.izgara {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
  gap: 18px;
}

@media (max-width: 760px) {
  .sayilar {
    grid-template-columns: 1fr 1fr;
  }
}
</style>
