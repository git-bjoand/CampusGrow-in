# Rancangan UI, Menu Profil & Admin Panel: CampusGrow-in

Dokumen acuan UI V1 dan batas ekstensi V2. Ini rancangan fungsional tanpa arahan identitas visual; draft tanpa direction. Dial rancangan: ENERGY 1 / RHYTHM 1 / MOTION 1. Utamakan keterbacaan, hirarki berdasarkan tugas, dan tanpa animasi selain state interaksi.

## 1. Prinsip Antarmuka

- Layout berorientasi tugas: filter, data, dan aksi utama terlihat; tidak ada chart dekoratif atau metrik yang tidak menjadi kebutuhan produk.
- Pisahkan **Feed SQL** (`/explore`) dari **AI Chat** (`/chat`). Feed membaca filter dan daftar langsung dari DB, tanpa LLM. Chat menerima bahasa natural dan mengembalikan penjelasan singkat serta `items[]` deterministik yang dibentuk backend dari baris DB, bukan kartu yang dikarang model.
- Browser memanggil `/api/v1/*` secara same-origin. Next.js rewrite meneruskan path ke `INTERNAL_API_URL`; session cookie tetap ditangani server.
- **Dev Account Switcher** hanya tampil saat mode development, untuk berpindah cepat ke akun dummy `student` dan `admin_cdc`. Gunakan alur autentikasi/session yang sama, jangan menerima role dari body atau menyediakan switcher di production.
- **Mode Rp0** adalah jalur normal yang harus tetap berguna: Quick-Paste boleh gagal ekstraksi dengan pesan jelas, tetapi admin masih dapat membuat dan mengedit draft manual saat `LLM_ENABLED=false`. Chat tetap mencari lewat PostgreSQL FTS `search_tsv` (`tsvector`) saat `EMBEDDING_ENABLED=false`; jika LLM mati, tampilkan alasan berbasis template/rule.
- Semua halaman data memiliki state loading, kosong, dan error. Jangan menyamakan hasil kosong dengan kegagalan API.

## 2. Peta Halaman dan Navigasi per Role

| Role/fase | Navigasi dan akses |
| --- | --- |
| Publik | `/login`; tidak ada akses ke feed atau database talenta. Di development, sediakan tombol quick-login akun dummy. Login produksi memakai `POST /api/v1/auth/login`; sesi dapat diperiksa melalui `GET /api/v1/auth/me`. |
| `student`, V1 | `/explore`, `/chat`, `/profile`. Profil akademik read-only, profil mandiri dapat diedit. |
| `admin_cdc`, V1 | `/admin/competitions`, `/admin/jobs`, `/admin/broadcasts`, `/admin/sources`. Semua route admin wajib role check di backend. |
| `lecturer`, V2 | `/explore`, `/chat`, `/profile`; pencarian mahasiswa hanya sesuai opt-in dan proyeksi field V2. |
| `stakeholder`, V2 | `/chat` saja untuk ringkasan talenta anonim. Hanya akun aktif yang disetujui; hasil bebas-PII dan tindak lanjut menggunakan `CDC_CONTACT_INFO`. Tidak ada identitas/kontak mahasiswa pada hasil. |

Menu hanya menampilkan tujuan yang tersedia untuk role dan fase tersebut. Session dan role ditentukan server, bukan pilihan UI.

## 3. Explore dan AI Chat

### `/explore` (Feed SQL)

- Dua tab: **Lomba** dan **Loker & Magang**. Setiap tab memiliki search, filter, sort, dan pagination yang tercermin di URL/query state.
- Lomba mengambil `GET /api/v1/competitions` dengan `q`, `category`, `team_mode`, `sort` (`deadline` atau `latest`), `cursor`, `limit`. Loker mengambil `GET /api/v1/jobs` dengan `q`, `kind` (`job` atau `internship`), `work_mode`, `platform`, `sort` (`latest` atau `expiring`), `cursor`, `limit`.
- Kartu menampilkan hanya field yang tersedia: `title`; `organizer` atau `company`; badge `platform_origin` (misalnya LinkedIn, Jobstreet, Glints, Karirhub, CDC); `category` atau `kind`/`work_mode`; countdown dari `deadline_at` atau `valid_until`; dan `fee_text` untuk lomba. Countdown dihitung dari timestamp, bukan angka statis. Jangan tampilkan field yang tidak ada sebagai fakta.
- Detail lomba `/explore/competitions/[id]` melalui `GET /api/v1/competitions/:id`; detail loker `/explore/jobs/[id]` melalui `GET /api/v1/jobs/:id`. Tampilkan ringkasan dari konten, `eligibility` dan `eligibility_quote` bila tersedia, serta tautan `registration_url`/`application_url`, `source_url`, dan `guidebook_url` bila tersedia. Nilai kosong dilabeli “Tidak dicantumkan”; jangan menyimpulkan kelayakan.
- Feed hanya menampilkan peluang aktif menurut filter server: status terbit, tanggal berlaku, kelayakan kampus, dan deadline. State kosong menjelaskan filter mungkin terlalu sempit serta menyediakan reset filter.

### `/chat` (AI Chat read-only)

- Toggle **Rekomendasi Profil** (`mode: "auto"`) dan **Umum / Semua Bidang** (`mode: "general"`). Pertanyaan eksplisit lintas bidang tetap diutamakan backend.
- Starter prompt chips mengisi composer dengan contoh pertanyaan nyata seperti rekomendasi lomba dan magang; chip mengirim setelah tindakan eksplisit pengguna.
- Riwayat disimpan hanya di browser selama sesi. Kirim maksimal enam pesan terakhir dalam `history[]` ke `POST /api/v1/chat`; tidak ada klaim histori server tersimpan.
- Render `items[]` terstruktur: `type`, `id`, `title`, `subtitle`, `summary`, `reason`, `deadline_at`, `url`, dan `meta` yang tersedia. Tautkan ke sumber asli; jangan mengganti alasan data dengan skor kecocokan buatan.
- Tampilkan indikator retrieval **Hybrid AI** hanya saat embedding aktif; **FTS Kata Kunci** saat `EMBEDDING_ENABLED=false`. Bila `LLM_ENABLED=false`, labeli jawaban berbasis aturan/template secara jujur, bukan sebagai jawaban AI generatif.
- Empty state menyatakan belum ada hasil di database dan tidak mengarang atau melakukan browsing. Sediakan state loading, error, dan aksi coba lagi.

## 4. Menu Profil (`/profile`)

### Mahasiswa (V1, dengan ekstensi V2)

- **Kartu Identitas Akademik, read-only:** `full_name`, `nim`, `study_programs.name`, `faculty`, `education_level`, `semester`, `academic_status`, `email`. Data program berasal dari relasi `study_programs`; UI tidak mengizinkan perubahan identitas akademik.
- **Profil Mandiri, editable:** `interests` dan `skills` sebagai input chip `text[]`; saran cepat minat lintas jurusan hanya mengisi pilihan pengguna, bukan membatasi taksonomi. `experiences` berupa textarea `text` dengan placeholder konkret, misalnya peran, kegiatan/proyek, dan hasil yang dicapai. Tidak ada upload CV atau sertifikat.
- Simpan melalui `PATCH /api/v1/profile`, hanya untuk `interests`, `skills`, `experiences`, dan `open_to_discovery`. Tampilkan validasi, status tersimpan, serta kegagalan simpan.
- **Visibilitas V1:** satu toggle `open_to_discovery`, default `false`, dengan keterangan bahwa opt-in mengizinkan pencarian talent discovery V2 sesuai izin backend. Jangan membuka pencarian talenta pada V1.
- **Ekstensi V2:** tiga toggle `open_to_research`, `open_to_competition`, `open_to_work`; tambahkan kotak pratinjau read-only `discovery_summary` bebas-PII. Jelaskan audiens tiap toggle. Jangan mengekspos summary ke stakeholder kecuali `open_to_work=true` dan pemeriksaan akses server lolos.

### Dosen (V2)

- **Identitas Staf, read-only:** `full_name`, `campus_staff_id` (NIP/NIDN), prodi/fakultas melalui `study_programs`, dan `email` dari akun.
- **Keahlian & Pembimbingan, editable:** `expertise` sebagai chip `text[]`; `experiences` sebagai textarea untuk topik riset aktif dan pengalaman bimbingan lomba; `discovery_summary` internal. Jangan menampilkan ringkasan internal ke stakeholder.
- Toggle `open_to_supervision`, default `false`. Semua pencarian dan proyeksi field tetap dibatasi backend berdasarkan opt-in.

## 5. Admin Panel (`/admin`)

### `/admin/competitions`

- Sediakan panel **Quick-Paste AI Extractor / Tambah Draft Manual**. Masukan URL atau caption Instagram dikirim sebagai `{url}` atau `{raw_text}` ke `POST /api/v1/admin/competitions/extract`; respons ekstraksi tersimpan sebagai `draft`. Bila LLM tidak tersedia, tampilkan kegagalan ekstraksi dan tetap sediakan formulir draft manual yang menyimpan melalui `PATCH /api/v1/admin/competitions/:id` setelah draft dibuat sesuai alur API.
- Tab status persis: `draft`, `published`, `rejected`, `archived` (label UI boleh Draft, Published, Rejected, Archived). Daftar melalui `GET /api/v1/admin/competitions` dengan filter `status`.
- Editor review draft memuat seluruh field `competitions`: `source_url`, `registration_url`, `title`, `organizer`, `category`, `team_mode`, `tags`, `fee_text`, `prize_text`, `content`, `eligibility`, `eligibility_quote`, `campus_eligible`, `ai_confidence`, `discovered_keyword`, `poster_url`, `guidebook_url`, `opens_at`, `deadline_at`, dan `status`. Bedakan field wajib dari opsional; validasi aturan publish, khususnya kelayakan kampus, syarat, tautan, dan deadline.
- `ai_confidence` dan `discovered_keyword` membantu review, bukan jaminan kualitas. Tampilkan `eligibility_quote` berdampingan dengan `eligibility` agar admin dapat memeriksa bukti sumber.
- Aksi: **Publish & Antrekan WA** mengubah status ke `published` melalui `PATCH`; transisi pertama membuat antrean `whatsapp_broadcasts` otomatis bila belum ada. **Simpan Draft** mempertahankan `draft`. **Reject** mengubah status ke `rejected`. Beri konfirmasi sebelum perubahan status dan feedback hasil.

### `/admin/jobs`

- Tabel dari `GET /api/v1/admin/jobs`, filter `status` (`draft`, `published`, `archived`), `platform`, `kind` (`job`, `internship`), dan `q`. Tampilkan `title`, `company`, `platform_origin`, `kind`, `status`, dan `valid_until`.
- Aksi cepat **Archive** atau **Publish** melalui `PATCH /api/v1/admin/jobs/:id`; tampilkan hasil dan error API. Tombol tambah loker mitra manual bersifat opsional dan hanya ditampilkan jika alur penyimpanan manual tersedia.

### `/admin/broadcasts`

- Tab status database: `queued`, `failed`, `sent`, `skipped`; `sending` ditampilkan sebagai status proses bila dikembalikan API.
- Baris menampilkan `delivery_mode` (`manual`/`bot`), `attempt_count`, `last_error`, dan waktu antre. Preview `rendered_message` mempertahankan format WhatsApp.
- **Salin Pesan** menyalin teks; **Share WhatsApp (`wa.me`)** membuka tindakan berbagi dengan pesan ter-encode; **Tandai Terkirim** memanggil `POST /api/v1/admin/broadcasts/:id/mark-sent`; **Retry** hanya untuk `failed`, memanggil `POST /api/v1/admin/broadcasts/:id/retry` dan meminta konfirmasi bahwa admin sudah memeriksa pesan belum terkirim ke grup; **Skip** hanya tersedia bila endpoint/perilaku skip sudah diimplementasikan. Jangan membuat kontrol Skip yang tidak berfungsi.

### `/admin/sources`

- Tabel kesehatan `crawl_sources`: `name`, `target_type` (`job`/`competition`), `adapter_type` (`search_api`, `json_api`, `rss`, `html_scraper`, `manual`), `is_enabled`, `last_run_at`, badge `last_status` (`ok`, `partial_error`, `failed`), dan `last_error`.
- Bedakan sumber Rp0 aktif dan adapter berbayar nonaktif menggunakan label/status teks yang bersumber dari `is_enabled` dan konfigurasi, bukan klaim biaya runtime yang tidak diketahui.

### Ekstensi V2

Tab Pengguna, Approval Stakeholder, dan Audit Log (`audit_events`) baru ditambahkan saat endpoint V2 tersedia. Approval mengaktifkan/nonaktifkan akun stakeholder; jangan mengasumsikan endpoint yang belum menjadi kontrak V1. Audit menampilkan metadata aksi yang diizinkan, bukan profil mentah atau transkrip chat.

## 6. Wireframe Teks

```text
/explore
+--------------------------------------------------+
| CampusGrow-in     Explore | Chat | Profil         |
| [Lomba] [Loker & Magang]                        |
| [Cari peluang................] [Filter] [Urutkan] |
| [Judul] [Penyelenggara] [asal] [kategori/tanggal] |
| [Judul] [Perusahaan]    [asal] [mode/tenggat]     |
|                         [Muat berikutnya]          |
+--------------------------------------------------+

/chat
+--------------------------------------------------+
| CampusGrow-in       Chat                       |
| [Rekomendasi Profil] [Umum / Semua Bidang]       |
| [Prompt contoh] [Prompt contoh]                  |
| Pertanyaan dan jawaban sesi                      |
| Hasil DB: judul, alasan, ringkasan, tautan asli   |
| [Tulis pertanyaan....................] [Kirim]   |
+--------------------------------------------------+

/profile
+--------------------------------------------------+
| Profil                                              |
| Identitas akademik (read-only)                     |
| Nama | NIM | Prodi/fakultas | jenjang | semester   |
| Email | status akademik                            |
| Minat [chip input]  Keahlian [chip input]          |
| Pengalaman [textarea]                              |
| Visibilitas [toggle opt-in]             [Simpan]   |
+--------------------------------------------------+

/admin/competitions
+--------------------------------------------------+
| Admin CDC | Lomba | Loker | Broadcast | Sumber    |
| URL/caption [........................] [Ekstrak]   |
| Draft manual: field lomba dan bukti kelayakan      |
| [Draft] [Published] [Rejected] [Archived]          |
| Daftar draft          | Editor seluruh field       |
|                        | Eligibility + kutipan      |
|                        | [Simpan Draft] [Reject]    |
|                        | [Publish & Antrekan WA]    |
+--------------------------------------------------+
```
