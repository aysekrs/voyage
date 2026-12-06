<script setup lang="ts">
import { ref, computed, watch } from "vue";

interface RotaYeri {
  order: number;
  place_id: number;
  name: string;
  category: string | null;
  latitude: number;
  longitude: number;
  visit_minutes: number;
  distance_from_previous_km: number;
  travel_minutes: number;
}

interface Gun {
  day: number;
  places: RotaYeri[];
  visit_minutes: number;
  travel_minutes: number;
  total_minutes: number;
  distance_km: number;
  distance_before_2opt_km: number;
}

interface RotaCevabi {
  test_mode?: boolean;
  coordinate_source?: string;
  city: string;
  days: number;
  hours_per_day: number;
  total_distance_km: number;
  total_travel_minutes: number;
  routed_places: number;
  itinerary: Gun[];
  excluded: {
    missing_or_invalid_coordinates: number;
    missing_visit_duration: number;
    not_fitting_in_days: number;
  };
  not_fitting_places?: { place_id: number; name: string; visit_minutes: number }[];
  warning: string;
}

const props = defineProps<{ cityId: number }>();

const gunSayisi = ref(3);
const gunlukSaat = ref(5);
const aktifGun = ref(0);
const rota = ref<RotaCevabi | null>(null);
const adayTestModu = ref(false);
const aktifRotaTest = ref(false);
const yukleniyor = ref(false);
const hata = ref("");
const bildirim = ref("");
let istekNo = 0;
// Rota hesabı Nuxt sunucusu üzerinden gider (server/api/destinations/[id]/route.get.ts).
// Rotayı kaydetmek seyahate bağlıdır: seyahat sayfasındaki "Rota" sekmesi (hafta 6).

const seciliGun = computed(() => rota.value?.itinerary[aktifGun.value] ?? null);
const durakSayisi = computed(() => rota.value?.itinerary.reduce((a, g) => a + g.places.length, 0) ?? 0);

function sureYaz(dakika: number): string {
  const dk = Math.round(dakika);
  if (dk < 60) return `${dk} dk`;
  const saat = Math.floor(dk / 60);
  const kalan = dk % 60;
  return kalan ? `${saat} sa ${kalan} dk` : `${saat} sa`;
}

async function rotaGetir() {
  const buIstek = ++istekNo;
  yukleniyor.value = true;
  hata.value = "";
  bildirim.value = "";
  rota.value = null;
  aktifRotaTest.value = false;
  aktifGun.value = 0;
  try {
    const params = new URLSearchParams({
      days: String(gunSayisi.value),
      hours_per_day: String(gunlukSaat.value),
      include_candidates: String(adayTestModu.value)
    });
    const cevap = await fetch(`/api/destinations/${props.cityId}/route?${params}`);
    if (!cevap.ok) throw new Error(`API hatası: ${cevap.status}`);
    const sonuc: RotaCevabi = await cevap.json();
    if (buIstek !== istekNo) return;
    rota.value = sonuc;
    aktifRotaTest.value = sonuc.test_mode === true;
  } catch (error) {
    if (buIstek !== istekNo) return;
    hata.value = "Rota oluşturulamadı. Backend açık mı kontrol et.";
    console.error(error);
  } finally {
    if (buIstek === istekNo) yukleniyor.value = false;
  }
}

watch(() => props.cityId, () => {
  istekNo++;
  rota.value = null;
  aktifRotaTest.value = false;
  hata.value = "";
  bildirim.value = "";
  yukleniyor.value = false;
  aktifGun.value = 0;
});

function ayarlarDegisti() {
  istekNo++;
  rota.value = null;
  aktifRotaTest.value = false;
  hata.value = "";
  bildirim.value = "";
  aktifGun.value = 0;
}
</script>

<template>
  <section class="b-bolum">
    <p class="v-ust-yazi">Rota</p>
    <h2 class="v-baslik">Akıllı rota planlayıcı</h2>
    <p class="b-aciklama">Gün sayısını ve günlük gezi süresini seç. VoyageAI yakın yerleri aynı güne toplayıp ziyaret sırasını hesaplar.</p>

    <div class="b-alanlar">
      <div>
        <label for="rota-gun" class="b-etiket">Gün sayısı <strong>{{ gunSayisi }} gün</strong></label>
        <input id="rota-gun" v-model.number="gunSayisi" type="range" min="1" max="7"
          class="b-kaydirici" @input="ayarlarDegisti" />
      </div>
      <div>
        <label for="rota-saat" class="b-etiket">Günlük süre <strong>{{ gunlukSaat }} saat</strong></label>
        <input id="rota-saat" v-model.number="gunlukSaat" type="range" min="1" max="12"
          class="b-kaydirici" @input="ayarlarDegisti" />
      </div>
    </div>

    <div class="b-butonlar">
      <button type="button" class="v-buton" :disabled="yukleniyor" @click="rotaGetir">
        {{ yukleniyor ? "Hesaplanıyor..." : "Rotayı oluştur" }}
      </button>
    </div>

    <p class="b-not">
      Bu rota yalnızca önizlemedir. Kaydetmek ve AI ile değiştirmek için
      <NuxtLink to="/seyahatler">seyahatini</NuxtLink> aç ve <strong>Rota</strong> sekmesini kullan.
    </p>

    <p v-if="aktifRotaTest" class="b-uyari" role="status">
      Test rotası: aday koordinatlar doğrulanmamıştır.
    </p>
    <p v-if="bildirim" class="b-basari" role="status">{{ bildirim }}</p>
    <p v-if="hata" class="b-hata" role="alert">{{ hata }}</p>

    <div v-if="rota">
      <div class="b-ozet">
        <div class="b-ozet-kart">
          <span>Kuş uçuşu mesafe</span>
          <strong>{{ rota.total_distance_km.toFixed(1) }} km</strong>
        </div>
        <div class="b-ozet-kart">
          <span>Tahmini yol süresi</span>
          <strong>{{ sureYaz(rota.total_travel_minutes) }}</strong>
        </div>
        <div class="b-ozet-kart">
          <span>Durak sayısı</span>
          <strong>{{ durakSayisi }}</strong>
        </div>
        <div class="b-ozet-kart">
          <span>Planlanan gün</span>
          <strong>{{ rota.days }}</strong>
        </div>
      </div>

      <div class="b-sekmeler">
        <button v-for="(gun, index) in rota.itinerary" :key="gun.day" type="button"
          :class="['v-cip', { aktif: aktifGun === index }]" @click="aktifGun = index">
          Gün {{ gun.day }}
        </button>
      </div>

      <div v-if="seciliGun" class="b-gun">
        <h3>{{ seciliGun.day }}. gün</h3>
        <p class="b-gun-ozet">
          Ziyaret {{ sureYaz(seciliGun.visit_minutes) }} · Yol ~{{ sureYaz(seciliGun.travel_minutes) }} ·
          <strong>Toplam {{ sureYaz(seciliGun.total_minutes) }}</strong> · {{ seciliGun.distance_km.toFixed(1) }} km
        </p>
        <p v-if="seciliGun.places.length === 0" class="b-not">
          Bu güne yer kalmadı. Günlük süreyi azaltabilir ya da gün sayısını düşürebilirsin.
        </p>
        <div v-for="yer in seciliGun.places" :key="yer.place_id" class="b-durak">
          <span class="b-durak-no">{{ yer.order }}</span>
          <div>
            <p class="b-durak-ad">{{ yer.name }}</p>
            <p class="b-durak-alt">{{ yer.category ?? "Kategori belirtilmedi" }}</p>
            <p v-if="yer.order > 1" class="b-durak-yol">
              {{ yer.distance_from_previous_km <= 1.5 ? "🚶" : "🚇" }}
              Önceki duraktan {{ yer.distance_from_previous_km }} km · ~{{ yer.travel_minutes }} dk
            </p>
            <p v-else class="b-durak-yol">Günün başlangıç noktası</p>
          </div>
          <span class="b-durak-sure">{{ sureYaz(yer.visit_minutes) }}</span>
        </div>
        <ClientOnly>
          <RotaHaritasi v-if="seciliGun.places.length > 0" :key="`${cityId}-${seciliGun.day}`" :places="seciliGun.places" />
        </ClientOnly>
      </div>

      <div v-if="rota.excluded.not_fitting_in_days > 0" class="b-bilgi">
        <p><strong>{{ rota.excluded.not_fitting_in_days }} yer seçtiğin süreye sığmadı</strong>
          ({{ rota.days }} gün × {{ rota.hours_per_day }} saat).</p>
        <p>Hepsini görmek için gün sayısını veya günlük süreyi artırıp rotayı yeniden oluştur.</p>
        <p v-if="rota.not_fitting_places?.length">
          Bu rotaya girmeyenler: {{ rota.not_fitting_places.map((y) => y.name).join(", ") }}
        </p>
      </div>
      <p v-if="rota.excluded.missing_or_invalid_coordinates + rota.excluded.missing_visit_duration > 0" class="b-uyari">
        Verisi eksik olduğu için rotaya alınamayan:
        <span v-if="rota.excluded.missing_or_invalid_coordinates">{{ rota.excluded.missing_or_invalid_coordinates }} yerin koordinatı yok</span>
        <span v-if="rota.excluded.missing_or_invalid_coordinates && rota.excluded.missing_visit_duration"> · </span>
        <span v-if="rota.excluded.missing_visit_duration">{{ rota.excluded.missing_visit_duration }} yerin ziyaret süresi yok</span>
      </p>
      <p class="b-not">{{ rota.warning }}</p>
    </div>
  </section>
</template>
