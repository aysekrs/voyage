<script setup lang="ts">
// Tüm seyahatler: düzenleme ve silme (panel: /seyahatler)
import SeyahatListesi from '~/components/SeyahatListesi.vue'

const { kullanici, yenile } = useKullanici()

onMounted(async () => {
  if (!(kullanici.value ?? (await yenile()))) {
    await navigateTo({ path: '/login', query: { redirect: '/seyahatler/tumu' } })
  }
})
</script>

<template>
  <div class="kap sayfa-ic">
    <div v-if="kullanici" class="ust-satir">
      <NuxtLink to="/seyahatler" class="geri">← Panele dön</NuxtLink>
      <NuxtLink to="/seyahatler/yeni" class="v-buton">+ Yeni seyahat</NuxtLink>
    </div>
    <SeyahatListesi v-if="kullanici" />
  </div>
</template>

<style scoped>
.sayfa-ic {
  padding-top: 28px;
}

.ust-satir {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 18px;
}

.geri {
  color: var(--v-muted);
  font-size: 14px;
  font-weight: 700;
  text-decoration: none;
}
</style>
