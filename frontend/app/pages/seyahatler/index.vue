<script setup lang="ts">
// 6. hafta: Panel (dashboard) — sıradaki seyahat, sayılar, yaklaşan ve geçmiş seyahatler
import { computed, onMounted, ref, watch } from 'vue'
import DurumEtiketi from '~/components/DurumEtiketi.vue'
import SeyahatKarti from '~/components/SeyahatKarti.vue'

interface PanelSeyahati {
  id: number
  title: string
  destination: string | null
  selected_destination_id: number | null
  country: string | null
  start_date: string
  end_date: string
  status: string
  timing: 'yaklasan' | 'devam' | 'gecmis'
  days_left: number
  budget_try: number | string | null
  people_count: number | null
  role: string
}

interface Panel {
  next_trip: PanelSeyahati | null
  upcoming: PanelSeyahati[]
  past: PanelSeyahati[]
  stats: {
    total: number
    upcoming: number
    past: number
    draft: number
    planned: number
    completed: number
    upcoming_budget_try: number
  }
}

const { kullanici, yenile } = useKullanici()
const { fotolar, getir: fotoGetir } = useSehirFotografi()
const { liste: favoriler, yukle: favorileriYukle } = useFavoriler()

watch(favoriler, liste => liste.forEach(f => fotoGetir(f.destination_id, f.city, f.country)), { immediate: true })

const panel = ref<Panel | null>(null)
const yukleniyor = ref(true)
const hata = ref('')

const ad = computed(() => (kullanici.value ?? '').split('@')[0])
const sonraki = computed(() => panel.value?.next_trip ?? null)
const digerYaklasanlar = computed(() =>
  (panel.value?.upcoming ?? []).filter(s => s.id !== sonraki.value?.id)
)
const sonrakiFoto = computed(() =>
  sonraki.value?.selected_destination_id ? fotolar.value[sonraki.value.selected_destination_id]?.url : null
)

function tl(v: number | string | null | undefined) {
  return new Intl.NumberFormat('tr-TR', { style: 'currency', currency: 'TRY', maximumFractionDigits: 0 }).format(Number(v ?? 0))
}

function uzunTarih(d: string) {
  return new Date(`${d}T00:00:00`).toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', year: 'numeric' })
}

async function getir() {
  yukleniyor.value = true
  hata.value = ''
  try {
    panel.value = await $fetch<Panel>('/api/dashboard')
    const s = panel.value.next_trip
    if (s?.selected_destination_id && s.destination) {
      fotoGetir(s.selected_destination_id, s.destination, s.country ?? undefined)
    }
  } catch (e: any) {
    hata.value = e?.data?.message || 'Panel yüklenemedi.'
  } finally {
    yukleniyor.value = false
  }
}

onMounted(async () => {
  if (!(kullanici.value ?? (await yenile()))) {
    await navigateTo({ path: '/login', query: { redirect: '/seyahatler' } })
    return
  }
  favorileriYukle(true)
  await getir()
})
</script>

<template>
  <div v-if="kullanici" class="kap panel">
    <!-- Selam -->
    <header class="ust">
      <div>
        <span class="v-ust-yazi">Seyahatlerim</span>
        <h1>Merhaba, {{ ad }}</h1>
        <p v-if="panel && panel.stats.total">
          {{ panel.stats.upcoming }} yaklaşan, {{ panel.stats.past }} geçmiş seyahatin var.
        </p>
      </div>
      <div class="ust-butonlar">
        <NuxtLink to="/seyahatler/tumu" class="v-buton-ikincil">Tüm seyahatleri yönet</NuxtLink>
        <NuxtLink to="/seyahatler/yeni" class="v-buton">+ Yeni seyahat</NuxtLink>
      </div>
    </header>

    <!-- Yüklenirken iskelet -->
    <div v-if="yukleniyor" aria-busy="true" aria-label="Panel yükleniyor">
      <div class="v-iskelet iskelet-sonraki" />
      <div class="sayilar">
        <div v-for="n in 4" :key="n" class="v-iskelet iskelet-sayi" />
      </div>
    </div>
    <p v-else-if="hata" class="durum-yazi hata">{{ hata }}</p>

    <template v-else-if="panel">
      <!-- Hiç seyahat yok -->
      <section v-if="!panel.stats.total" class="bos v-kart">
        <span class="bos-ikon" aria-hidden="true">✈</span>
        <h2>İlk seyahatini planlayalım</h2>
        <p>Bütçeni ve ilgi alanlarını söyle; sana uygun şehirleri birlikte bulalım.</p>
        <div class="bos-butonlar">
          <NuxtLink to="/seyahatler/yeni" class="v-buton">Seyahat oluştur</NuxtLink>
          <NuxtLink to="/" class="v-buton-ikincil">Şehirleri keşfet</NuxtLink>
        </div>
      </section>

      <template v-else>
        <!-- Sıradaki seyahat -->
        <NuxtLink
          v-if="sonraki"
          :to="`/seyahatler/${sonraki.id}`"
          class="sonraki"
          :class="{ fotolu: sonrakiFoto }"
          :style="sonrakiFoto
            ? { backgroundImage: `linear-gradient(90deg, rgba(41,48,66,.78) 0%, rgba(41,48,66,.35) 60%, rgba(41,48,66,.1) 100%), url(${sonrakiFoto})` }
            : { background: sehirGecisi(sonraki.selected_destination_id ?? sonraki.id) }"
        >
          <div class="sonraki-yazi">
            <span class="sonraki-ust">
              {{ sonraki.timing === 'devam' ? 'Şu an seyahattesin' : 'Sıradaki seyahatin' }}
            </span>
            <h2>{{ sonraki.destination || sonraki.title }}</h2>
            <p>
              {{ sonraki.destination ? sonraki.title + ' · ' : '' }}{{ uzunTarih(sonraki.start_date) }} – {{ uzunTarih(sonraki.end_date) }}
            </p>
            <div class="sonraki-alt">
              <DurumEtiketi :status="sonraki.status" />
              <span v-if="sonraki.status === 'taslak'" class="ipucu">Şehir seçmek için seyahati aç →</span>
            </div>
          </div>

          <div v-if="sonraki.timing === 'yaklasan'" class="geri-sayim">
            <strong>{{ sonraki.days_left }}</strong>
            <span>gün kaldı</span>
          </div>
        </NuxtLink>

        <!-- Sayılar -->
        <section class="sayilar">
          <div class="sayi v-kart">
            <span>Yaklaşan</span>
            <strong>{{ panel.stats.upcoming }}</strong>
          </div>
          <div class="sayi v-kart">
            <span>Şehir bekleyen taslak</span>
            <strong>{{ panel.stats.draft }}</strong>
          </div>
          <div class="sayi v-kart">
            <span>Tamamlanan</span>
            <strong>{{ panel.stats.completed }}</strong>
          </div>
          <div class="sayi v-kart">
            <span>Yaklaşanların bütçesi</span>
            <strong>{{ tl(panel.stats.upcoming_budget_try) }}</strong>
          </div>
        </section>

        <!-- Yaklaşan -->
        <section v-if="digerYaklasanlar.length" class="bolum">
          <h2 class="v-baslik">Yaklaşan seyahatler</h2>
          <div class="izgara">
            <SeyahatKarti v-for="s in digerYaklasanlar" :key="s.id" :seyahat="s" />
          </div>
        </section>

        <!-- Favori şehirler -->
        <section v-if="favoriler.length" class="bolum">
          <h2 class="v-baslik">Favori şehirlerim</h2>
          <div class="favori-serit">
            <NuxtLink
              v-for="f in favoriler"
              :key="f.destination_id"
              :to="`/sehir/${f.destination_id}`"
              class="favori-kart"
              :style="fotolar[f.destination_id]?.url
                ? { backgroundImage: `linear-gradient(180deg, rgba(41,48,66,0) 35%, rgba(41,48,66,.75) 100%), url(${fotolar[f.destination_id]!.url})` }
                : { background: sehirGecisi(f.destination_id) }"
              :class="{ fotolu: fotolar[f.destination_id]?.url }"
            >
              <FavoriButonu class="favori-kalp" :sehir="{ id: f.destination_id, name: f.city, country: f.country }" />
              <strong>{{ f.city }}</strong>
              <span>{{ f.country }}</span>
            </NuxtLink>
          </div>
        </section>

        <!-- Geçmiş -->
        <section class="bolum">
          <h2 class="v-baslik">Geçmiş seyahatler</h2>
          <p v-if="!panel.past.length" class="durum-yazi">Henüz tamamlanmış bir seyahatin yok.</p>
          <div v-else class="izgara">
            <SeyahatKarti v-for="s in panel.past" :key="s.id" :seyahat="s" />
          </div>
        </section>
      </template>
    </template>
  </div>
</template>

<style scoped>
.panel {
  padding-top: 32px;
}

.ust {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 24px;
}

.ust h1 {
  margin: 6px 0 4px;
  font-size: clamp(28px, 3.6vw, 40px);
  font-weight: 800;
  letter-spacing: -1px;
}

.ust p {
  margin: 0;
  color: var(--v-muted);
}

.ust-butonlar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.durum-yazi {
  color: var(--v-muted);
}

.durum-yazi.hata {
  color: var(--v-pink-deep);
}

/* Sıradaki seyahat */
.sonraki {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  min-height: 260px;
  padding: clamp(24px, 4vw, 40px);
  border-radius: 28px;
  background-position: center;
  background-size: cover;
  color: var(--v-ink);
  text-decoration: none;
  transition: transform 0.2s, box-shadow 0.2s;
}

.sonraki:hover {
  transform: translateY(-2px);
  box-shadow: 0 18px 40px rgba(77, 86, 140, 0.18);
}

.sonraki.fotolu {
  color: white;
}

.sonraki-ust {
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 1.6px;
  text-transform: uppercase;
  opacity: 0.85;
}

.sonraki h2 {
  margin: 8px 0 6px;
  font-family: var(--v-font-accent);
  font-size: clamp(36px, 5vw, 58px);
  font-weight: 400;
  letter-spacing: -1px;
  line-height: 1;
}

.sonraki p {
  margin: 0 0 14px;
  font-size: 15px;
  opacity: 0.9;
}

.sonraki-alt {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}

.ipucu {
  font-size: 13px;
  font-weight: 700;
}

.geri-sayim {
  display: grid;
  flex: none;
  place-items: center;
  width: 108px;
  height: 108px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.92);
  color: var(--v-ink);
  line-height: 1;
}

.geri-sayim strong {
  font-size: 36px;
}

.geri-sayim span {
  margin-top: -18px;
  color: var(--v-muted);
  font-size: 12px;
  font-weight: 700;
}

/* Sayılar */
.sayilar {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 14px;
  margin-top: 18px;
}

.sayi {
  display: grid;
  gap: 6px;
  padding: 18px 20px;
  border-radius: 20px;
}

.sayi span {
  color: var(--v-muted);
  font-size: 13px;
  font-weight: 700;
}

.sayi strong {
  font-size: 26px;
  font-variant-numeric: tabular-nums;
}

/* Bölümler */
.bolum {
  margin-top: 40px;
}

.iskelet-sonraki {
  height: 240px;
  border-radius: 28px;
}

.iskelet-sayi {
  height: 92px;
  border-radius: 20px;
}

.favori-serit {
  display: flex;
  gap: 14px;
  padding-bottom: 6px;
  overflow-x: auto;
  scroll-snap-type: x mandatory;
}

.favori-kart {
  position: relative;
  display: flex;
  flex: none;
  flex-direction: column;
  justify-content: flex-end;
  width: 190px;
  height: 150px;
  padding: 14px;
  border-radius: 20px;
  background-position: center;
  background-size: cover;
  color: var(--v-ink);
  text-decoration: none;
  scroll-snap-align: start;
}

.favori-kart.fotolu {
  color: white;
}

.favori-kart strong {
  font-size: 17px;
}

.favori-kart span {
  font-size: 13px;
  opacity: 0.85;
}

.favori-kalp {
  position: absolute;
  top: 10px;
  right: 10px;
}

.bolum .v-baslik {
  margin-bottom: 16px;
}

.izgara {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
  gap: 18px;
}

/* Boş durum */
.bos {
  display: grid;
  justify-items: center;
  gap: 10px;
  padding: 56px 24px;
  text-align: center;
}

.bos-ikon {
  display: grid;
  place-items: center;
  width: 64px;
  height: 64px;
  border-radius: 50%;
  background: var(--v-gradient-soft);
  color: #7c86bb;
  font-size: 28px;
}

.bos h2 {
  margin: 6px 0 0;
}

.bos p {
  margin: 0 0 10px;
  color: var(--v-muted);
}

.bos-butonlar {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
}

@media (max-width: 760px) {
  .sayilar {
    grid-template-columns: 1fr 1fr;
  }

  .geri-sayim {
    width: 84px;
    height: 84px;
  }
}
</style>
