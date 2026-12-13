<template>

  <div class="sayfa theme-light">

    <!-- ─── Yükleniyor ──────────────────────────────────────────── -->

    <div v-if="yukleniyor || mevcutKullanici" class="kart yukle-kart">

      <div class="spinner"></div>

      <p class="yukle-yazi">Oturum kontrol ediliyor…</p>

    </div>


    <!-- ─── Giriş / Kayıt ───────────────────────────────────────── -->

    <div v-else class="kart form-kart">

      <div class="travel-photo travel-photo-left" aria-hidden="true"></div>

      <div class="travel-photo travel-photo-right" aria-hidden="true"></div>

      <div class="flight-trail" aria-hidden="true">✈</div>

      <div class="voyage-brand" aria-label="VoyageAI">

        <div class="brand-star">✦</div>

        <h1 class="baslik"><span>Voyage</span><em>AI</em></h1>

        <p class="alt-baslik">HAYAL ET · PLANLA · KEŞFET</p>

      </div>

      <!-- Şifre Sıfırlama Formu -->

      <ResetPasswordForm

        v-if="sifreSifirlaAktif"

        @success="mesajGoster($event, 'basari')"

        @error="mesajGoster($event, 'hata')"

        @close="sifreSifirlaAktif = false"

      />

      <div v-else>

        <!-- Sekmeler -->

        <div class="sekme-grup">

          <button

            id="sekme-giris"

            class="sekme"

            :class="{ aktif: aktifSekme === 'giris' }"

            @click="aktifSekme = 'giris'; mesajTemizle()"

          >✈ &nbsp; Oturum Aç</button>

          <button

            id="sekme-kayit"

            class="sekme"

            :class="{ aktif: aktifSekme === 'kayit' }"

            @click="aktifSekme = 'kayit'; mesajTemizle()"

          >♙ &nbsp; Kayıt Ol</button>

          <div class="sekme-kayan" :class="{ sag: aktifSekme === 'kayit' }"></div>

        </div>

        <!-- Giriş Formu -->

        <LoginForm

          v-if="aktifSekme === 'giris'"

          @success="mesajGoster($event, 'basari')"

          @error="mesajGoster($event, 'hata')"

          @loginSuccess="onLoginSuccess"

          @forgotPassword="sifreSifirlaAc"

          @hataliGiris="onHataliGiris"

        />

        <!-- Kayıt Formu -->

        <RegisterForm

          v-if="aktifSekme === 'kayit'"

          @success="mesajGoster($event, 'basari')"

          @error="mesajGoster($event, 'hata')"

          @registered="onRegistered"

        />

      </div>

      <!-- Mesajlar -->

      <transition name="kayan">

        <div v-if="mesaj" :class="['mesaj', mesajTuru]" role="alert">

          <span class="mesaj-ikon">{{ mesajTuru === 'hata' ? '✕' : '✓' }}</span>

          {{ mesaj }}

        </div>

      </transition>

      <!-- 3 Hatalı Giriş Uyarısı -->

      <transition name="kayan">

        <div v-if="hataliGirisSayaci >= 3 && !sifreSifirlaAktif && !kullaniciAdiHatirlaAktif" class="mesaj kilitli-uyari" role="alert">

          <div class="kilitli-icerik">

            <span class="kilitli-ikon">🔒</span>

            <div>

              <strong>Çok fazla hatalı giriş!</strong>

              <p>Şifrenizi unuttuysanız sıfırlayabilirsiniz.</p>

            </div>

          </div>

          <button

            id="btn-sifre-sifirla-uyari"

            type="button"

            class="btn btn-turuncu btn-kucuk"

            @click="sifreSifirlaAc"

          >

            🔑 Şifremi Sıfırla

          </button>

        </div>

      </transition>

    </div>


  </div>

</template>

<script setup lang="ts">

import { ref, onMounted, watch } from 'vue'

// ── Durum ──────────────────────────────────────────────────────────────

const mevcutKullanici           = ref<string | null>(null)

const yukleniyor                = ref(true)    // sayfa açılırken oturum kontrol edilir

const islem                     = ref(false)   // buton yüklenme durumu (çıkış yaparken)

const aktifSekme                = ref<'giris' | 'kayit'>('giris')

const mesaj                     = ref('')

const mesajTuru                 = ref<'hata' | 'basari'>('hata')

const sifreSifirlaAktif         = ref(false)   // şifre sıfırlama ekranı aktif mi

const kullaniciAdiHatirlaAktif  = ref(false)   // kullanıcı adı hatırlatma ekranı aktif mi

const oturumlarModalAcik        = ref(false)   // aktif oturumlar modali açık mı

const loglarModalAcik           = ref(false)   // güvenlik logları modali açık mı

const profilModalAcik           = ref(false)   // profil ayarları modali açık mı

const hataliGirisSayaci         = ref(0)       // 3'e ulaşınca şifre sıfırlama uyarısı gösterilir

// Site tek (pastel) temayı kullanır. Eski koyu tema seçiminden kalan
// sınıflar diğer sayfalara sızmasın diye temizlenir.
onMounted(() => {
  if (!process.client) return
  localStorage.removeItem('theme')
  for (const el of [document.documentElement, document.body]) {
    el.classList.remove('theme-dark', 'theme-light')
  }
})

const route = useRoute()

async function yonlendir() {
  const redirect = route.query.redirect
  if (typeof redirect === 'string' && redirect.startsWith('/') && !redirect.startsWith('//')) {
    await navigateTo(redirect)
  } else {
    // 6. hafta: giriş yapan kullanıcı panelini görür
    await navigateTo('/seyahatler')
  }
}

let mesajZamanlayici: ReturnType<typeof setTimeout> | null = null

// ── Yardımcılar ────────────────────────────────────────────────────────

function mesajTemizle() {

  mesaj.value = ''

  if (mesajZamanlayici) {

    clearTimeout(mesajZamanlayici)

    mesajZamanlayici = null

  }

}

function mesajGoster(metin: string, tur: 'hata' | 'basari') {

  // Eski zamanlayıcı varsa temizle

  if (mesajZamanlayici) {

    clearTimeout(mesajZamanlayici)

  }

  mesaj.value   = metin

  mesajTuru.value = tur

  // 5 saniye sonra mesajı otomatik temizle

  mesajZamanlayici = setTimeout(() => {

    mesajTemizle()

  }, 5000)

}

// ── Sayfa yüklenince oturumu kontrol et ───────────────────────────────

onMounted(async () => {

  try {

    const veri = await $fetch<{ kullanici: string }>('/api/ben')

    mevcutKullanici.value = veri.kullanici
    // Zaten giriş yapılmış: hesap menüsü üst barda
    await yonlendir()

  } catch {

    mevcutKullanici.value = null

  } finally {

    yukleniyor.value = false

  }

})

// ── Olay Yönetimi (Event Handlers) ──────────────────────────────────────


async function onLoginSuccess(kullanici: string) {
  mevcutKullanici.value = kullanici
  hataliGirisSayaci.value = 0
  aktifSekme.value = 'giris'
  mesajTemizle()
  await useKullanici().yenile()
  await yonlendir()
}


function onRegistered() {

  aktifSekme.value = 'giris'

  mesajTemizle()

}

function onHataliGiris(sayac: number) {

  hataliGirisSayaci.value = sayac

}

function sifreSifirlaAc() {

  sifreSifirlaAktif.value = true

  hataliGirisSayaci.value = 0 // uyarısını kapat

  mesajTemizle()

}

function onAllSessionsRevoked() {

  mevcutKullanici.value = null

  mesajGoster('Tüm cihazlardaki oturumlarınız sonlandırıldı.', 'basari')

}

function onSessionRevoked() {

  mesajGoster('Seçilen cihazın oturumu sonlandırıldı.', 'basari')

}

// ── Çıkış Yap ────────────────────────────────────────────────────────────

async function cikisYap() {

  islem.value = true

  try {

    await $fetch('/api/cikis', { method: 'POST' })

  } catch { /* sessizce geç */ }

  mevcutKullanici.value = null

  islem.value = false

}

</script>

<style src="../assets/css/sayfalar/giris.css"></style>
