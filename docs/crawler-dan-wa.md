# Crawler, Ekstraksi AI, dan WhatsApp

Dokumen ini menjelaskan worker di `services/engine`. WhatsApp hanya dipakai untuk pengumuman satu arah.

## 1. Crawler Loker dan Magang

Crawler mencakup LinkedIn, Jobstreet, Glints, Kalibrr, Dealls, dan Karirhub melalui Google Jobs Search API serta adapter publik seperti JSON API, RSS, sitemap, dan JSON-LD `JobPosting`. Sumber yang memerlukan layanan berbayar tetap opsional. Jangan melewati login, CAPTCHA, Turnstile, atau rate limit; patuhi `robots.txt`, batasi request, redirect, ukuran, dan timeout.

Query disimpan di konfigurasi engine dan dapat mencakup `magang mahasiswa indonesia`, `internship indonesia`, `fresh graduate indonesia`, serta query bidang yang relevan. Normalisasikan domain ke `platform_origin`. Dedup dengan `(source_id, external_id)` dan `source_url` kanonik; cek judul/perusahaan untuk duplikasi lintas portal. Hitung `content_hash = sha256(title + "\n" + content)` dan buat ulang embedding hanya ketika hash berubah. `valid_until` memakai deadline listing; tanpa deadline gunakan `posted_at + 30 hari`. Listing tanpa masa berlaku yang dapat ditentukan tidak dipublikasikan.

## 2. AI Crawler Lomba berdasarkan Keyword

Search memakai sumber publik/Search API, kata kunci lintas bidang, dan operator negatif. Periksa `crawl_seen_urls` sebelum fetch. URL dikanonikalisasi, dibatasi dari SSRF, lalu diambil dengan batas waktu dan ukuran. Metadata/JSON-LD/OpenGraph diekstrak lebih dulu; LLM mengisi field terstruktur dan `eligibility_quote` harus cocok dengan teks sumber. Jika LLM tidak tersedia, simpan kandidat sebagai draft untuk kurasi.

### Routing confidence tiga tingkat (HITL #1)

Field wajib publish: judul, konten, eligibility tidak kosong, `campus_eligible=true`, deadline belum lewat, serta URL registrasi atau URL sumber yang dapat dipakai. `opens_at` boleh kosong.

| Kondisi | Tindakan |
| --- | --- |
| `ai_confidence >= AUTO_PUBLISH_THRESHOLD` (default `0.85`), field wajib lengkap, eligibility valid dan `campus_eligible=true` | Publish dan set `crawl_seen_urls.decision='accepted'`. Buat antrean `whatsapp_broadcasts`, kecuali `WA_REQUIRE_APPROVAL=true`, yang menahan pengiriman untuk persetujuan admin. |
| `0.50 <= ai_confidence < AUTO_PUBLISH_THRESHOLD`, atau hasil ambigu/field wajib kurang | Simpan `competitions.status='draft'`, set `crawl_seen_urls.decision='needs_review'`, dan hentikan alur otomatis di Approval Gate `/admin`. Admin melihat confidence dan kutipan eligibility, lalu memperbaiki dan Approve & Send WA atau Reject. |
| `< 0.50`, bukan pengumuman lomba, sudah kedaluwarsa, atau tidak eligible | Jangan publish; catat keputusan penolakan pada `crawl_seen_urls` sebagai `rejected_not_opportunity`, `rejected_expired`, atau `rejected_ineligible`. |

Nilai ambang atas berasal dari `.env` (`AUTO_PUBLISH_THRESHOLD=0.85`). Kondisi expired/ineligible/not-competition tetap menolak meskipun confidence tinggi. Draft tidak menghasilkan broadcast sampai admin mempublish.

### Quick-Paste Admin

`/admin` menerima URL atau teks/caption/paste manual. Gunakan ekstraktor yang sama, tetapi hasil selalu dibuat sebagai `draft`; admin memeriksa field dan bukti eligibility sebelum publish atau reject.

## 3. WhatsApp: antrean, state machine, dan template

Saat lomba dipublikasikan dan aturan approval mengizinkan, buat satu baris `whatsapp_broadcasts` per kompetisi. Constraint unik `competition_id` mencegah duplikasi.

```text
queued -> sending -> sent
                   -> failed
queued -> skipped (kompetisi expired/archived sebelum dikirim)
failed -> queued (retry manual setelah pemeriksaan admin)
```

Mode `manual` (default) menampilkan pesan siap salin/share; admin menandai terkirim dan mengisi `sent_at` serta `sent_by`. Mode `bot` mengirim melalui `WA_GATEWAY_URL` dengan token yang dikonfigurasi. Worker mengambil antrean dengan penguncian baris. Kegagalan jaringan ambigu tidak di-retry otomatis untuk mencegah duplikasi; admin memeriksa grup sebelum retry. Tidak ada LLM dan bot tidak membaca pesan anggota.

```text
*INFO LOMBA | {{title}}*
Penyelenggara: {{organizer}}
Kategori: {{category_label}} ({{team_mode_label}})

Ringkasan:
{{content}}

Syarat peserta: {{eligibility}}
Deadline: {{deadline_formatted_wib}}
{{#if fee_text}}Biaya: {{fee_text}}{{/if}}
{{#if prize_text}}Hadiah: {{prize_text}}{{/if}}

Daftar: {{registration_url}}
{{#if guidebook_url}}Guidebook: {{guidebook_url}}{{/if}}
```

Field opsional yang kosong dihilangkan dari `rendered_message`.
