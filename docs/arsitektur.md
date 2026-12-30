# Arsitektur CampusGrow-in

## Yang Dikunci (Fixed Contracts)

- Monorepo: `apps/web`, `apps/api`, `services/engine`, `db/migrations`, dan `db/seeds`.
- Dua belas tabel inti (termasuk `academic_master` dan `chat_sessions`) ditambah rencana tabel operasional migrasi `003` (`crawler_schedulers`, `crawl_jobs`, `system_settings`, `llm_usage_logs`) mengikuti [database-schema.md](database-schema.md); kontrak endpoint lengkap mengikuti [backend-contract.md](backend-contract.md) dan [api.md](api.md).
- Lima route utama UI: `/`, `/login` (serta `/register` sebagai layar aktivasi & daftar mitra yang terhubung), `/chat`, `/profile`, dan `/admin`. `/chat` adalah pengalaman utama; `/admin` memuat **lima modul operasional** (tanpa halaman Overview/chart terpisah).
- Dua Approval Gate: HITL #1 untuk kurasi lomba sebelum publikasi/broadcast, HITL #2 untuk konfirmasi perubahan profil/privasi melalui chat dan `agent_pending_actions`.
- Privasi mahasiswa **Private-by-default** (`open_to_discovery = false`, `show_whatsapp_to_public = false`). Guest hanya menerima proyeksi publik sangat terbatas dan tidak memiliki session server.

## Starter / Yang Dibebaskan untuk Tim

Gunakan pendekatan awal yang paling membantu, lalu ganti bila ada alasan yang lebih baik. Playwright dapat menjadi starter untuk eksplorasi crawler; model/framework LLM dan agent orchestration bebas dipilih. Mekanisme embedding dan ranking juga bebas selama konsisten dengan `EMBEDDING_MODEL`/`EMBEDDING_DIM` dan kontrak data. Cara merender hasil serta gateway WhatsApp dapat berkembang sesuai kebutuhan.

## Privasi dan Akses Pencarian

API memeriksa session, role, status akun, dan izin sebelum tool mencari atau memproyeksikan field. Profil mahasiswa dengan `open_to_discovery = false` tidak pernah muncul kepada siapa pun, termasuk admin melalui tool pencarian. Pencarian pembimbing hanya mengembalikan dosen dengan `open_to_supervision = true`.

Guest `/chat` merupakan principal tanpa login, bukan role/tabel akun. Server mengizinkan hanya `search_students`, filter `open_to_discovery=true`, maksimal 5 profil per query. Field guest: nama, prodi, angkatan, ringkasan skill/minat, tautan publik, dan nomor WhatsApp hanya jika `show_whatsapp_to_public=true`. NIM, email kampus, IPK, proyek privat, dosen, serta loker/lomba internal diblokir. Kuota harian **10 pesan/hari** per `IP + guest_id` (reset pukul 00:00 WIB/UTC+7 pada counter in-memory MVP) dan rate limit **3 request/menit** per `IP + guest_id`, dengan counter in-memory ringan; Redis bukan syarat MVP. `guest_id` disimpan di cookie HttpOnly `cg_guest_id` (UUID v4, `SameSite=Lax`, `Path=/`, `Max-Age=2592000`) yang dibuat `apps/api` pada request guest pertama tanpa session login. Guest tidak ditulis ke `chat_sessions`; browser mengirim sliding window maksimal 6 pesan tunggal terakhir (3 pasang user/assistant). Saat guest login di tengah hari, setelah login memakai cookie `cg_session`, limit guest tidak lagi berlaku dan percakapan baru mulai disimpan di `chat_sessions`. Stakeholder terverifikasi tetap lapisan akses kedua, disetujui `admin_cdc`, dengan akses/kuota lebih besar.

| Role | Tool/izin pencarian | Proyeksi ringkas |
| --- | --- | --- |
| `student` | Peluang, skill-gap, dosen terbuka untuk supervisi, mahasiswa opt-in | Peluang yang dapat ditampilkan; hasil dosen hanya yang `open_to_supervision=true`; mahasiswa hanya `open_to_discovery=true`, dengan field profil publik yang diizinkan. |
| `guest` | Hanya `search_students` | Maksimal 5 mahasiswa opt-in; proyeksi publik terbatas, WhatsApp hanya dengan izin eksplisit. |
| `lecturer` | Peluang dan mahasiswa opt-in | Mahasiswa hanya `open_to_discovery=true`; field profil yang diizinkan untuk tujuan riset/proyek/lomba. |
| `stakeholder` | Pencarian kandidat hanya setelah `users.is_active = true` (persetujuan admin) | Hanya mahasiswa `open_to_discovery=true`; skill, pengalaman, tautan/sertifikat dan `whatsapp_contact` sesuai izin. |
| `admin_cdc` | Tool operasional admin; pencarian kandidat tetap menghormati privasi | Data operasional yang diperlukan; profil Private tidak menjadi hasil pencarian. |

## Klaim Akun Akademik

Mahasiswa/dosen memasukkan email kampus, NIM atau NIDN/NIP, dan password baru di tab Daftar/Aktivasi `/login` via `POST /api/v1/auth/claim` dengan body `{ "email", "academic_id", "password" }`. `role` tidak dipercaya dari client dan diambil dari `academic_master.role`. API mencocokkan `academic_id` + `LOWER(campus_email)` ke master data akademik dummy dalam satu transaksi atomik: jika tidak cocok `404 ACADEMIC_RECORD_NOT_FOUND`; jika sudah diklaim `409 ALREADY_CLAIMED`; jika email sudah dipakai `409 EMAIL_ALREADY_USED`; validasi password ≥ 8 karakter → `400 INVALID_PASSWORD`; lalu insert `users` dan tautkan profil akademik read-only, serta set cookie `cg_session`. Tidak ada password default massal. Produksi mengganti adapter validasi dummy dengan SIAKAD/SSO, tanpa mengubah alur UI. `/profile` memisahkan field akademik read-only dari field profil mandiri.

## 4 Pilar Agentic (Ringkas)

| Pilar | Wujud di CampusGrow-in |
| --- | --- |
| **Beyond Text Generation** | Chat memberi hasil terstruktur dari database dan mendukung tindakan produk, bukan hanya teks. |
| **Tool Calling** | Agen menggunakan kemampuan pencarian peluang/talenta, analisis skill-gap, dan usulan perubahan profil. |
| **Task Decomposition** | Permintaan dipecah menjadi langkah seperti memahami tujuan, mencari kandidat, lalu membandingkan kebutuhan dan profil. |
| **Confidence-Gated HITL** | Keyakinan dan kelengkapan data menentukan publikasi otomatis atau peninjauan manusia; perubahan profil juga meminta persetujuan pemilik. |

## Aliran Tingkat Tinggi

```mermaid
flowchart TB
    loker["Platform Loker"] --> crawler_loker["Crawler Loker"]
    lomba["Google Search dan Website Lomba"] --> crawler_lomba["AI Crawler Lomba"]
    profil["Data Profil Mahasiswa dan Dosen"] --> db[("PostgreSQL + pgvector")]
    crawler_loker --> db
    crawler_lomba --> db
    db --> chat["AI Chat"]
    db --> bot["Bot WhatsApp"]
    chat --> mhs["Mahasiswa"]
    chat --> dosen["Dosen"]
    chat --> stakeholder["Stakeholder"]
    bot --> wagrup["Grup Pengumuman Lomba"]
```

Rincian starter crawler dan pengumuman ada di [crawler-dan-wa.md](crawler-dan-wa.md).
