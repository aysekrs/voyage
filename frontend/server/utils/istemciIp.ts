import { getRequestIP, type H3Event } from 'h3'

// 8. hafta: backend'in istek sınırı (rate limit) IP'ye göre sayıyor. Bütün istekler
// Nuxt üzerinden geldiği için backend herkesi Nuxt'un IP'si sanıyordu; bir kişi
// sınırı doldurunca herkes kilitleniyordu. Tarayıcının gerçek adresi bu başlıkla
// iletilir. Backend başlığa sadece kendi iç ağından (Nuxt'tan) gelirse güvenir.
// Site önünde bir ters vekil (Render, Nginx) varsa TRUST_PROXY=true verilir.
export function istemciBasligi(event: H3Event): Record<string, string> {
  const ip = getRequestIP(event, { xForwardedFor: process.env.TRUST_PROXY === 'true' })
  return ip ? { 'x-voyage-client-ip': ip } : {}
}
