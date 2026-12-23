# Arsitektur Sistem: CampusGrow-in

## 1. Struktur Monorepo (Satu Kampus)

CampusGrow-in memakai satu repositori folder-based (tanpa tooling monorepo berat) dengan 3 komponen aplikasi dan 1 sumber schema/seed database bersama:

| Path | Stack | Peran |
| --- | --- | --- |
| `apps/web` | TypeScript / Next.js + React | UI web: Feed/filter peluang, AI Chat, manajemen profil mandiri, dan panel admin CDC. |
| `apps/api` | Python 3.12, FastAPI, Pydantic v2, `psycopg[binary]` | Backend + API internal (digabung dalam satu service): autentikasi/session dummy, query SQL Feed, endpoint admin/broadcast, dan orkestrasi AI Chat read-only. |
| `services/engine` | Python 3.12, `uv`, `httpx`, `trafilatura`, `pyyaml`, `openai` SDK, `loguru` | Engine background job linear ringan: Crawler Loker, AI Crawler Lomba by Keyword, pembuatan embedding, dan Bot WhatsApp. |
| `db/migrations` | PostgreSQL 16 + `pgvector` | Skrip migrasi SQL sebagai single source of truth untuk `apps/api` dan `services/engine`. |
| `db/seeds` | SQL / seed script | Seed data dummy lokal (`study_programs`, `users`, `students`, `crawl_sources`) — belum ada API SIAKAD eksternal. |

Karena `apps/api` dan `services/engine` sama-sama memakai **Python 3.12 (`uv`)**, keduanya dapat berbagi Pydantic schemas, utilitas URL/teks, dan modul AI extractor secara langsung tanpa HTTP bridge internal maupun Redis Streams/message broker. Kualitas kode memakai `pytest` dan `ruff`.

Konfigurasi nama kampus, alias, zona waktu, kontak CDC, provider Search API, timeout DB, dan mode WhatsApp disimpan di `.env`, sementara daftar keyword lomba & query loker disimpan di `services/engine/config/keywords.yaml`. Tidak diperlukan microservices terpecah, vector database terpisah, atau orkestrator agen.

### Arsitektur Awal Rp0 (Zero-Cost First & Modular Adapters)

V1 dapat berjalan penuh tanpa anggaran API: PostgreSQL `tsvector` sebagai baseline (dengan `pgvector` opsional), crawler sumber publik ditambah `ddg_free`, LLM lokal Ollama atau free-tier API, serta broadcast WhatsApp `manual` atau Telegram Bot gratis. Adapter berbayar seperti Serper, OpenAI, dan WA Gateway disediakan sebagai slot provider tanpa mengubah arsitektur inti.

## 2. Diagram Aliran Data

```mermaid
flowchart LR
    jobs["Platform Loker (LinkedIn, Jobstreet, Glints, Kalibrr, Karirhub)"] --> jobworker["Crawler Loker (Python)"]
    search["Search API (by Keyword) & Website Lomba"] --> compworker["AI Crawler Lomba (Python)"]
    jobworker --> db[("PostgreSQL + pgvector")]
    compworker --> db
    profile["Data Profil Dummy / Seed (Mahasiswa & Dosen)"] --> db

    user["Mahasiswa / Dosen (V2) / Stakeholder (V2)"] <--> ui["apps/web (UI)"]
    ui <--> api["apps/api (Feed SQL + AI Chat)"]
    api --> db

    db --> bot["Bot WhatsApp (Python)"]
    bot --> wa["Grup Pengumuman Lomba"]
```

## 3. Ringkasan `services/engine` (Python)

Rincian penuh (adapter, matriks keyword, skema JSON ekstraksi LLM, dan template pesan) ada di [crawler-dan-wa.md](crawler-dan-wa.md). `services/engine` dirancang sebagai **pipeline HTTP linear ringan** (`httpx` + Search API + `trafilatura` + 1x panggilan LLM), **bukan** headless browser berat (`Playwright`/`CloakBrowser`/`Camoufox`) atau LangGraph multi-node.

1. **Crawler Loker** (V1):
   - Jalur awal Rp0: Karirhub JSON API, JSON-LD `JobPosting` publik, dan RSS/WP-JSON CDC dengan `platform_origin`.
   - Google Jobs Search API untuk cakupan LinkedIn/Jobstreet penuh adalah adapter opsional saat anggaran tersedia.
   - Dedup lewat `(source_id, external_id)`, canonical `source_url`, dan kecocokan lintas portal. Upsert ke `jobs` dengan `status = 'published'`.
2. **AI Crawler Lomba by Keyword** (V1):
   - Cari kandidat via agregator sumber publik dan `ddg_free` dengan matriks keyword lintas jurusan + operator negatif wajib; Search API komersial opsional.
   - Cek `crawl_seen_urls` sebelum fetch agar tidak membakar token LLM pada URL berulang.
   - Ekstrak JSON terstruktur lewat LLM → auto-publish (`status = 'published'`) bila confidence & syarat lengkap, atau tahan ke `'draft'` untuk review admin.
   - Fungsi ekstraktor yang sama dipakai ulang oleh endpoint Quick-Paste Admin.
3. **Pipeline Embedding**:
   - FTS `tsvector` menjadi baseline; embedding memakai `EMBEDDING_MODEL` dan `EMBEDDING_DIM` yang sama hanya bila diaktifkan.
   - Hanya panggil API embedding bila `content_hash` (SHA-256) baru atau berubah.
4. **Bot WhatsApp**:
   - Tidak memakai LLM dan tidak membaca chat grup.
   - Mengelola antrean `whatsapp_broadcasts` (`queued` → `sending` → `sent` / `failed` / `skipped`) dalam mode `manual`; Telegram gratis atau WA Gateway dapat dipasang sebagai adapter.

## 4. Ringkasan `apps/api` (API Internal)

Rincian kontrak endpoint lengkap ada di [api.md](api.md).

- **Feed/Filter SQL**: endpoint terpaginasi langsung ke `jobs` (`status = 'published' AND valid_until > now()`) dan `competitions` (`status = 'published' AND campus_eligible AND (opens_at IS NULL OR opens_at <= now()) AND deadline_at > now()`) tanpa LLM.
- **AI Chat Read-Only** (`POST /api/v1/chat`):
  - Memetakan pertanyaan ke fungsi baca statis (tanpa SQL bebas, browser, atau tool tulis).
  - **V1**: `search_jobs`, `search_competitions`.
  - **V2**: tambah `search_lecturers`, `search_students`.
  - Retrieval memakai PostgreSQL FTS melalui `search_tsv` sebagai baseline Rp0; saat `EMBEDDING_ENABLED=true`, gunakan Hybrid `tsvector` + `pgvector` (exact cosine, tanpa index HNSW di pilot).
  - Backend membangun `items[]` langsung dari baris DB; LLM hanya menafsirkan pertanyaan dan menulis alasan relevansi singkat.

## 5. Kontrak Akses & Proyeksi Field per Role

Backend memeriksa session, `users.is_active`, `role`, dan flag opt-in **sebelum** hasil dikirim ke API response maupun ke LLM.

| Role | Fase | Fungsi Baca | Proyeksi Field Talenta yang Diizinkan |
| --- | --- | --- | --- |
| `student` | V1 | `search_jobs`, `search_competitions` | — (V2 tambah `search_lecturers` & `search_students` untuk `open_to_supervision` / `open_to_competition`). |
| `student` | V2 | + `search_lecturers`, `search_students` | Dosen: `full_name`, `study_program`, `expertise`, `discovery_summary`. Rekan: `full_name`, `study_program`, `education_level`, `semester`, `skills`, `interests`, `experiences` (hanya `open_to_competition = true`). |
| `admin_cdc` | V1 | Akses operasional admin | Kelola draft/status peluang, `whatsapp_broadcasts`, `crawl_sources`, dan (V2) impor resmi, aktivasi `stakeholder`, serta `audit_events`. |
| `lecturer` | V2 | `search_jobs`, `search_competitions`, `search_students` | Mahasiswa (`open_to_research = true` atau `open_to_competition = true`): `full_name`, `nim`, `study_program`, `education_level`, `semester`, `skills`, `interests`, `experiences`. |
| `stakeholder` | V2 | `search_students` | Hanya `is_active = true` dan mahasiswa `open_to_work = true`. **Hanya** `study_program`, `education_level`, `skills`, `interests`, dan `discovery_summary` bebas-PII. **Dilarang**: `user_id`, `full_name`, `nim`, `email`, kontak, tautan personal, nilai, atau CV mentah. Tindak lanjut melalui `CDC_CONTACT_INFO`. |

## 6. Keamanan & Operasional

- Worker hanya mengakses URL publik yang diizinkan; batasi redirect (maks 3), ukuran respons (maks 2 MB), timeout (10s), dan blokir alamat jaringan privat (anti-SSRF).
- Operasi database memakai timeout lokal transaksi melalui `DB_LOCK_TIMEOUT_MS` (default `5000`) dan `DB_STATEMENT_TIMEOUT_MS` (default `30000`) agar lock/query macet tidak menggantung worker atau API.
- Teks dari web/PDF diperlakukan sebagai data mentah, bukan instruksi tool (anti-prompt injection).
- Kegagalan crawler atau bot WhatsApp tidak mengganggu uptime `apps/web` dan `apps/api`.
- Pencarian sensitif dan perubahan izin di V2 dicatat di `audit_events` tanpa menyimpan isi profil mentah atau transkrip chat.
- Histori chat persisten tidak wajib di pilot; periksa izin terbaru setiap kali hasil talenta diminta kembali.

## 7. Potensi Masalah Tech Stack & Mitigasinya

| Risiko teknis | Mitigasi |
| --- | --- |
| Windows Python 3.12 `ProactorEventLoop` berbenturan dengan `psycopg` async dan registrasi `pgvector`. | Utamakan `psycopg_pool.ConnectionPool`; bila async diperlukan, gunakan `WindowsSelectorEventLoopPolicy`. Panggil `pgvector.psycopg.register_vector(conn)` pada hook `configure` pool. |
| Ketergantungan `vector(768)` dan perbedaan atau ketiadaan budget provider embedding. | Fallback ke `search_tsv` native dengan `EMBEDDING_ENABLED=false`; pisahkan `EMBEDDING_BASE_URL`/`EMBEDDING_API_KEY` (fallback ke `LLM_*`) dan kunci `EMBEDDING_DIM=768`. |
| CORS dan cookie `HttpOnly`/`SameSite` lintas port `localhost:3000` ↔ `localhost:8000`. | Gunakan Next.js `rewrites`: `/api/v1/:path*` → `INTERNAL_API_URL/api/v1/:path*`, agar request browser same-origin. |
| Kode Python perlu dipakai bersama `apps/api` dan `services/engine` tanpa `sys.path` hack. | Definisikan root `pyproject.toml` sebagai `uv` workspace dengan `members = ["apps/api", "services/engine"]` dan `campusgrow-engine = { workspace = true }`. |
| `trafilatura` kosong untuk link `.pdf` langsung (`filetype:pdf`) atau halaman minim teks; `ddg_free` juga berisiko kena rate-limit. | Periksa `Content-Type`; gunakan `pypdf` untuk 3–5 halaman awal PDF, fallback OpenGraph/JSON-LD untuk HTML tipis, beri jeda request sopan, dan cache `crawl_seen_urls`. |
| Proses terjadwal bertabrakan tanpa Celery/Redis. | Jalankan CLI idempoten dan lindungi eksekusi dengan PostgreSQL `pg_try_advisory_lock`. |
