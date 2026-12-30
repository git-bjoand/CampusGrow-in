# Kontrak Backend `apps/api` & Integrasi `services/engine`

Dokumen ini adalah acuan serah-terima tunggal bagi pengembang backend `apps/api` (FastAPI) agar selaras dengan:
- Skema PostgreSQL + pgvector: [`db/migrations/001_init_v1.sql`](../db/migrations/001_init_v1.sql) dan [`db/migrations/002_add_playwright_adapter.sql`](../db/migrations/002_add_playwright_adapter.sql)
- Engine crawler & extractor: `services/engine/src/campusgrow_engine/`
- Frontend Next.js: `apps/web/src/lib/api/`
- Spesifikasi awal: [`docs/api.md`](api.md)

> **Source of Truth:** Bila ada perbedaan nama field antara `apps/web/src/lib/api/types.ts` (mock awal) dan database/`docs/api.md`, **gunakan nama kanonis database/`docs/api.md`** pada dokumen ini (`academic_id`, `profile_items`, `whatsapp_contact`, `show_whatsapp_to_public`, `full_name`). Frontend akan menyesuaikan ke kontrak ini saat `NEXT_PUBLIC_API_MODE=live`.

---

## 1. Konvensi Umum

- **Base URL**: `/api/v1` (di-proxy otomatis oleh `apps/web/next.config.ts` ke `INTERNAL_API_URL`, default `http://127.0.0.1:8000`).
- **Format**: JSON UTF-8, timestamp ISO-8601 UTC (`Z` atau offset eksplisit).
- **Cookie Sesi & Guest**:
  - `cg_session`: cookie `HttpOnly`, `SameSite=Lax`, `Path=/`, `Secure` di production; menyimpan session token yang ditandatangani `SESSION_SECRET`. Server selalu menentukan `user_id` dan `role` dari cookie + tabel `users` (jangan percaya role dari body request).
  - `cg_guest_id`: cookie `HttpOnly`, `SameSite=Lax`, `Path=/`, `Max-Age=2592000` (UUID v4). Dibuat backend pada request guest pertama di `/api/v1/chat` jika tidak ada `cg_session` maupun `cg_guest_id`.
- **Format Error Standar**:
  ```json
  {
    "error": {
      "code": "FORBIDDEN",
      "message": "Akses ditolak."
    }
  }
  ```
- **HTTP Status Standar**: `200`, `201`, `400`, `401`, `403`, `404`, `409`, `429`, `502`.

---

## 2. Role & Batas Privasi

| Role | Deskripsi | Akses Pencarian & Proyeksi |
| --- | --- | --- |
| `guest` | Tanpa login di `/chat` | Hanya tool `search_students` (`open_to_discovery = true`), maks **5 profil/query**. Field keluar: `id`, `full_name`, `study_program`, `cohort_year`, `skills`, `interests`, `public_links`, dan `whatsapp_contact` **hanya jika `show_whatsapp_to_public = true`**. **Dilarang**: `nim`, `email`, IPK, `profile_items` privat, `lecturers`, `jobs`, `competitions`, dan tidak boleh menulis `chat_sessions`. Kuota in-memory MVP: **10 pesan/hari** (reset 00:00 WIB) & **3 req/menit** per `IP + guest_id` (`429 RATE_LIMITED` / `QUOTA_EXCEEDED`). |
| `student` | Mahasiswa terverifikasi | `search_competitions`, `search_jobs`, `analyze_skill_gap`, `search_lecturers` (`open_to_supervision = true`), `search_students` (`open_to_discovery = true`), `propose_profile_update` (HITL #2). |
| `lecturer` | Dosen terverifikasi | `search_competitions`, `search_jobs`, `search_students` (`open_to_discovery = true`), `propose_profile_update` (HITL #2). |
| `stakeholder` | Mitra eksternal (`users.is_active = true`) | `search_students` (`open_to_discovery = true`) beserta `skills`, `interests`, `profile_items`, dan `whatsapp_contact` bila `show_whatsapp_to_public = true`. Akun `is_active = false` ditolak `403 ACCOUNT_PENDING_APPROVAL` saat login/akses fitur. |
| `admin_cdc` | Pengelola kampus | Seluruh endpoint `/api/v1/admin/*`, approval lomba, arsip loker, broadcast WA, manajemen `crawl_sources`, dan persetujuan stakeholder. |

---

## 3. Kontrak Endpoint Lengkap

### 3.1 Health & Autentikasi

| Method | Path | Akses | Request Body | Response Sukses |
| --- | --- | --- | --- | --- |
| `GET` | `/api/v1/health` | Publik | - | `200 { "status": "ok", "service": "campusgrow-api", "db": "ok" }` |
| `POST` | `/api/v1/auth/login` | Publik | `{ "email": "string", "password": "string" }` | `200 { "user": UserSummary }` + set cookie `cg_session`. `401 INVALID_CREDENTIALS`, `403 ACCOUNT_INACTIVE`. |
| `POST` | `/api/v1/auth/claim` | Publik | `{ "email": "string", "academic_id": "string", "password": "string" }` | `201 { "user": UserSummary }` + set cookie `cg_session`. Transaksi atomik cocokkan `academic_id` + `LOWER(campus_email)` ke `academic_master`, ambil `role` dari `academic_master.role`. Error: `404 ACADEMIC_RECORD_NOT_FOUND`, `409 ALREADY_CLAIMED`, `409 EMAIL_ALREADY_USED`, `400 INVALID_PASSWORD` (< 8 char). |
| `POST` | `/api/v1/auth/register-stakeholder` | Publik | `{ "organization_name": "string", "email": "string", "password": "string", "pic_name": "string?", "notes": "string?" }` | `201 { "user": UserSummary, "message": "Menunggu persetujuan admin CDC." }` dengan `role='stakeholder'` dan `is_active=false`. Error: `409 EMAIL_ALREADY_USED`, `400 INVALID_PASSWORD`. |
| `POST` | `/api/v1/auth/logout` | Login | - | `200 { "ok": true }` + hapus cookie `cg_session`. |
| `GET` | `/api/v1/auth/me` | Login | - | `200 { "user": UserSummary }`. |

**Bentuk kanonis `UserSummary`:**
```json
{
  "id": "uuid",
  "email": "student01@campusgrow.local",
  "role": "student",
  "full_name": "Nama Mahasiswa",
  "is_active": true
}
```
*(Frontend dapat menurunkan `initials` dan `display_name` dari `full_name`.)*

---

### 3.2 Profil & Persetujuan Agen (HITL #2)

| Method | Path | Akses | Request Body | Response Sukses |
| --- | --- | --- | --- | --- |
| `GET` | `/api/v1/profile` | `student`, `lecturer`, `stakeholder` | - | `200 { "role": "...", "profile": { ... } }` sesuai tabel role. |
| `PATCH` | `/api/v1/profile` | `student`, `lecturer` | Field mandiri saja (field akademik seperti `nim`, `campus_staff_id`, `study_program_id`, `semester`, `academic_status` wajib ditolak `400 READONLY_FIELD` atau diabaikan eksplisit). | `200 { "role": "...", "profile": { ... } }`. |
| `POST` | `/api/v1/profile/attachments` | `student`, `lecturer` | `multipart/form-data` berisi `file` (PDF/PNG/JPG, maks 5 MB). | `201 { "attachment_url": "https://...", "attachment_label": "sertifikat.pdf" }`. File diunggah ke **Supabase Storage** (bucket privat/publik sesuai konfigurasi; tanpa AWS S3 di MVP). Input URL manual di `profile_items` tetap didukung. |
| `POST` | `/api/v1/agent-actions/:id/approve` | Pemilik `user_id` | - | `200 { "action": PendingAction, "profile": { ... } }`. Terapkan `proposed_payload` ke profil secara atomik, set `status='approved'`, `resolved_at=now()`. |
| `POST` | `/api/v1/agent-actions/:id/reject` | Pemilik `user_id` | - | `200 { "action": PendingAction }`. Set `status='rejected'`, `resolved_at=now()`. Profil tidak berubah. |

**Field yang boleh diubah di `PATCH /api/v1/profile`:**
- `student`: `interests` (`string[]`), `skills` (`string[]`), `profile_items` (`ProfileItem[]`), `whatsapp_contact` (`string | null`), `show_whatsapp_to_public` (`boolean`), `open_to_discovery` (`boolean`).
- `lecturer`: `expertise` (`string[]`), `profile_items` (`ProfileItem[]`), `whatsapp_contact` (`string | null`), `show_whatsapp_to_public` (`boolean`), `open_to_supervision` (`boolean`).

**Bentuk `ProfileItem` (`students.profile_items` / `lecturers.profile_items`):**
```json
{
  "id": "uuid",
  "type": "experience | project | achievement | publication",
  "title": "string",
  "organization": "string",
  "period": "string",
  "description": "string",
  "project_url": "string | null",
  "attachment_url": "string | null",
  "attachment_label": "string | null"
}
```

**Enhancement Opsional (Post-MVP) — Import Proyek dari GitHub (`GET /api/v1/profile/github-repos?username=...`):**
- Memanggil GitHub Public REST API (`GET https://api.github.com/users/{username}/repos?type=owner&sort=pushed&per_page=15`, filter `fork=false`, tanpa OAuth, `GITHUB_TOKEN` opsional untuk menaikkan rate limit).
- Tanpa perubahan skema database: hasil repo dipetakan langsung ke format `profile_items` (`type: "project"`, `title: name`, `organization: "GitHub (@login)"`, `period`, `description` berisi ringkasan + `language` + `topics`, `project_url: html_url`) dan bonus `suggested_skills` dari `language`/`topics`.
- User wajib memilih manual 1–5 repo terbaik (tidak boleh *auto-dump* semua repo ke profil). Form manual + upload PDF/gambar tetap menjadi jalur utama bagi semua jurusan.

---

### 3.3 Detail Peluang & Chat Agentic

| Method | Path | Akses | Request / Query | Response Sukses |
| --- | --- | --- | --- | --- |
| `GET` | `/api/v1/jobs/:id` | Login | - | `200 JobDetail` (hanya `status='published'`, atau semua status untuk `admin_cdc`). |
| `GET` | `/api/v1/competitions/:id` | Login | - | `200 CompetitionDetail` (termasuk `eligibility`, `eligibility_quote`, `guidebook_url`, `registration_url`, `poster_url`). |
| `POST` | `/api/v1/chat` | Publik (`guest`) atau Login | `{ "message": "string", "session_id"?: "uuid", "history"?: [{ "role": "user\|assistant", "content": "string" }] }` (`history` untuk guest maks 6 item; `session_id` untuk user login agar lanjut di `chat_sessions`). | `200 ChatResponse` (menyertakan `session_id` untuk user login; `null` untuk guest). |
| `GET` | `/api/v1/chat/sessions` | Login | - | `200 { "items": [{ "id", "title", "updated_at", "created_at" }] }` milik `user_id` saat ini, urut `updated_at DESC`. |
| `GET` | `/api/v1/chat/sessions/:id` | Pemilik `user_id` | - | `200 { "id", "title", "messages": [...], "updated_at" }`. `404` bila bukan milik user. |
| `DELETE` | `/api/v1/chat/sessions/:id` | Pemilik `user_id` | - | `200 { "ok": true }`. Menghapus riwayat sesi milik user. |

**Bentuk `ChatResponse`:**
```json
{
  "answer": "string",
  "steps": [
    { "step": 1, "tool": "search_competitions", "summary": "Mencari lomba aktif sesuai minat." }
  ],
  "items": [
    {
      "type": "competition",
      "id": "uuid",
      "title": "string",
      "organizer": "string | null",
      "summary": "string",
      "deadline_at": "2027-01-30T16:59:00Z",
      "registration_url": "https://..."
    }
  ],
  "learning_recommendations": [
    { "skill": "SQL", "reason": "...", "suggestion": "..." }
  ],
  "pending_action": null
}
```

---

### 3.4 Administrasi CDC (`role = 'admin_cdc'`)

| Method | Path | Request / Query | Response Sukses |
| --- | --- | --- | --- |
| `GET` | `/api/v1/admin/competitions` | `?status=draft\|published\|rejected\|archived&q=...` | `200 { "items": CompetitionAdminRecord[] }` |
| `POST` | `/api/v1/admin/competitions/extract` | `{ "input": "URL atau teks/caption IG" }` | `201 { "id": "uuid", "source_url": "...", "status": "draft", "extraction": { ... } }` (memanggil `campusgrow_engine.crawler.pipeline.extract_competition_from_input`). |
| `PATCH` | `/api/v1/admin/competitions/:id` | `{ "status"?: "draft\|published\|rejected\|archived", "title"?: "...", "organizer"?: "...", "eligibility"?: "...", "eligibility_quote"?: "...", "campus_eligible"?: bool, "deadline_at"?: "ISO-8601", "registration_url"?: "...", "guidebook_url"?: "..." }` | `200 { "item": CompetitionAdminRecord, "broadcast_queued": bool }`. Saat transisi ke `published`, wajib lolos CHECK constraint SQL dan antrekan `whatsapp_broadcasts` (hormati `WA_REQUIRE_APPROVAL`). |
| `GET` | `/api/v1/admin/jobs` | `?status=draft\|published\|archived&platform=...&kind=job\|internship&q=...` | `200 { "items": JobAdminRecord[] }` |
| `PATCH` | `/api/v1/admin/jobs/:id` | `{ "status": "draft\|published\|archived" }` | `200 { "item": JobAdminRecord }` |
| `POST` | `/api/v1/admin/crawler/run` | `{ "target": "all\|job\|competition", "source": "string \| null", "limit": 10, "keywords": ["string"]? }` | `200 CrawlRunSummary` (trigger sinkron/alias cepat ke `run_crawler`). Jika lock sibuk (`crawler_lock_busy`), kembalikan `409 CRAWLER_BUSY`. |
| `GET` | `/api/v1/admin/sources` | - | `200 { "items": CrawlSourceAdminRecord[] }` *(hanya boolean `cookie_configured`, **jangan pernah** kirim isi cookie).* |
| `PATCH` | `/api/v1/admin/sources/:id` | `{ "is_enabled"?: bool, "base_url"?: "string" }` | `200 { "item": CrawlSourceAdminRecord }`. Mengaktifkan/menonaktifkan sumber (termasuk `linkedin`, `jobstreet`, `wellfound`, `remotive`, `ddg-lomba-free`). |
| `GET` | `/api/v1/admin/crawler/schedulers` | - | `200 { "items": CrawlerSchedulerRecord[] }`. Daftar jadwal otomatis (*sleep-by-default*, `is_enabled`, `interval_minutes`, `next_run_at`, `last_run_at`). |
| `POST` | `/api/v1/admin/crawler/schedulers` | `{ "name", "target_type": "job\|competition", "source_slug"?: "string", "keywords"?: string[], "limit_per_source"?: int, "interval_minutes": int, "is_enabled": bool }` | `201 { "item": CrawlerSchedulerRecord }`. |
| `PUT` | `/api/v1/admin/crawler/schedulers/:id` | Sama seperti `POST` | `200 { "item": CrawlerSchedulerRecord }`. Digunakan termasuk untuk toggle aktif ↔ sleep (`is_enabled`). |
| `DELETE` | `/api/v1/admin/crawler/schedulers/:id` | - | `200 { "ok": true }`. |
| `GET` | `/api/v1/admin/crawler/jobs` | `?status=pending\|running\|completed\|failed\|cancelled&target_type=job\|competition` | `200 { "items": CrawlJobRecord[] }`. Antrean & riwayat job crawler (termasuk `progress_done`, `progress_total`, `summary_json`, `error`). |
| `GET` | `/api/v1/admin/crawler/jobs/:id` | - | `200 { "item": CrawlJobRecord }`. |
| `POST` | `/api/v1/admin/crawler/jobs` | `{ "name"?: "string", "target_type": "job\|competition", "source_slug"?: "string", "keywords"?: string[], "limit_per_source"?: int }` | `201 { "item": CrawlJobRecord }` (`status='pending'`, segera diambil subprocess worker 1 job sekaligus). |
| `POST` | `/api/v1/admin/crawler/jobs/:id/cancel` | - | `200 { "item": CrawlJobRecord }`. Jika `pending` langsung `cancelled`; jika `running` set `cancel_requested=true` agar subprocess menutup Playwright & berhenti bersih. |
| `POST` | `/api/v1/admin/crawler/jobs/:id/rerun` | - | `201 { "item": CrawlJobRecord }`. Membuat job `pending` baru dengan parameter sama seperti job `:id`. |
| `GET` | `/api/v1/admin/crawler/seen-urls` | `?decision=all\|needs_review\|rejected&q=...&limit=50` | `200 { "items": CrawlSeenUrlRecord[] }` untuk panel Log Audit di tab `Job Crawler & Log`. |

**Catatan Audit Error Crawler (3 Lapis, tanpa tabel tambahan):**
1. **Per-job (`crawl_jobs`):** `summary_json.failed_items` berisi daftar `[{ "source", "url", "stage": "discover|fetch|extract", "reason" }]`, `summary_json.errors` menyimpan pesan error mentah, dan `crawl_jobs.error_message` langsung menandai bila terjadi kegagalan parsial (meski `status = "completed"`).
2. **Per-URL (`crawl_seen_urls`):** melalui `GET /api/v1/admin/crawler/seen-urls?decision=fetch_failed|rejected|needs_review` — mencatat `canonical_url`, `decision`, `rejection_reason`, dan `checked_at`.
3. **Per-source (`crawl_sources`):** melalui `GET /api/v1/admin/sources` — menampilkan `last_status` (`ok | partial_error | failed`) dan `last_error`.
| `GET` | `/api/v1/admin/broadcasts` | `?status=queued\|sending\|sent\|failed\|skipped` | `200 { "items": BroadcastRecord[] }` |
| `POST` | `/api/v1/admin/broadcasts/:id/mark-sent` | - | `200 { "item": BroadcastRecord }` (`status='sent'`, `sent_at=now()`, `sent_by=admin.id`). |
| `POST` | `/api/v1/admin/broadcasts/:id/retry` | - | `200 { "item": BroadcastRecord }` (kembalikan `failed` → `queued` setelah cek duplikasi). |
| `GET` | `/api/v1/admin/stakeholders` | `?is_active=true\|false` | `200 { "items": StakeholderAdminRecord[] }` |
| `PATCH` | `/api/v1/admin/stakeholders/:id` | `{ "is_active": bool }` | `200 { "item": StakeholderAdminRecord }` (approve atau nonaktifkan). |
| `DELETE` | `/api/v1/admin/stakeholders/:id` | - | `200 { "ok": true }`. Menolak & menghapus akun stakeholder yang masih pending (`is_active=false`). |
| `GET` | `/api/v1/admin/settings` | - | `200 SystemSettingsResponse` (`llm_base_url`, `llm_model`, `llm_api_key_configured`, `llm_api_key_hint`, `llm_timeout_seconds`, `auto_publish_threshold`, `wa_require_approval`, `wa_delivery_mode`, `crawler_max_items_per_run`, `source: "db \| env"`). **Dilarang** mengembalikan API key asli. |
| `PUT` | `/api/v1/admin/settings` | Partial/full field `SystemSettings` (+ opsional `llm_api_key` plain baru untuk diganti) | `200 SystemSettingsResponse`. Enkripsi `llm_api_key` dengan `Fernet(CONFIG_ENCRYPTION_KEY)` lalu simpan ke `system_settings` (jangan pernah menulis file `.env`). |
| `POST` | `/api/v1/admin/settings/reset` | - | `200 SystemSettingsResponse`. Hapus override DB agar kembali ke nilai default `.env`. |
| `POST` | `/api/v1/admin/settings/llm/test` | - | `200 { "ok": true, "latency_ms": 240, "model": "..." }` (atau error `401`/`429`/`502`). |
| `GET` | `/api/v1/admin/usage/llm` | `?days=30` | `200 { "today_tokens": int, "month_tokens": int, "by_feature": [...], "last_error": { "status", "message", "at" } \| null }` dari `llm_usage_logs`. Catatan: memantau pemakaian dari sisi aplikasi, bukan sisa saldo asli provider. |

**Bentuk `CrawlSourceAdminRecord`:**
```json
{
  "id": 9,
  "slug": "linkedin",
  "name": "LinkedIn Jobs",
  "target_type": "job",
  "adapter_type": "playwright",
  "base_url": "https://www.linkedin.com/jobs/search/?keywords=internship%20OR%20magang&location=Indonesia",
  "is_enabled": true,
  "auth_required": true,
  "cookie_configured": true,
  "last_run_at": "2026-12-29T16:30:00Z",
  "last_status": "ok",
  "last_error": null
}
```

---

## 4. Kontrak Integrasi `apps/api` ↔ `services/engine`

`apps/api` sudah bergantung pada package workspace `campusgrow-engine` (`pyproject.toml`), sehingga pemanggilan dilakukan langsung tanpa message broker:

1. **Trigger Crawler Manual (`POST /api/v1/admin/crawler/run`)**:
   ```python
   from campusgrow_engine.crawler.pipeline import run_crawler

   summary = run_crawler(
       target_type=None if payload.target == "all" else payload.target,
       source_slug=payload.source,
       limit_per_source=payload.limit,
       keywords_override=payload.keywords,
   )
   # Return summary.model_dump()
   ```
   - Dilindungi PostgreSQL advisory lock key **`20260401`**. Bila run lain sedang berjalan, `summary.errors` berisi `"crawler_lock_busy"`.

2. **Quick-Paste Ekstraksi Lomba (`POST /api/v1/admin/competitions/extract`)**:
   ```python
   from campusgrow_engine.crawler.pipeline import extract_competition_from_input

   result = extract_competition_from_input(payload.input, save_to_db=True)
   # Return {"id": str, "source_url": str, "status": "draft", "extraction": dict}
   ```
   - Selalu menyimpan hasil sebagai `status = 'draft'` (`needs_review`) agar melewati Approval Gate `/admin`.

3. **Cek Status Cookie Read-Only (`GET /api/v1/admin/sources`)**:
   ```python
   from campusgrow_engine.config import settings

   cookie_path = settings.storage_state_path_for(source.slug)
   auth_required = source.adapter_type == "playwright"
   cookie_configured = bool(cookie_path and cookie_path.is_file())
   ```
   - **Larangan keamanan:** Jangan pernah membaca dan mengembalikan isi file cookie lewat HTTP endpoint.

---

## 5. Catatan Penyesuaian untuk `apps/web/src/lib/api/types.ts`

Saat mengintegrasikan `NEXT_PUBLIC_API_MODE=live`, sesuaikan poin-poin ini di frontend agar cocok 100% dengan backend kanonis:
1. `RegisterCampusPayload.campus_id` → kirim sebagai `academic_id`, dan ubah validasi password di `apps/web/src/app/register/page.tsx` dari `< 6` menjadi **`< 8` karakter** agar selaras dengan backend.
2. `AuthUser.display_name` / `initials` → turunkan di sisi UI dari `user.full_name`.
3. Profil `student` / `lecturer` → gunakan `profile_items`, `whatsapp_contact`, dan `show_whatsapp_to_public`.
4. `CrawlSourceRecord` → tambah `auth_required?: boolean`, `cookie_configured?: boolean`, serta `'playwright'` di union `adapter_type`, lalu tampilkan daftar portal + toggle jadwal *sleep-by-default* di `admin-crawler-tab.tsx`.
5. `admin-settings-tab.tsx` → sambungkan ke `GET/PUT /api/v1/admin/settings`, `POST /api/v1/admin/settings/reset`, `POST /api/v1/admin/settings/llm/test`, dan tambahkan 1 kartu ringkas **Pemakaian Token LLM** (`GET /api/v1/admin/usage/llm`). Hapus label `UI Extension` setelah terhubung live.
