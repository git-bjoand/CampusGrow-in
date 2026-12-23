# Spesifikasi Crawler, AI Extraction & Bot WhatsApp

Dokumen ini merinci cara kerja seluruh worker background di `services/engine` (Python) untuk **CampusGrow-in**.

---

## 1. Crawler Loker & Magang: Jalur Default Rp0

V1 mengutamakan sumber publik gratis, tanpa API berbayar. Adapter berbayar opsional disiapkan dengan `is_enabled = false` di awal. Jangan mengakali login-wall, CAPTCHA, atau anti-bot.

### Arsitektur Pluggable Source Adapters

| Jalur | Platform / Sumber | Cara Ambil Data | Catatan Stabilitas |
| --- | --- | --- | --- |
| **Public JSON API (Rp0)** | Karirhub / Maganghub Kemnaker | REST JSON endpoint publik | Terstruktur, tanpa LLM. |
| **RSS / WP-JSON (Rp0)** | Website CDC kampus / mitra | `/feed` atau `/wp-json/wp/v2/posts` | Ringan dan resmi milik kampus. |
| **Sitemap / JSON-LD (Rp0)** | Dealls, Kalibrr, Glints (halaman publik) | Sitemap dan `schema.org/JobPosting` JSON-LD | Rate-limit sopan dan taati `robots.txt`. |
| **Input mitra (Rp0)** | Loker mitra | Seed atau input admin | Kurasi langsung oleh admin. |
| **Jobs Search API (opsional)** | Google Jobs, LinkedIn, Jobstreet, Indeed | Serper `/jobs` atau JSearch API | Adapter berbayar, nonaktif di awal (`is_enabled = false`). |

> Pantangan: **tidak pernah** menggunakan bot untuk bypass login, CAPTCHA, Turnstile, atau rate-limit platform pihak ketiga.

### Query Sumber Loker

Daftar query disimpan di `services/engine/config/keywords.yaml` dan dijalankan terjadwal (mis. 1x per hari) lintas bidang di Indonesia. Saat memakai adapter pencarian, `ddg_free` menjadi default gratis tanpa API key:
- `magang mahasiswa indonesia`
- `internship indonesia`
- `fresh graduate indonesia`
- `entry level indonesia`
- Query spesifik tambahan sesuai kebutuhan CDC (mis. `data analyst intern`, `software engineer intern`, `marketing intern`, `ui ux intern`, `finance intern`).

### Deduplikasi, Hash & Masa Berlaku

1. **Normalisasi `platform_origin`**: petakan domain tautan lamaran ke slug konsisten (`linkedin`, `jobstreet`, `glints`, `kalibrr`, `dealls`, `karirhub`, `cdc`, atau `other`).
2. **Dedup**:
   - Primer: `(source_id, external_id)` atau `source_url` kanonik.
   - Lintas portal: cek kecocokan `lower(btrim(company))` + `lower(btrim(title))` dalam rentang 14 hari terakhir agar loker yang sama dari LinkedIn & Jobstreet tidak tampil ganda.
3. **Hemat embedding**: hitung `content_hash = sha256(title + "\n" + content)`. Panggil API embedding hanya bila `content_hash` baru atau berubah.
4. **`valid_until`**: gunakan deadline resmi listing; bila tidak tersedia, gunakan `posted_at + interval '30 days'`. Jika keduanya tidak diketahui, jangan publikasikan. HTTP 200 tidak cukup untuk memperpanjang umur listing.

---

## 2. AI Crawler Lomba by Keyword (V1, Rp0)

Tujuan: menemukan lomba mahasiswa terbaru dengan sumber gratis. Ambil agregator lomba publik dan Puspresnas/BPTI via `httpx` + `trafilatura`/RSS; discovery keyword memakai `services/engine/config/keywords.yaml` melalui `ddg_free`, dengan jeda sopan dan deduplikasi `crawl_seen_urls`. Quick-Paste Admin menerima URL atau caption Instagram. Layanan berbayar menjadi adapter opsional, `is_enabled = false` di awal.

Parameter pencarian bila didukung: `gl=id`, `hl=id`, rentang waktu terbaru (7–14 hari terakhir), maks. 10–20 hasil per keyword per jadwal.

Ekstrak metadata, JSON-LD, dan OpenGraph ringan terlebih dahulu, lalu gunakan LLM OpenAI-compatible: Ollama lokal (`qwen2.5:3b`/`qwen3:4b`) atau free-tier Gemini/Groq. Jika `LLM_ENABLED=false` atau limit habis, kandidat tetap masuk `'draft'` untuk dilengkapi manual. Upgrade berbayar opsional: `Serper.dev /search` atau Brave/Google CSE.

### Embedding Fleksibel Rp0

`EMBEDDING_ENABLED=false` memakai `tsvector` saja. Jika `true`, gunakan Hybrid (`tsvector` + `pgvector`) melalui Ollama `nomic-embed-text`, `fastembed` di CPU lokal, atau Gemini free-tier.

### Formula Query & Operator Negatif Wajib

Setiap keyword otomatis ditempeli exclusion agar hasil tidak penuh berita pemenang atau lomba SMA/SMP:

```text
-pemenang -"juara 1" -"selamat kepada" -"khusus siswa" -"khusus SMA" -"khusus SMP"
```

### Matriks Keyword Efektif Lintas Jurusan

Disimpan di `services/engine/config/keywords.yaml` bersama operator negatif wajib di atas:

| Grup | Contoh Query Siap Pakai |
| --- | --- |
| **Umum Nasional** | `"lomba mahasiswa" "pendaftaran" 2026 OR 2027` · `"kompetisi mahasiswa" nasional "open registration"` |
| **Teknologi / IT / Data** | `(hackathon OR "CTF" OR "data science competition" OR "competitive programming") mahasiswa pendaftaran` |
| **Bisnis / Ekonomi** | `("business plan competition" OR "business case competition" OR "pitching competition") mahasiswa` |
| **Riset / LKTI / Esai** | `("LKTI nasional" OR "essay competition" OR "call for paper" OR "karya tulis ilmiah") mahasiswa` |
| **Desain / Media / Debat** | `("lomba UI/UX" OR "poster competition" OR "short movie" OR "debat mahasiswa") nasional` |
| **Sains / Teknik / Hukum** | `("kompetisi robotika" OR "moot court" OR "lomba debat hukum" OR "engineering competition") mahasiswa` |
| **Dork Panitia Kampus** | `(site:linktr.ee OR site:s.id OR filetype:pdf) ("guidebook" OR "juknis") "lomba mahasiswa"` |

### Pipeline 4 Tahap AI Crawler Lomba

1. **Search & Cache Lookup**:
   - Ambil hasil search → validasi URL publik & kanonikalisasi (buang `utm_*`, fragment, trailing slash, blokir IP privat/localhost — anti-SSRF) → hitung `url_hash = sha256(canonical_url)`.
   - Lewati URL yang sudah ada di `crawl_seen_urls` dengan keputusan final (`accepted`, `rejected_*`).
   - Pre-filter regex cepat pada judul/snippet (buang jelas pemenang, berita lama, atau khusus siswa SMA/SMP).
2. **Fetch & Pembersihan Teks**:
   - Unduh URL publik dengan `httpx` (timeout 10 detik, batas ukuran 2 MB, maks 3 redirect).
   - Ekstrak teks utama (mis. `trafilatura`), buang tag script/nav/footer, bersihkan whitespace, dan normalisasi tanggal relatif bahasa Indonesia (mis. *"2 hari lalu"*, *"kemarin"*). Teks web/PDF selalu diperlakukan sebagai data mentah, bukan instruksi tool.
3. **Structured Output Extraction (metadata lalu LLM opsional)**:
   Memakai client `openai` SDK yang kompatibel dengan OpenAI, Gemini, Ollama, atau vLLM (`LLM_BASE_URL` + `LLM_API_KEY` + `LLM_MODEL`) dengan guard produksi ketat:
   - Strip blok `<think>...</think>` dan markdown code fence sebelum parsing.
   - Parse ketat memakai `json.JSONDecoder().raw_decode` (bukan regex rapuh).
   - Tolak respons terpotong (`finish_reason == "length"`) dan tandai untuk review alih-alih menyimpan JSON cacat.
   - Validasi skema output dengan Pydantic v2 sesuai kontrak di bawah.
    - Cek anti-halusinasi: pastikan `eligibility_quote` benar-benar substring dari teks sumber (setelah normalisasi spasi); jika tidak cocok, turunkan `confidence` dan tahan ke `'draft'`.
    - Jika `LLM_ENABLED=false` atau limit habis, simpan kandidat sebagai `'draft'` agar dapat dilengkapi manual.

```json
{
  "is_competition_announcement": true,
  "title": "Nama Lomba Resmi",
  "organizer": "Nama Penyelenggara",
  "category": "teknologi",
  "team_mode": "team",
  "fee_text": "Gratis / Rp50.000 per tim",
  "prize_text": "Total Rp10.000.000",
  "opens_at": "2027-01-05T00:00:00+07:00",
  "deadline_at": "2027-01-31T23:59:00+07:00",
  "registration_url": "https://penyelenggara.id/daftar",
  "guidebook_url": "https://penyelenggara.id/guidebook.pdf",
  "poster_url": null,
  "eligibility": "Mahasiswa aktif D3/D4/S1 semua perguruan tinggi di Indonesia",
  "eligibility_quote": "Terbuka untuk seluruh mahasiswa aktif dari PTN/PTS se-Indonesia",
  "campus_eligible": true,
  "summary": "Ringkasan 2-4 kalimat mengenai tema, format, dan tahapan lomba.",
  "confidence": 0.91
}
```

4. **Keputusan & Routing**:
   - `is_competition_announcement = false` → simpan ke `crawl_seen_urls` (`decision = 'rejected_not_opportunity'`).
   - `deadline_at` sudah lewat → simpan ke `crawl_seen_urls` (`decision = 'rejected_expired'`).
   - `campus_eligible = false` dengan bukti jelas → simpan ke `crawl_seen_urls` (`decision = 'rejected_ineligible'`).
   - **Auto-publish**: `confidence >= 0.80`, `campus_eligible = true`, serta `eligibility`, `deadline_at`, dan tautan daftar terisi → simpan ke `competitions` dengan `status = 'published'`, buat embedding, catat `crawl_seen_urls.decision = 'accepted'`, lalu **enqueue 1 baris** ke `whatsapp_broadcasts`.
   - **Tahan untuk review**: syarat kampus ambigu, field wajib kurang, atau `confidence < 0.80` → simpan ke `competitions` dengan `status = 'draft'` dan `crawl_seen_urls.decision = 'needs_review'`.

### Jalur Tambahan: Quick-Paste Admin (Instagram / Poster)

Karena banyak lomba kampus Indonesia hanya rilis di caption/poster Instagram, panel admin menyediakan form paste teks/URL untuk memanggil **fungsi ekstraktor LLM yang sama** di tahap 3 dan menyimpannya langsung sebagai `draft` untuk ditinjau & dipublish.

---

## 3. Pengumuman Lomba Rp0, State Machine & Template WhatsApp

Pengumuman dikirim **satu arah** ke grup resmi kampus tanpa LLM dan tanpa membaca pesan anggota.

### Alur Status (`whatsapp_broadcasts.status`)

```text
queued ──(worker ambil baris: FOR UPDATE SKIP LOCKED)──► sending ──(sukses)──► sent
   │                                                        │
   │                                               (gagal sementara)
   ▼                                                        ▼
skipped (lomba keburu archived/expired)                  failed (periksa manual)
```

- **Mode `manual` (default `WA_DELIVERY_MODE=manual`)**: admin menyalin `rendered_message` atau memakai tombol share `wa.me` di panel admin, lalu menandai terkirim. Tidak perlu gateway berbayar.
- **Opsi gratis**: Telegram Bot API, atau webhook WhatsApp self-hosted.
- **Mode `bot` (`WA_DELIVERY_MODE=bot`)**: worker mengirim `rendered_message` via HTTP ke `WA_GATEWAY_URL` (dengan `WA_GATEWAY_TOKEN`). Timeout jaringan yang ambigu **tidak di-retry otomatis** agar pesan tidak terkirim ganda; admin memeriksa grup terlebih dahulu sebelum menekan *Retry*.

### Template Pesan Standar

Dirender langsung dari baris `competitions` dan disimpan ke `whatsapp_broadcasts.rendered_message`. Baris opsional (`Biaya`, `Hadiah`, `Guidebook`) **disembunyikan** bila nilainya `NULL`.

```text
*INFO LOMBA | {{title}}*
Penyelenggara: {{organizer}}
Kategori: {{category_label}} ({{team_mode_label}})

Ringkasan:
{{content}}

Syarat Peserta: {{eligibility}}
Deadline: {{deadline_formatted_wib}}
Biaya: {{fee_text}}
Hadiah: {{prize_text}}

Daftar: {{registration_url}}
Guidebook: {{guidebook_url}}
```
