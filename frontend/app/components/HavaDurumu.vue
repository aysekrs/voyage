<script setup lang="ts">
// Seyahat tarihleri için hava tahmini (Open-Meteo, ücretsiz ve anahtarsız).
// Tahmin en fazla 16 gün ilerisi için var; daha uzak seyahatlerde bilgi notu gösterilir.
const props = defineProps<{ destinationId: number, startDate: string, endDate: string }>()

interface Gun {
  tarih: string
  kod: number
  enYuksek: number
  enDusuk: number
  yagmur: number | null
}

const GUN_MS = 86400000
const TAHMIN_GUNU = 15 // bugün + 15 = 16 günlük tahmin

const gunler = ref<Gun[]>([])
const durum = ref<'yukleniyor' | 'hazir' | 'uzak' | 'gecmis' | 'yok'>('yukleniyor')
const kalanGun = ref(0)

function isoGun(d: Date) {
  return d.toISOString().slice(0, 10)
}

// WMO hava kodu -> simge ve kısa açıklama
function havaBilgisi(kod: number) {
  if (kod === 0) return { ikon: '☀️', ad: 'Açık' }
  if (kod <= 2) return { ikon: '🌤️', ad: 'Az bulutlu' }
  if (kod === 3) return { ikon: '☁️', ad: 'Kapalı' }
  if (kod <= 48) return { ikon: '🌫️', ad: 'Sisli' }
  if (kod <= 57) return { ikon: '🌦️', ad: 'Çiseleme' }
  if (kod <= 67) return { ikon: '🌧️', ad: 'Yağmurlu' }
  if (kod <= 77) return { ikon: '🌨️', ad: 'Karlı' }
  if (kod <= 82) return { ikon: '🌦️', ad: 'Sağanak' }
  if (kod <= 86) return { ikon: '🌨️', ad: 'Kar sağanağı' }
  return { ikon: '⛈️', ad: 'Fırtına' }
}

function gunAdi(tarih: string) {
  return new Intl.DateTimeFormat('tr-TR', { weekday: 'short', day: 'numeric', month: 'short' })
    .format(new Date(`${tarih}T12:00:00`))
}

onMounted(async () => {
  const bugun = new Date(isoGun(new Date()))
  const baslangic = new Date(props.startDate.slice(0, 10))
  const bitis = new Date(props.endDate.slice(0, 10))
  const sonTahmin = new Date(bugun.getTime() + TAHMIN_GUNU * GUN_MS)

  if (bitis < bugun) { durum.value = 'gecmis'; return }
  if (baslangic > sonTahmin) {
    kalanGun.value = Math.ceil((baslangic.getTime() - sonTahmin.getTime()) / GUN_MS)
    durum.value = 'uzak'
    return
  }

  try {
    const merkez = await $fetch<{ lat: number | null, lon: number | null }>(`/api/sehirler/${props.destinationId}/merkez`)
    if (merkez.lat === null || merkez.lon === null) { durum.value = 'yok'; return }

    const ilk = baslangic < bugun ? bugun : baslangic
    const son = bitis > sonTahmin ? sonTahmin : bitis
    const veri = await $fetch<any>('https://api.open-meteo.com/v1/forecast', {
      query: {
        latitude: merkez.lat.toFixed(4),
        longitude: merkez.lon.toFixed(4),
        daily: 'weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max',
        timezone: 'auto',
        start_date: isoGun(ilk),
        end_date: isoGun(son)
      }
    })
    const d = veri?.daily
    gunler.value = (d?.time ?? []).map((t: string, i: number) => ({
      tarih: t,
      kod: d.weather_code[i],
      enYuksek: Math.round(d.temperature_2m_max[i]),
      enDusuk: Math.round(d.temperature_2m_min[i]),
      yagmur: d.precipitation_probability_max?.[i] ?? null
    }))
    durum.value = gunler.value.length ? 'hazir' : 'yok'
  } catch {
    durum.value = 'yok'
  }
})
</script>

<template>
  <section class="hava v-kart" aria-label="Hava durumu">
    <div class="ust">
      <h3>Hava durumu</h3>
      <a href="https://open-meteo.com/" target="_blank" rel="noopener" class="kaynak">Open-Meteo</a>
    </div>

    <div v-if="durum === 'yukleniyor'" class="gunler">
      <div v-for="n in 4" :key="n" class="v-iskelet iskelet" />
    </div>
    <p v-else-if="durum === 'uzak'" class="not">
      🗓 Tahmin seyahatten 16 gün önce görünür. Yaklaşık {{ kalanGun }} gün sonra tekrar bak.
    </p>
    <p v-else-if="durum === 'gecmis'" class="not">Bu seyahat tamamlandı.</p>
    <p v-else-if="durum === 'yok'" class="not">Bu şehir için hava tahmini alınamadı.</p>
    <div v-else class="gunler">
      <div v-for="g in gunler" :key="g.tarih" class="gun" :title="havaBilgisi(g.kod).ad">
        <span class="tarih">{{ gunAdi(g.tarih) }}</span>
        <span class="ikon" aria-hidden="true">{{ havaBilgisi(g.kod).ikon }}</span>
        <span class="sr">{{ havaBilgisi(g.kod).ad }}</span>
        <strong>{{ g.enYuksek }}°</strong>
        <span class="dusuk">{{ g.enDusuk }}°</span>
        <span v-if="g.yagmur !== null && g.yagmur >= 30" class="yagmur">☂ %{{ g.yagmur }}</span>
      </div>
    </div>
  </section>
</template>

<style scoped>
.hava {
  padding: 18px 20px;
}

.ust {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 12px;
}

h3 {
  margin: 0;
  font-size: 16px;
}

.kaynak {
  color: var(--v-soft);
  font-size: 11px;
  text-decoration: none;
}

.not {
  margin: 0;
  color: var(--v-muted);
  font-size: 14px;
}

.gunler {
  display: flex;
  gap: 8px;
  overflow-x: auto;
  scrollbar-width: thin;
}

.gun,
.iskelet {
  flex: none;
  width: 78px;
}

.iskelet {
  height: 112px;
}

.gun {
  display: grid;
  justify-items: center;
  gap: 2px;
  padding: 10px 6px;
  border-radius: 14px;
  background: var(--v-surface-soft);
  font-size: 13px;
}

.tarih {
  color: var(--v-muted);
  font-size: 11px;
  font-weight: 700;
  text-align: center;
}

.ikon {
  font-size: 24px;
}

.dusuk {
  color: var(--v-soft);
}

.yagmur {
  color: #5f74b3;
  font-size: 11px;
  font-weight: 700;
}

.sr {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
}
</style>
