# Spesifikasi Deployment CampusGrow-in

Dokumen ini menjadi acuan deployment MVP yang sederhana, hemat RAM, dan mudah dirawat oleh tim kecil.

## 1. Gambaran Arsitektur

Cukup **2 tempat utama** ditambah API eksternal untuk model AI:

- **Supabase (Managed PostgreSQL + `pgvector` + FTS)** sebagai database utama.
- **1 AWS EC2 (`t3.small`)** untuk seluruh aplikasi dan background job (tanpa Redis, tanpa server RAG/vector DB terpisah).
- **API Eksternal** untuk LLM & Embedding (tidak self-host Ollama di VPS kecil).

```text
User Browser
   │  (HTTPS)
   ▼
Caddy (EC2 t3.small)
   ├─ /*         ──► Next.js (apps/web)
   └─ /api/v1/*  ──► FastAPI (apps/api + logic AI/RAG)
                        ├──► Supabase (Postgres + pgvector + FTS)
                        └──► API LLM & Embedding eksternal

Scheduler Loop (asyncio di FastAPI, poll 60s, FOR UPDATE SKIP LOCKED)
   │  (hanya saat is_enabled = true & jatuh tempo)
   ▼
Subprocess Crawler (Playwright, 1 job sekaligus) ──► Supabase ──► Tutup browser (sleep)
WA Broadcast Worker (cron / worker ringan) ──► Supabase & WA Gateway
```

Kenapa Next.js **tidak** dipisah ke Vercel pada setup ini:
- Satu domain & same-origin `/api/v1/*` (sesuai konfigurasi `apps/web/next.config.ts`).
- Bebas drama CORS dan cookie lintas domain (`credentials: "include"`).
- Satu tempat deploy dan cek log.

---

## 2. Spesifikasi Server (AWS Free Plan \$100 Credit)

| Item | Pilihan | Catatan |
|---|---|---|
| **Provider & Credit** | AWS Free Plan (\$100 credit) | Pasang **AWS Budgets Alert** di \$50 dan \$80. |
| **Region** | `ap-southeast-2` (Sydney) | Aman untuk MVP (latensi ke Indonesia ~80–120 ms). |
| **Instance Utama** | **`t3.small`** (2 vCPU, **2 GB RAM**, x86_64) | Eligible Free Plan & paling hemat kredit. |
| **OS** | Ubuntu 24.04 LTS | x86_64 agar binary Playwright/Chromium mulus. |
| **Storage** | 30–40 GB EBS `gp3` | Cukup untuk image, Chromium, build, dan log. |
| **Swap** | **4 GB (wajib)** | Penyangga saat build atau saat Playwright berjalan. |
| **Database** | **Supabase (Free Tier)** | Menghemat ~400–600 MB RAM di EC2. |
| **File Upload (Sertifikat/CV/Poster)** | **Supabase Storage (Free Tier 1 GB)** | Pengganti AWS S3 di MVP agar tetap 1 ekosistem tanpa IAM/bucket terpisah. |

### Catatan Pemilihan Instance AWS
- `t3.medium` terkunci pada AWS Free Plan.
- **`c7i-flex.large` (2 vCPU, 4 GB RAM)**: opsi upgrade sementara jika saat demo terasa sempit (matikan/stop instance di luar jam demo karena memakan kredit jauh lebih cepat).
- Hindari `t4g.small` (ARM64) jika tidak ingin kendala kompatibilitas binary Playwright/Chromium.
- Hindari `m7i-flex.large` untuk nyala 24/7 agar kredit \$100 tidak cepat habis.
- **Peringatan tagihan:** jika kredit \$100 habis dan EC2 masih aktif, AWS tetap dapat menagih metode pembayaran.
- **Akses SSH (IPv4 & WARP):** pastikan rule Security Group port `22` memakai **IPv4** (`My IP` atau `0.0.0.0/0` — tetap aman karena autentikasi memakai file `.pem`). Bila memakai Cloudflare WARP, AWS kadang membuat rule IPv6 sehingga SSH IPv4 *timeout*. Alternatif tanpa peduli IP: gunakan **EC2 Instance Connect** di browser.
- **Opsi Docker Compose:** jika deploy memakai container, di host Ubuntu cukup **Swap 4 GB + Docker Engine/Compose + Caddy** (Node, Python/`uv`, dan Playwright berjalan di dalam container; database tetap di Supabase).
- **Simpan file `.pem` di `~/.ssh/`** pada Windows (bukan di `C:\Program Files\`), lalu kunci permission-nya dengan `icacls`.

---

## 3. Pembagian Layanan & Estimasi RAM

| Komponen | Lokasi | Estimasi RAM |
|---|---|---|
| OS + Caddy (HTTPS) | EC2 `t3.small` | ~200 MB |
| Frontend (`apps/web` — `next start`) | EC2 `t3.small` | ~250–350 MB |
| Backend (`apps/api` — FastAPI + AI/RAG logic) | EC2 `t3.small` | ~150–250 MB |
| Database + `pgvector` | Supabase | 0 MB di EC2 |
| Crawler Playwright (saat job berjalan saja) | EC2 `t3.small` (subprocess) | +500–800 MB sementara |
| WA Broadcast Worker | EC2 `t3.small` (ringan/cron) | < 50 MB |

- **Total idle:** ~600–800 MB (lega di 2 GB RAM).
- **Total saat crawl:** ~1,2–1,6 GB (aman dengan swap 4 GB).

---

## 4. Desain Scheduler Crawler (Sleep by Default)

Mengadaptasi pola scheduler berbasis database dari `sirkom` (`plan_scheduler.py` + `routes/crawler_schedulers.py`), disederhanakan tanpa Redis Streams:

1. **Kontrol penuh dari `/admin`:** admin dapat membuat, mengubah jadwal/interval, mengaktifkan/menonaktifkan (*pause/sleep*), dan memicu crawl manual.
2. **Loop ringan di FastAPI:** `asyncio` task melakukan polling tabel jadwal di Supabase tiap `60` detik menggunakan `FOR UPDATE SKIP LOCKED` agar aman dari eksekusi ganda.
3. **Sleep by default:** jika jadwal dimatikan atau belum jatuh tempo, Playwright/Chromium **tidak berjalan sama sekali** (0 MB RAM).
4. **Eksekusi terisolasi:** job `pending` dijalankan oleh subprocess crawler **1 job pada satu waktu**, hasil di-upsert ke Supabase, lalu browser langsung ditutup dan kembali sleep.
5. **Rencana tabel tambahan:** `crawl_jobs` (status: `pending`, `running`, `completed`, `failed`, `cancelled`) untuk riwayat dan antrean job dari Admin UI.

---

## 5. Checklist Setup & Deploy

1. **Siapkan Supabase:**
   - Jalankan `db/migrations/001_init_v1.sql`
   - Jalankan `db/migrations/002_add_playwright_adapter.sql`
   - Jalankan `db/seeds/002_seed_default_job_sources.sql` (dan `001_seed_v1_dummy.sql` bila untuk demo)
   - Catat `DATABASE_URL` yang kompatibel dengan `psycopg`.
2. **Siapkan EC2 `t3.small` (Sydney):**
   - Aktifkan **swap 4 GB**.
   - Buka firewall/Security Group hanya untuk port `22` (SSH), `80`, dan `443`.
   - Pasang **Caddy** untuk HTTPS otomatis dan reverse proxy (`/*` → Next.js, `/api/v1/*` → FastAPI).
   - Pasang **AWS Budgets Alert** di \$50 dan \$80.
3. **Konfigurasi `.env` di server (jangan commit):**
   - `DATABASE_URL` (Supabase)
   - `SESSION_SECRET` & `CONFIG_ENCRYPTION_KEY` (kunci Fernet 32-byte untuk mengenkripsi `llm_api_key_encrypted` di `system_settings`; buat 1 kali dengan `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` — **jangan hilang atau diganti** setelah ada API key tersimpan di DB)
   - `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` (fallback default bila belum diset di DB)
   - `EMBEDDING_ENABLED`, `EMBEDDING_BASE_URL`, `EMBEDDING_API_KEY`, `EMBEDDING_MODEL`, `EMBEDDING_DIM`
   - `NEXT_PUBLIC_API_MODE=live` & `INTERNAL_API_URL` (saat `apps/api` sudah lengkap)
   - Pastikan `.env`, `data/`, dan `logs/` tetap ter-ignore oleh Git.
4. **Operasional build:**
   - Hindari menjalankan `npm run build` bersamaan dengan crawler Playwright.
   - Simpan cookie Playwright hanya lokal di server (`data/` atau `.playwright-cookies/`).
