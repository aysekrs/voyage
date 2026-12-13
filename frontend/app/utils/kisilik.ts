// 9. hafta (Ayşe Kıraş): seyahat kişiliği testi.
// Kaydırıcılarla "doğa %40, yemek %30" ayarlamak yerine 5 eğlenceli soru sorulur;
// her cevap ilgi alanlarına puan verir, puanlar toplamı 100 olan ağırlıklara çevrilir.
// Hem yeni seyahat formunda hem grup uzlaştırıcıda (her üye için) kullanılır.

export type Alan = 'nature' | 'food' | 'history' | 'nightlife'
export type Agirliklar = Record<Alan, number>

export interface Secenek { metin: string, puan: Partial<Agirliklar> }
export interface Soru { soru: string, secenekler: Secenek[] }

export const ALANLAR: { key: Alan, ad: string, ikon: string }[] = [
  { key: 'nature', ad: 'Doğa', ikon: '🌿' },
  { key: 'food', ad: 'Yeme & içme', ikon: '🍝' },
  { key: 'history', ad: 'Kültür & tarih', ikon: '🏛️' },
  { key: 'nightlife', ad: 'Gece hayatı', ikon: '🌙' }
]

export const SORULAR: Soru[] = [
  {
    soru: 'Tatilde sabah 9. Neredesin?',
    secenekler: [
      { metin: 'Bir müzenin açılış kuyruğunda', puan: { history: 3 } },
      { metin: 'Yerel bir fırında kahvaltıda', puan: { food: 3 } },
      { metin: 'Sahilde ya da bir patikada', puan: { nature: 3 } },
      { metin: 'Hâlâ uykudayım, dün gece uzun sürdü', puan: { nightlife: 3 } }
    ]
  },
  {
    soru: 'Bir şehirde kaybolsan en mutlu olacağın yer?',
    secenekler: [
      { metin: 'Dar, taş döşeli tarihi sokaklar', puan: { history: 2, food: 1 } },
      { metin: 'Kalabalık bir pazar ve sokak yemekleri', puan: { food: 3 } },
      { metin: 'Büyük bir park ya da manzara tepesi', puan: { nature: 3 } },
      { metin: 'Müziğin sokağa taştığı bir mahalle', puan: { nightlife: 2, food: 1 } }
    ]
  },
  {
    soru: 'Seyahat fotoğraflarının çoğu…',
    secenekler: [
      { metin: 'Anıtlar, kiliseler, saraylar', puan: { history: 3 } },
      { metin: 'Tabaklar ve kahve fincanları', puan: { food: 3 } },
      { metin: 'Gün batımları ve manzaralar', puan: { nature: 3 } },
      { metin: 'Arkadaşlarla gece kareleri', puan: { nightlife: 3 } }
    ]
  },
  {
    soru: 'Bütçende fazladan 2.000 TL çıktı. Ne yaparsın?',
    secenekler: [
      { metin: 'Rehberli bir tarih turu', puan: { history: 3 } },
      { metin: 'Ünlü bir restoranda akşam yemeği', puan: { food: 3 } },
      { metin: 'Tekne turu ya da doğa gezisi', puan: { nature: 3 } },
      { metin: 'Konser ya da kulüp gecesi', puan: { nightlife: 3 } }
    ]
  },
  {
    soru: 'Akşam saat 10…',
    secenekler: [
      { metin: 'Otelde yarının rotasını çıkarıyorum', puan: { history: 2, nature: 1 } },
      { metin: 'Gece tatlısı için bir yer arıyorum', puan: { food: 3 } },
      { metin: 'Bir tepede yıldızlara bakıyorum', puan: { nature: 3 } },
      { metin: 'Gece daha yeni başlıyor', puan: { nightlife: 3 } }
    ]
  }
]

export interface Kisilik { ad: string, ikon: string, aciklama: string }

const KISILIKLER: Record<Alan, Kisilik> = {
  history: { ad: 'Kültür Kâşifi', ikon: '🏛️', aciklama: 'Bir şehrin hikâyesini taşlarından okursun; müzeler ve tarihi sokaklar senin oyun alanın.' },
  food: { ad: 'Lezzet Avcısı', ikon: '🍝', aciklama: 'Bir şehri tadıyla tanırsın; pazarlar, sokak yemekleri ve yerel mutfaklar rotanın merkezinde.' },
  nature: { ad: 'Doğa Ruhu', ikon: '🌿', aciklama: 'Kalabalıktan çok manzara ararsın; parklar, sahiller ve yürüyüş yolları seni çeker.' },
  nightlife: { ad: 'Gece Kuşu', ikon: '🌙', aciklama: 'Şehir asıl güneş batınca uyanır; müzik, barlar ve gece sokakları senin zamanın.' }
}
const DENGELI: Kisilik = {
  ad: 'Dengeli Gezgin',
  ikon: '🧭',
  aciklama: 'Biraz tarih, biraz lezzet, biraz manzara… Her şeyden tadına bakmak istersin.'
}

// Puanları toplamı 100 olan, 5'in katı ağırlıklara çevirir (en büyük kalan yöntemi)
export function agirliklaraCevir(puanlar: Agirliklar): Agirliklar {
  const taban = 1 // hiç seçilmeyen alan tamamen sıfırlanmasın
  const ham = ALANLAR.map(a => ({ key: a.key, deger: (puanlar[a.key] ?? 0) + taban }))
  const toplam = ham.reduce((t, x) => t + x.deger, 0)
  const birim = ham.map(x => ({ key: x.key, tam: Math.floor((x.deger / toplam) * 20), kalan: ((x.deger / toplam) * 20) % 1 }))
  let eksik = 20 - birim.reduce((t, x) => t + x.tam, 0)
  for (const x of [...birim].sort((a, b) => b.kalan - a.kalan)) {
    if (eksik <= 0) break
    x.tam += 1
    eksik -= 1
  }
  const sonuc = { nature: 0, food: 0, history: 0, nightlife: 0 } as Agirliklar
  for (const x of birim) sonuc[x.key] = x.tam * 5
  return sonuc
}

// cevaplar: her soru için seçilen seçeneğin sırası
export function testiHesapla(cevaplar: number[]): { agirliklar: Agirliklar, kisilik: Kisilik } {
  const puanlar: Agirliklar = { nature: 0, food: 0, history: 0, nightlife: 0 }
  cevaplar.forEach((secim, i) => {
    const puan = SORULAR[i]?.secenekler[secim]?.puan ?? {}
    for (const [alan, deger] of Object.entries(puan)) puanlar[alan as Alan] += deger ?? 0
  })
  const agirliklar = agirliklaraCevir(puanlar)
  return { agirliklar, kisilik: kisilikBul(agirliklar) }
}

export function kisilikBul(agirliklar: Agirliklar): Kisilik {
  const sirali = [...ALANLAR].sort((a, b) => agirliklar[b.key] - agirliklar[a.key])
  const ilk = sirali[0]!
  // Belirgin bir öne çıkan yoksa dengeli
  if (agirliklar[ilk.key] < 40) return DENGELI
  return KISILIKLER[ilk.key]
}
