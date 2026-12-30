# CampusGrow-in

[![CI](https://github.com/git-bjoand/CampusGrow-in/actions/workflows/ci.yml/badge.svg)](https://github.com/git-bjoand/CampusGrow-in/actions/workflows/ci.yml) [![Contributors](https://img.shields.io/github/contributors/git-bjoand/CampusGrow-in?color=135D4B)](https://github.com/git-bjoand/CampusGrow-in/graphs/contributors) ![Next.js 16](https://img.shields.io/badge/Next.js-16-000000?style=flat-square&logo=next.js) ![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?style=flat-square&logo=fastapi) ![PostgreSQL + pgvector](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?style=flat-square&logo=postgresql) ![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python)

**Menjembatani talenta digital kampus dengan kebutuhan industri, UMKM, dan proyek digital.**

CampusGrow-in adalah ekosistem untuk satu perguruan tinggi yang menghubungkan lomba, loker/magang, pembelajaran berbasis skill-gap, kolaborasi dosen/rekan, proyek stakeholder, dan pengumuman WhatsApp. Rancangan ini disiapkan untuk Tech League 2026 GDGoC IPB, tema “Agentic Era: Human-AI Collaboration in the Digital Economy”. Data prodi, mahasiswa, dan dosen memakai data dummy/sintetis di `db/seeds/`; belum ada integrasi API SIAKAD.

> Status: `apps/web` (Next.js 16 + shadcn/ui) sudah ter-merge bersama `db/`, `apps/api`, dan `services/engine`. `apps/api` memiliki skeleton FastAPI dan `services/engine` memiliki skeleton Python awal yang terhubung sebagai `uv` workspace melalui `pyproject.toml`; implementasi fitur penuh, integrasi, serta kesiapan menjalankan end-to-end masih perlu dibangun dan diverifikasi.

## 1. Header Proyek (Project Header)

CampusGrow-in menolong kampus mempertemukan potensi mahasiswa dengan peluang dan kebutuhan nyata ekonomi digital. Pengguna bekerja lewat chat; agen mencari data, memperlihatkan langkah/tool, dan menyerahkan keputusan penting kepada manusia.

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

*Confidence-Gated HITL Approval berlaku pada jalur `AI Crawler Lomba → Bot WhatsApp` (`/admin`) dan pembaruan profil/privasi melalui `AI Chat` (`/chat`).*

## 2. Fitur Utama (Key Features)

### Empat kriteria Agentic

- **Beyond Text Generation**: agen menyelesaikan tugas pencarian dan rekomendasi dengan data peluang, profil, dan kebutuhan proyek yang tersimpan, bukan hanya membuat paragraf.
- **Tool Calling**: agen memilih tool pencarian DB sesuai kebutuhan dan role. Kartu hasil dibangun dari record DB; perubahan profil memerlukan tool aksi setelah persetujuan.
- **Task Decomposition**: permintaan dipecah menjadi langkah seperti memahami maksud, mencari record, memeriksa kelayakan/privasi, lalu menyusun jawaban. Panel **Langkah Agen** memperlihatkan ringkasan langkah dan tool, bukan chain-of-thought internal.
- **Confidence-Gated HITL**: keputusan lomba/broadcast memakai gate confidence untuk Admin; perubahan profil via chat memakai konfirmasi eksplisit pengguna sebelum menulis.

### Empat role terautentikasi di core MVP, ditambah guest terbatas

- `student`: rekomendasi lomba dan magang/loker dengan kecocokan terbaik di atas dan opsi bidang lain di bawah; hasil tetap tersedia untuk profil kosong. Mendapat analisis skill-gap dan saran belajar/pengalaman, mencari dosen `open_to_supervision = true` serta rekan `open_to_discovery = true`, dan mengubah profil/privasi melalui konfirmasi.
- `lecturer`: mencari peluang untuk dibagikan dan mahasiswa opt-in untuk riset, proyek, atau lomba.
- `stakeholder`: setelah disetujui `admin_cdc`, mencari kandidat proyek yang membuka profil. Hasil dapat memuat skill, pengalaman, portofolio/karya, sertifikat, serta `whatsapp_contact` bila `show_whatsapp_to_public=true`. Profil Private tidak pernah ditampilkan.
- `guest`: tanpa login di `/chat`, hanya memakai `search_students` untuk profil opt-in (`open_to_discovery=true`), maksimal 5 profil per query. Data terbatas pada nama, prodi, angkatan, ringkasan skill/minat, tautan publik, dan WhatsApp bila `show_whatsapp_to_public=true`. Guest tidak mendapat NIM, email kampus, IPK, proyek privat, dosen, atau loker/lomba internal. Kuota harian **10 pesan/hari** per kombinasi `IP + guest_id` (reset pukul 00:00 WIB/UTC+7 pada counter in-memory MVP) dan rate limit **3 request/menit** per `IP + guest_id`. `guest_id` disimpan di cookie HttpOnly `cg_guest_id` (UUID v4, `SameSite=Lax`, `Path=/`, `Max-Age=2592000`) yang dibuat `apps/api` pada request guest pertama tanpa session login.
- `admin_cdc`: mengelola lomba dan approval, Quick-Paste URL/teks, broadcast WhatsApp, sumber crawler, arsip loker salah, dan persetujuan stakeholder.

## 3. Teknologi (Tech Stack)

- **Monorepo `uv` workspace**: root `pyproject.toml` memasukkan `apps/api` dan `services/engine`; `db/migrations/` dan `db/seeds/` menyediakan SQL (`001` & `002`); `apps/web` berisi UI Next.js 16 + shadcn/ui (saat ini default `mock` mode).
- **Database & Storage**: PostgreSQL 16 + `pgvector` (target produksi MVP: **Supabase Free Tier** + Supabase Storage untuk file sertifikat/CV/poster).
- **Engine**: pipeline crawler Python 3.12 di `services/engine/src/campusgrow_engine/crawler/` (adapters, Playwright fetcher, cookie store, extractor + embedding, confidence gate).
- **API**: skeleton FastAPI di `apps/api`, bergantung pada package engine workspace; endpoint penuh sesuai [`docs/backend-contract.md`](docs/backend-contract.md) masih perlu dibangun.
- **Web**: `apps/web` sudah dibangun dengan Next.js 16 + shadcn/ui untuk seluruh route utama; integrasi ke API `live` menunggu selesainya `apps/api`.
- **LLM dan integrasi**: adapter dapat dikonfigurasi lewat `.env` (API eksternal, tidak self-host di VPS kecil).

## 4. Prasyarat Sistem (System Prerequisites)

- Git
- Docker Desktop, atau PostgreSQL 16 dengan ekstensi `pgvector`
- Node.js 20+ untuk rencana `apps/web`
- Python 3.12 dan `uv` untuk workspace `apps/api` serta `services/engine`

## 5. Variabel Lingkungan (Environment Variables)

Salin template [`.env.example`](.env.example) menjadi `.env` dan isi hanya nilai lokal yang diperlukan. Variabel mencakup koneksi database, sesi, konfigurasi LLM/embedding, crawler, dan WhatsApp. Untuk approval manual, gunakan `WA_DELIVERY_MODE=manual` atau `WA_REQUIRE_APPROVAL=true`. Jangan commit `.env` atau kredensial.

## 6. Mulai (Getting Started)

### Clone dan siapkan environment

```bash
git clone https://github.com/git-bjoand/CampusGrow-in.git
cd CampusGrow-in
cp .env.example .env
```

### Jalankan PostgreSQL + pgvector

```bash
docker run -d --name campusgrow-db \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=campusgrow \
  -p 5432:5432 \
  pgvector/pgvector:pg16
```

Atur `DATABASE_URL` di `.env`. File migrasi SQL ada di `db/migrations/` dan seed sintetis di `db/seeds/`; terapkan sesuai urutan setelah menyiapkan PostgreSQL. Referensi skema ada di [docs/database-schema.md](docs/database-schema.md). SQL tersedia, tetapi belum diklaim telah diuji pada database lokal.

### Workspace Python yang tersedia

```bash
# Dari root
uv sync --all-packages
```

Perintah sync memasang dependency workspace, bukan menjalankan platform lengkap. `apps/api` berisi skeleton FastAPI, `services/engine` berisi pipeline crawler awal, dan `apps/web` berisi UI Next.js 16 (mode `mock` secara default). Untuk spesifikasi server MVP (AWS EC2 `t3.small` + Supabase + Caddy), lihat [docs/deployment.md](docs/deployment.md).

## 7. Contoh Penggunaan (Usage Example)

1. **Mahasiswa** masuk atau klaim profil dari `/login` dengan email kampus + NIM + password baru; master akademik dummy harus cocok. Lalu bertanya, “Lomba teknologi yang masih buka apa yang paling cocok, dan opsi bidang lain apa?” Chat menampilkan hasil berurutan, langkah agen, dan kartu dari DB. Pertanyaan “kalau magang data analyst kurangnya apa?” menghasilkan gap serta saran belajar/pengalaman.
2. **Dosen** meminta peluang yang cocok untuk dibagikan, lalu mencari mahasiswa yang memilih `open_to_discovery = true` untuk riset atau lomba.
3. **Guest** mencari talenta di `/chat` dengan batas proyeksi dan kuota; untuk akses lebih lanjut, ajukan akun stakeholder. **Stakeholder** setelah akunnya disetujui admin menjelaskan kebutuhan website. Kandidat yang tampil hanya mahasiswa Public dan field sesuai izin.
4. **Admin CDC** memeriksa lomba dengan confidence sedang, membaca `eligibility_quote`, lalu memilih **Approve & Kirim WA** atau **Reject**. Kandidat confidence tinggi hanya diproses otomatis jika kelayakan kampus dan field wajib lengkap; mode manual dapat memaksa review.

## 8. Kredensial Demo (Demo Credentials)

Seed demo sintetis ada di [`db/seeds/001_seed_v1_dummy.sql`](db/seeds/001_seed_v1_dummy.sql). Password hash di sana adalah placeholder lokal (`DUMMY_LOCAL_ONLY_REPLACE_BEFORE_USE`), bukan password login yang dapat dipakai dan bukan kredensial produksi.

| Role | Email seed | Password seed | Catatan |
| --- | --- | --- | --- |
| `student` | `student01@campusgrow.local` hingga `student06@campusgrow.local` | Placeholder lokal di file seed | Akun mahasiswa sintetis; sebagian profil Private. |
| `lecturer` | `dosen.ai@campusgrow.local` (juga `dosen.bisnis@campusgrow.local`) | Placeholder lokal di file seed | Akun dosen sintetis. |
| `stakeholder` aktif | `partner.aktif@demo.local` | Placeholder lokal di file seed | `users.is_active=true`. |
| `stakeholder` pending | `partner.pending@demo.local` | Placeholder lokal di file seed | `users.is_active=false`, perlu persetujuan admin. |
| `admin_cdc` | `admin@campusgrow.local` | Placeholder lokal di file seed | Akun admin sintetis. |

## 9. Tim Pengembang

| Anggota | Fokus tanggung jawab |
| --- | --- |
| **Bagastio Putra Joandri** | Project Manager: arsitektur, Agentic AI `/chat`, kontrak API, dan integrasi. |
| **Rayhan Ramadhan** | Crawler & Engine: `services/engine`, crawler loker/lomba, ekstraksi, dan pengumuman WhatsApp. |
| **Zackri Kurnia Amri** | Fullstack Developer: operasional/CRUD `apps/api`, auth/session, integrasi `apps/web`, dan database. |
| **Amelia Amanatul Islam** | UI/UX Designer & Frontend: desain serta komponen `apps/web` untuk 5 route utama tanpa bloat. |

### Kontributor

[![Contributors](https://contrib.rocks/image?repo=git-bjoand/CampusGrow-in)](https://github.com/git-bjoand/CampusGrow-in/graphs/contributors)

[Grafik Kontributor](https://github.com/git-bjoand/CampusGrow-in/graphs/contributors) · [Aktivitas Commit](https://github.com/git-bjoand/CampusGrow-in/graphs/commit-activity)

## 10. Lisensi & Apresiasi (License & Acknowledgments)

**Lisensi: MIT (placeholder).** Tambahkan file lisensi resmi sebelum distribusi; status lisensi belum ditetapkan melalui file LICENSE.

Pengembangan dokumentasi dan rancangan ini menggunakan bantuan AI. Hasilnya perlu ditinjau dan diverifikasi oleh tim; bantuan AI tidak menggantikan keputusan, pengujian, maupun tanggung jawab manusia.

## Struktur Monorepo

```text
CampusGrow-in/
├── apps/
│   ├── web/                 # UI Next.js 16 + shadcn/ui (default mock mode)
│   └── api/                 # Skeleton awal FastAPI, fitur penuh belum dibangun
├── services/
│   └── engine/              # Pipeline crawler Python 3.12 + Playwright + tests
├── db/
│   ├── migrations/          # Migrasi PostgreSQL + pgvector (001 & 002)
│   └── seeds/               # Data dummy & default job sources (001 & 002)
├── docs/
│   ├── README.md
│   ├── blueprint.md
│   ├── prd.md
│   ├── arsitektur.md
│   ├── database-schema.md
│   ├── crawler-dan-wa.md
│   ├── api.md
│   ├── backend-contract.md
│   ├── ui-dan-halaman.md
│   ├── struktur-proyek.md
│   └── deployment.md
├── .env.example
├── pyproject.toml           # Root uv workspace (apps/api, services/engine)
└── README.md
```

## Dokumentasi

| Dokumen | Cakupan |
| --- | --- |
| [Indeks dokumentasi](docs/README.md) | Urutan bacaan dan ringkasan dokumen. |
| [Blueprint produk](docs/blueprint.md) | Masalah, permukaan produk, perjalanan role, HITL, roadmap. |
| [PRD](docs/prd.md) | FR-01 sampai FR-11, kriteria demo, dan out-of-scope. |
| [Arsitektur](docs/arsitektur.md) | Komponen, aliran data, role, dan batas akses. |
| [Database schema](docs/database-schema.md) | Tabel, constraint, field, dan seed sintetis. |
| [Crawler dan WhatsApp](docs/crawler-dan-wa.md) | Sumber, ekstraksi, confidence, dan state broadcast. |
| [API](docs/api.md) | Kontrak API internal dan batas integrasi kampus. |
| [Backend contract](docs/backend-contract.md) | Kontrak serah-terima lengkap `apps/api` ↔ `services/engine` ↔ `apps/web`. |
| [UI dan halaman](docs/ui-dan-halaman.md) | Rancangan halaman serta alur antarmuka. |
| [Struktur proyek](docs/struktur-proyek.md) | Tanggung jawab folder dan komponen. |
| [Deployment](docs/deployment.md) | Spek MVP AWS EC2 `t3.small`, Supabase, Caddy, dan scheduler *sleep-by-default*. |
