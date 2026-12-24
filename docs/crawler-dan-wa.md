# Crawler dan WhatsApp: Target & Starter Guide

## Starter Awal Crawler (Playwright)

Tim dapat mulai dengan **Playwright** untuk mengeksplorasi halaman dinamis/JavaScript. Adapter boleh dikembangkan atau diganti dengan Search API, JSON API publik, RSS, JSON-LD, atau sumber publik lain yang sesuai. Pilih cara yang dapat dipelihara dan patuhi batas akses sumber.

Catatan: platform seperti LinkedIn dan Jobstreet dapat memiliki login-wall atau anti-bot; jangan bypass login atau CAPTCHA.

## Target Output Wajib ke Database

Apa pun metode pengumpulan dan ekstraksi, hasil yang disimpan harus memenuhi kontrak [database-schema.md](database-schema.md):

- **`jobs`**: `platform_origin`, `kind`, `source_url`, `application_url`, `title`, `company`, `content`, `content_hash`, `valid_until`, `status`.
- **`competitions`**: `source_url`, `title`, `content`, `content_hash`, `campus_eligible`, `eligibility`, `eligibility_quote`, `ai_confidence`, `deadline_at`, `status`.
- Gunakan `crawl_seen_urls` sebagai cache deduplikasi agar URL yang sama tidak diproses berulang.

## Confidence-Gated HITL (Aturan Inti)

| Kondisi | Target tindakan |
| --- | --- |
| `ai_confidence >= 0.85`, `campus_eligible = true`, dan field wajib lengkap | Auto-publish dan antrekan `whatsapp_broadcasts`, kecuali `WA_REQUIRE_APPROVAL=true`. |
| `0.50–0.84` atau hasil ambigu | Simpan sebagai `status = 'draft'` dan tahan di Approval Gate `/admin`. |
| `< 0.50`, bukan lomba, atau kedaluwarsa | Tolak dan catat keputusan di `crawl_seen_urls`. |

Admin juga dapat memakai **Quick-Paste** untuk memasukkan teks, URL, atau caption Instagram secara manual agar ditinjau.

## Target Pengumuman WhatsApp

Pengumuman bersifat satu arah dan tidak menggunakan LLM. Buat satu baris `whatsapp_broadcasts` per lomba dan dukung cara kirim `manual` maupun `bot`. Format berikut hanya contoh, silakan sesuaikan tampilan selama informasi penting tetap jelas:

```text
INFO LOMBA: {{title}}
Penyelenggara: {{organizer}}
Syarat: {{eligibility}}
Deadline: {{deadline}}
Daftar: {{registration_url}}
```

Jika `registration_url` kosong, gunakan `source_url` sebagai fallback.
