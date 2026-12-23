# Schema Database: CampusGrow-in

Satu database `PostgreSQL + pgvector` untuk satu kampus (migrasi disimpan di `db/migrations/`). Ini rancangan SQL, bukan migrasi yang sudah dijalankan. Sesuaikan dimensi `vector(768)` dengan `EMBEDDING_DIM` sebelum membuat migrasi pertama; seluruh vektor yang dibandingkan harus memakai model dan versi yang sama.

### Skema Alternatif Hybrid Search Rp0

Retrieval tetap cepat meski `embedding IS NULL` berkat kolom native PostgreSQL `search_tsv tsvector` dan indeks GIN. Dengan `EMBEDDING_ENABLED=false`, pencarian memakai `tsvector` tanpa biaya embedding; saat `EMBEDDING_ENABLED=true`, pencarian otomatis dapat memakai Hybrid (`tsvector` + `pgvector`).

## Keputusan Normalisasi

- **Dinormalisasi (3NF)**:
  - `study_programs` — mencegah inkonsistensi nama prodi/jenjang (`"TI"` vs `"Teknik Informatika"`) di `students` dan `lecturers`.
  - `crawl_sources` — master sumber crawler/platform berikut status run terakhir.
  - `crawl_seen_urls` — cache keputusan URL hasil pencarian crawler agar URL yang sama tidak di-fetch dan diproses LLM berulang kali.
- **Sengaja tetap `text[]` (tanpa tabel many-to-many)**: `interests`, `skills`, `tags`, dan `expertise`. Pencarian memakai `pgvector` + filter array PostgreSQL tanpa katalog taksonomi kaku.

---

## 1. Schema Inti V1 (Pilot)

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE study_programs (
  id smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  code text UNIQUE NOT NULL,
  name text NOT NULL,
  faculty text NOT NULL,
  education_level text NOT NULL CHECK (education_level IN ('D3', 'D4', 'S1', 'S2', 'S3', 'Profesi'))
);

CREATE TABLE users (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email text UNIQUE NOT NULL,
  password_hash text,
  role text NOT NULL CHECK (role IN ('student', 'lecturer', 'stakeholder', 'admin_cdc')),
  is_active boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE students (
  user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  nim text UNIQUE NOT NULL,
  full_name text NOT NULL,
  study_program_id smallint NOT NULL REFERENCES study_programs(id),
  semester integer NOT NULL CHECK (semester BETWEEN 1 AND 16),
  academic_status text NOT NULL DEFAULT 'active'
    CHECK (academic_status IN ('active', 'leave', 'graduated', 'inactive')),
  interests text[] NOT NULL DEFAULT '{}',
  skills text[] NOT NULL DEFAULT '{}',
  experiences text,
  open_to_discovery boolean NOT NULL DEFAULT false,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE crawl_sources (
  id smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  slug text UNIQUE NOT NULL,
  name text NOT NULL,
  target_type text NOT NULL CHECK (target_type IN ('job', 'competition')),
  adapter_type text NOT NULL CHECK (adapter_type IN ('search_api', 'json_api', 'rss', 'html_scraper', 'manual')),
  base_url text,
  is_enabled boolean NOT NULL DEFAULT true,
  last_run_at timestamptz,
  last_status text CHECK (last_status IN ('ok', 'partial_error', 'failed')),
  last_error text
);

CREATE TABLE crawl_seen_urls (
  url_hash text PRIMARY KEY,
  canonical_url text UNIQUE NOT NULL,
  source_id smallint REFERENCES crawl_sources(id) ON DELETE SET NULL,
  target_type text NOT NULL CHECK (target_type IN ('job', 'competition')),
  search_keyword text,
  decision text NOT NULL CHECK (decision IN (
    'pending',
    'accepted',
    'needs_review',
    'rejected_expired',
    'rejected_ineligible',
    'rejected_not_opportunity',
    'fetch_failed'
  )),
  rejection_reason text,
  first_seen_at timestamptz NOT NULL DEFAULT now(),
  checked_at timestamptz
);

CREATE TABLE jobs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  source_id smallint REFERENCES crawl_sources(id) ON DELETE SET NULL,
  external_id text,
  platform_origin text NOT NULL,
  kind text NOT NULL CHECK (kind IN ('job', 'internship')),
  source_url text NOT NULL UNIQUE,
  application_url text NOT NULL,
  title text NOT NULL,
  company text NOT NULL,
  location text,
  work_mode text CHECK (work_mode IN ('onsite', 'remote', 'hybrid')),
  tags text[] NOT NULL DEFAULT '{}',
  content text NOT NULL,
  content_hash text NOT NULL,
  embedding vector(768),
  search_tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', coalesce(title, '') || ' ' || coalesce(company, '') || ' ' || coalesce(location, '') || ' ' || coalesce(content, ''))) STORED,
  status text NOT NULL DEFAULT 'published' CHECK (status IN ('draft', 'published', 'archived')),
  posted_at timestamptz,
  valid_until timestamptz NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (source_id, external_id)
);

CREATE INDEX jobs_published_until ON jobs (valid_until) WHERE status = 'published';
CREATE INDEX jobs_search_tsv_idx ON jobs USING GIN (search_tsv) WHERE status = 'published';

CREATE TABLE competitions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  source_id smallint REFERENCES crawl_sources(id) ON DELETE SET NULL,
  source_url text NOT NULL UNIQUE,
  registration_url text,
  title text NOT NULL,
  organizer text,
  category text NOT NULL DEFAULT 'umum' CHECK (category IN (
    'teknologi', 'bisnis', 'riset_kti', 'desain_media',
    'sains_teknik', 'sosial_humaniora', 'umum'
  )),
  team_mode text CHECK (team_mode IN ('individual', 'team', 'both')),
  tags text[] NOT NULL DEFAULT '{}',
  fee_text text,
  prize_text text,
  content text NOT NULL,
  eligibility text,
  eligibility_quote text,
  campus_eligible boolean NOT NULL DEFAULT false,
  ai_confidence numeric(3,2) CHECK (ai_confidence IS NULL OR (ai_confidence >= 0 AND ai_confidence <= 1)),
  discovered_keyword text,
  poster_url text,
  guidebook_url text,
  opens_at timestamptz,
  deadline_at timestamptz,
  content_hash text NOT NULL,
  embedding vector(768),
  search_tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', coalesce(title, '') || ' ' || coalesce(organizer, '') || ' ' || coalesce(category, '') || ' ' || coalesce(eligibility, '') || ' ' || coalesce(content, ''))) STORED,
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'published', 'rejected', 'archived')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CHECK (opens_at IS NULL OR deadline_at IS NULL OR opens_at < deadline_at),
  CHECK (status <> 'published' OR (
    campus_eligible
    AND NULLIF(btrim(eligibility), '') IS NOT NULL
    AND COALESCE(registration_url, source_url) IS NOT NULL
    AND deadline_at IS NOT NULL
  ))
);

CREATE INDEX competitions_published_deadline ON competitions (deadline_at) WHERE status = 'published';
CREATE INDEX competitions_search_tsv_idx ON competitions USING GIN (search_tsv) WHERE status = 'published';

CREATE TABLE whatsapp_broadcasts (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  competition_id uuid NOT NULL UNIQUE REFERENCES competitions(id) ON DELETE CASCADE,
  target_group_id text NOT NULL,
  delivery_mode text NOT NULL DEFAULT 'manual' CHECK (delivery_mode IN ('bot', 'manual')),
  status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'sending', 'sent', 'failed', 'skipped')),
  rendered_message text NOT NULL,
  provider_message_id text,
  attempt_count smallint NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
  last_error text,
  scheduled_at timestamptz NOT NULL DEFAULT now(),
  sent_at timestamptz,
  sent_by uuid REFERENCES users(id) ON DELETE SET NULL,
  updated_at timestamptz NOT NULL DEFAULT now(),
  CHECK (status <> 'sent' OR sent_at IS NOT NULL)
);

CREATE INDEX wa_broadcasts_queue ON whatsapp_broadcasts (scheduled_at) WHERE status = 'queued';
```

### Catatan Penting Schema V1

- **`users`**: `password_hash` dipakai untuk login lokal akun dummy/admin; `is_active` default `false` (akun seed `student` & `admin_cdc` diset `true`, sementara `stakeholder` V2 menunggu aktivasi admin).
- **`students`**: field akademik (`nim`, `full_name`, `study_program_id`, `semester`, `academic_status`) bersifat read-only dari sisi mahasiswa. Saat ini diisi seed data dummy lokal (belum ada API SIAKAD eksternal).
- **`crawl_seen_urls`**: `url_hash` menyimpan SHA-256 dari `canonical_url`. AI Crawler memeriksa tabel ini sebelum fetch/ekstraksi agar tidak membuang kuota API maupun token LLM pada URL yang sudah pernah diproses/ditolak.
- **`jobs`**:
  - `platform_origin` menyimpan nama platform asal listing (mis. `'linkedin'`, `'jobstreet'`, `'glints'`, `'kalibrr'`, `'dealls'`, `'karirhub'`, `'cdc'`).
  - `content_hash` menyimpan SHA-256 dari `title + content`. Embedding hanya dibuat ulang jika `content_hash` berubah.
  - Query aktif: `status = 'published' AND valid_until > now()`.
- **`competitions`**:
  - `status` membedakan `'draft'` (hasil AI kurang yakin / quick-paste admin), `'published'` (tayang), `'rejected'` (tidak layak/bukan lomba), dan `'archived'` (usang/dinonaktifkan).
  - `eligibility_quote` menyimpan kutipan asli syarat dari sumber; `ai_confidence` dan `discovered_keyword` membantu kurasi dan evaluasi efektivitas keyword.
  - `opens_at` boleh `NULL` karena banyak penyelenggara tidak mencantumkan tanggal buka.
  - Query lomba aktif: `status = 'published' AND campus_eligible AND (opens_at IS NULL OR opens_at <= now()) AND deadline_at > now()`.
  - Upsert dari crawler tidak boleh mengubah baris yang sudah `'archived'` atau `'rejected'` kembali menjadi `'published'` secara otomatis.
- **`whatsapp_broadcasts`**:
  - Satu baris per `competition_id` (`UNIQUE`).
  - `delivery_mode = 'manual'` untuk salin/kirim oleh admin (set `sent_by` & `sent_at` saat ditandai terkirim); `delivery_mode = 'bot'` untuk worker otomatis.
  - Detail alur state machine dan template ada di [crawler-dan-wa.md](crawler-dan-wa.md).

---

## 2. Ekstensi V2 (Dosen, Talent Discovery & Stakeholder)

Tambahkan migrasi ini saat fitur V2 diaktifkan:

```sql
CREATE TABLE lecturers (
  user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  campus_staff_id text UNIQUE NOT NULL,
  full_name text NOT NULL,
  study_program_id smallint REFERENCES study_programs(id),
  expertise text[] NOT NULL DEFAULT '{}',
  experiences text,
  discovery_summary text,
  discovery_embedding vector(768),
  open_to_supervision boolean NOT NULL DEFAULT false,
  updated_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE students
  ADD COLUMN open_to_research boolean NOT NULL DEFAULT false,
  ADD COLUMN open_to_competition boolean NOT NULL DEFAULT false,
  ADD COLUMN open_to_work boolean NOT NULL DEFAULT false,
  ADD COLUMN discovery_summary text,
  ADD COLUMN discovery_embedding vector(768);

CREATE TABLE audit_events (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  actor_id uuid REFERENCES users(id) ON DELETE SET NULL,
  action text NOT NULL,
  subject_id uuid,
  created_at timestamptz NOT NULL DEFAULT now()
);
```

- `discovery_summary` mahasiswa (untuk `stakeholder`) tidak boleh memuat nama, NIM, email, kontak, tautan personal, nilai, atau CV mentah; disaring sebelum disimpan & di-embed.
- Perubahan `discovery_summary` menginvalidasi `discovery_embedding` lama.
- `audit_events` mencatat perubahan akses stakeholder, opt-in, dan pencarian talenta sensitif tanpa menyalin profil mentah atau transkrip chat.

---

## 3. Strategi Seed Data Dummy (`db/seeds/`)

Karena belum ada integrasi ke SIAKAD/sistem eksternal kampus, siapkan file SQL/skrip seed di `db/seeds/` berisi:
- **5–8 `study_programs`** lintas fakultas (mis. Teknik Informatika, Sistem Informasi, Manajemen, Ilmu Komunikasi, Hukum, Teknik Industri).
- **1 akun `admin_cdc`** aktif untuk pengujian panel admin & broadcast.
- **20–30 akun `students` dummy** dengan variasi `interests`, `skills`, dan `experiences` (termasuk 2–3 profil kosong untuk menguji *cold-start* Feed/AI Chat).
- **Daftar awal `crawl_sources`**: aktifkan sumber Rp0 (`karirhub`, `cdc-rss`, `public-jsonld`, `ddg-lomba-free`, `aggregator-lomba`, `admin-manual`) dengan `is_enabled = true`; siapkan sumber berbayar (`serper-jobs`, `serper-lomba`) dengan `is_enabled = false`.

---

## 4. Uji Singkat Constraint SQL

Jalankan setelah migrasi V1 pada database uji. Blok dibatalkan (`ROLLBACK`) agar tidak meninggalkan data uji.

```postgresql
BEGIN;
DO $$
DECLARE
  comp_id uuid;
  draft_id uuid;
BEGIN
  -- 1. Draft lomba tanpa deadline_at boleh tersimpan
  INSERT INTO competitions (source_url, title, content, content_hash, status)
  VALUES ('https://example.test/draft', 'Draft Uji', 'Konten uji', 'hash-draft', 'draft')
  RETURNING id INTO draft_id;

  -- 2. Publish lomba tanpa bukti kelayakan kampus harus gagal
  BEGIN
    UPDATE competitions
    SET status = 'published'
    WHERE id = draft_id;
    RAISE EXCEPTION 'Lomba tanpa bukti kampus lolos published';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  -- 3. Lomba valid dengan opens_at = NULL boleh published
  INSERT INTO competitions (source_url, registration_url, title, content, content_hash,
                            status, opens_at, deadline_at, campus_eligible, eligibility)
  VALUES ('https://example.test/eligible', 'https://example.test/apply',
          'Lomba Uji Valid', 'Konten valid', 'hash-valid',
          'published', NULL, now() + interval '7 days', true,
          'Terbuka untuk mahasiswa aktif semua perguruan tinggi')
  RETURNING id INTO comp_id;

  -- 4. whatsapp_broadcasts dengan status = 'sent' tanpa sent_at harus gagal
  BEGIN
    INSERT INTO whatsapp_broadcasts (competition_id, target_group_id, status, rendered_message)
    VALUES (comp_id, 'group-test', 'sent', 'Pesan uji');
    RAISE EXCEPTION 'Broadcast sent tanpa sent_at lolos';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  -- 5. Reservasi broadcast ganda untuk competition_id sama harus tertolak
  INSERT INTO whatsapp_broadcasts (competition_id, target_group_id, status, rendered_message)
  VALUES (comp_id, 'group-test', 'queued', 'Pesan uji');
  INSERT INTO whatsapp_broadcasts (competition_id, target_group_id, status, rendered_message)
  VALUES (comp_id, 'group-test', 'queued', 'Pesan uji')
  ON CONFLICT (competition_id) DO NOTHING;
  IF FOUND THEN
    RAISE EXCEPTION 'Reservasi broadcast ganda lolos';
  END IF;
END $$;
ROLLBACK;
```
