# CampusGrow-in

Layanan informasi peluang dan pengembangan talenta untuk satu perguruan tinggi. CampusGrow-in menyatukan data lowongan kerja, magang, lomba, dan profil kampus untuk **Feed/AI Chat** dan pengumuman satu arah. V1 memakai Skema Alternatif Awal Rp0: FTS PostgreSQL, sumber publik, dan Ollama lokal/free-tier; API berbayar opsional.

> Status repositori: **dokumentasi & struktur awal monorepo**. Kode aplikasi di `apps/` dan `services/` belum di-scaffold.

## Arsitektur Singkat

```mermaid
flowchart TB
    loker["Platform Loker (LinkedIn, Jobstreet, Glints, Kalibrr, Karirhub)"] --> crawler_loker["Crawler Loker"]
    gsearch["Sumber publik, ddg_free, dan Website Lomba"] --> crawler_lomba["AI Crawler Lomba"]
    profil["Data Profil Dummy / Seed (Mahasiswa & Dosen)"] --> db[("PostgreSQL + pgvector")]
    crawler_loker --> db
    crawler_lomba --> db
    db --> chat["AI Chat & Feed/Filter"]
    db --> bot["Bot WhatsApp"]
    chat --> mhs["Mahasiswa"]
    chat --> dosen["Dosen (V2)"]
    chat --> stakeholder["Stakeholder (V2)"]
    bot --> wagrup["Grup Pengumuman Lomba"]
```

## Kenapa Monorepo (Bukan Polyrepo)?

Untuk kombinasi **UI**, **Backend/API**, dan **Python Engine**, repositori ini memakai **monorepo berbasis folder** (tanpa tooling berat seperti Nx/Turborepo):

- **Satu sumber kebenaran database**: `apps/api` dan `services/engine` berbagi schema PostgreSQL + `pgvector` yang sama di `db/migrations/`. Perubahan kolom tidak perlu disinkronkan lintas repo.
- **Perubahan lintas layer atomik**: fitur yang menyentuh UI (`apps/web`) dan API (`apps/api`) masuk dalam satu commit/PR yang sama.
- **Satu setup lokal & `.env`**: cukup satu konfigurasi environment untuk menjalankan seluruh komponen.
- **Backend dan API digabung**: `apps/api` menangani auth, feed SQL, endpoint admin, dan orkestrasi AI Chat dalam satu service agar tidak menambah hop dan boilerplate.

## Struktur Direktori

```text
CampusGrow-in/
├── apps/
│   ├── web/              # Frontend UI (TypeScript / Next.js + React)
│   └── api/              # Backend + API internal (Python 3.12, FastAPI, Pydantic v2, psycopg[binary])
├── services/
│   └── engine/           # Python engine (Python 3.12, uv, httpx, trafilatura, pyyaml, openai SDK, loguru)
│       └── config/
│           └── keywords.yaml  # Matriks keyword lomba & query loker (rencana saat scaffold)
├── db/
│   ├── migrations/       # File migrasi SQL PostgreSQL + pgvector
│   └── seeds/            # Seed data dummy (prodi, akun, mahasiswa, daftar crawl_sources)
├── docs/                 # Dokumentasi produk, arsitektur, schema, UI, struktur, crawler/WA, dan API
│   ├── README.md
│   ├── blueprint.md
│   ├── prd.md
│   ├── arsitektur.md
│   ├── database-schema.md
│   ├── crawler-dan-wa.md
│   ├── api.md
│   ├── ui-dan-halaman.md
│   └── struktur-proyek.md
├── .env.example          # Template variabel environment lokal
└── README.md
```

## Fase Implementasi (V1 vs V2)

| Aspek | V1 (Pilot) | V2 (Lanjutan) |
| --- | --- | --- |
| Pengguna | `student`, `admin_cdc` | Tambah `lecturer` & `stakeholder` eksternal |
| Data profil & akademik | Seed data dummy lokal (`db/seeds/`, belum ada API SIAKAD eksternal) | Impor CSV/Excel atau integrasi SIAKAD resmi bila kampus siap |
| Eksplorasi peluang | Feed/filter SQL langsung + AI Chat read-only | Sama, diperluas dengan pencarian dosen & rekan |
| Loker / magang | Karirhub, RSS, JSON-LD publik; Google Jobs API untuk LinkedIn/Jobstreet penuh opsional | Tambah sumber sesuai kebutuhan CDC |
| Lomba | Agregator publik + `ddg_free` + `crawl_seen_urls` + Quick-Paste; Search API komersial opsional | Ekspansi keyword, jadwal, dan sumber lanjutan |
| Profil & opt-in | 1 profil mahasiswa + 1 toggle `open_to_discovery` | Flag opt-in terpisah, `discovery_summary` bebas-PII, `lecturers`, `audit_events` |
| Pengumuman | WhatsApp `manual`/share link atau Telegram Bot gratis; WA Gateway opsional | Pengiriman terjadwal otomatis bila integrasi grup terverifikasi |

## Setup Lokal

### Prasyarat

- Git
- Docker Desktop (atau PostgreSQL 16 lokal dengan ekstensi `pgvector`)
- Node.js 20+ untuk `apps/web` (TypeScript / Next.js + React)
- Python 3.12 + [`uv`](https://docs.astral.sh/uv/) untuk `apps/api` (FastAPI) dan `services/engine`

V1 dapat berjalan tanpa API key berbayar: gunakan PostgreSQL FTS (`search_tsv`, `EMBEDDING_ENABLED=false`) dan Ollama lokal atau free-tier LLM. `pgvector`, Search API komersial, OpenAI, dan WA Gateway hanya diperlukan bila memilih adapter berbayar/embedding.

### 1. Clone & Siapkan Environment

```bash
git clone https://github.com/git-bjoand/CampusGrow-in.git
cd CampusGrow-in
cp .env.example .env
```

Sesuaikan `DATABASE_URL` dan `SESSION_SECRET` di `.env`. Untuk mode Rp0, set `EMBEDDING_ENABLED=false`, arahkan konfigurasi LLM ke Ollama lokal atau free-tier, dan gunakan sumber publik/`ddg_free` serta Quick-Paste. `LLM_API_KEY` dan `SEARCH_API_KEY` tidak wajib; Google Jobs API dan Search API komersial opsional.

### 2. Jalankan PostgreSQL + pgvector

```bash
docker run -d --name campusgrow-db \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=campusgrow \
  -p 5432:5432 \
  pgvector/pgvector:pg16
```

Setelah container aktif, terapkan rancangan schema dari [docs/database-schema.md](docs/database-schema.md) ke file migrasi pertama di `db/migrations/`, lalu isi data dummy awal di `db/seeds/`.

### 3. Jalankan Layanan

Kode di `apps/web`, `apps/api`, dan `services/engine` belum di-scaffold. Setelah scaffold dibuat, alur lokal yang direncanakan:

```bash
# Python backend & engine (apps/api + services/engine)
uv sync

# Frontend UI (apps/web)
cd apps/web && npm install
```

Perintah `dev` dan runner worker per layanan akan dilengkapi di bagian ini saat kode mulai dibuat.

## Dokumentasi

- [docs/README.md](docs/README.md) — Indeks dokumentasi
- [docs/blueprint.md](docs/blueprint.md) — Misi, pengalaman pengguna, dan roadmap V1/V2
- [docs/prd.md](docs/prd.md) — Role, kebutuhan fungsional (`FR-01` s.d. `FR-10`), dan risiko
- [docs/arsitektur.md](docs/arsitektur.md) — Arsitektur monorepo, aliran data, kontrak akses, dan keamanan
- [docs/database-schema.md](docs/database-schema.md) — Schema SQL 3NF V1, ekstensi V2, seed dummy, dan uji constraint
- [docs/crawler-dan-wa.md](docs/crawler-dan-wa.md) — Platform loker, matriks keyword lomba, skema ekstraksi AI, dan Bot WA
- [docs/api.md](docs/api.md) — Kontrak endpoint API internal `apps/api` (tanpa API eksternal kampus)
- [docs/ui-dan-halaman.md](docs/ui-dan-halaman.md) — Peta UI dan halaman aplikasi
- [docs/struktur-proyek.md](docs/struktur-proyek.md) — Rincian struktur dan tanggung jawab proyek
