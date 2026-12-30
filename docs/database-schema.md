# Schema Database CampusGrow-in

Database tunggal PostgreSQL dengan ekstensi pgvector dan 12 tabel inti (migrasi `001` & `002`), ditambah rancangan 4 tabel operasional migrasi `003` (`crawler_schedulers`, `crawl_jobs`, `system_settings`, `llm_usage_logs`) di Bagian 3 di bawah. Bagian 1 mendokumentasikan schema saat ini sesuai `db/migrations/001_init_v1.sql` dan `db/migrations/002_add_playwright_adapter.sql` (`'playwright'` pada `crawl_sources.adapter_type`, dengan seed default di `db/seeds/002_seed_default_job_sources.sql`). Tabel `academic_master` menyimpan identitas akademik dan email kampus untuk validasi klaim akun sebelum `users` dibuat; profil mahasiswa/dosen menaut ke record master via `claimed_by_user_id`. Guest tetap stateless dan tidak masuk `chat_sessions`. Vektor memakai dimensi 768 yang harus sama dengan `EMBEDDING_DIM`. Kolom array `interests`, `skills`, `tags`, dan `expertise` sengaja berupa `text[]`; entitas program studi dan sumber crawler dinormalisasi.

## Bagian 1 — Schema Inti (MVP)

```sql
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE study_programs (
  id smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  code text UNIQUE NOT NULL,
  name text NOT NULL,
  faculty text NOT NULL,
  education_level text NOT NULL CHECK (education_level IN ('D3','D4','S1','S2','S3','Profesi'))
);

CREATE TABLE users (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email text UNIQUE NOT NULL,
  password_hash text NOT NULL,
  role text NOT NULL CHECK (role IN ('student','lecturer','stakeholder','admin_cdc')),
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
  academic_status text NOT NULL DEFAULT 'active' CHECK (academic_status IN ('active','leave','graduated','inactive')),
  interests text[] NOT NULL DEFAULT '{}',
  skills text[] NOT NULL DEFAULT '{}',
  profile_items jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(profile_items) = 'array'),
  whatsapp_contact text,
  show_whatsapp_to_public boolean NOT NULL DEFAULT false,
  open_to_discovery boolean NOT NULL DEFAULT false,
  profile_hash text,
  profile_embedding vector(768),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE lecturers (
  user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  campus_staff_id text UNIQUE NOT NULL,
  full_name text NOT NULL,
  study_program_id smallint REFERENCES study_programs(id),
  expertise text[] NOT NULL DEFAULT '{}',
  profile_items jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(profile_items) = 'array'),
  whatsapp_contact text,
  show_whatsapp_to_public boolean NOT NULL DEFAULT false,
  open_to_supervision boolean NOT NULL DEFAULT false,
  profile_hash text,
  profile_embedding vector(768),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE academic_master (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  role text NOT NULL CHECK (role IN ('student','lecturer')),
  academic_id text UNIQUE NOT NULL,
  campus_email text UNIQUE NOT NULL,
  full_name text NOT NULL,
  department text NOT NULL,
  cohort_year integer,
  claimed_by_user_id uuid UNIQUE REFERENCES users(id) ON DELETE SET NULL,
  claimed_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE crawl_sources (
  id smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  slug text UNIQUE NOT NULL,
  name text NOT NULL,
  target_type text NOT NULL CHECK (target_type IN ('job','competition')),
  adapter_type text NOT NULL CHECK (adapter_type IN ('search_api','json_api','rss','html_scraper','playwright','manual')),
  base_url text,
  is_enabled boolean NOT NULL DEFAULT true,
  last_run_at timestamptz,
  last_status text CHECK (last_status IN ('ok','partial_error','failed')),
  last_error text
);

CREATE TABLE crawl_seen_urls (
  url_hash text PRIMARY KEY,
  canonical_url text UNIQUE NOT NULL,
  source_id smallint REFERENCES crawl_sources(id) ON DELETE SET NULL,
  target_type text NOT NULL CHECK (target_type IN ('job','competition')),
  search_keyword text,
  decision text NOT NULL CHECK (decision IN ('pending','accepted','needs_review','rejected_expired','rejected_ineligible','rejected_not_opportunity','fetch_failed')),
  rejection_reason text,
  first_seen_at timestamptz NOT NULL DEFAULT now(),
  checked_at timestamptz
);

CREATE TABLE jobs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  source_id smallint REFERENCES crawl_sources(id) ON DELETE SET NULL,
  external_id text,
  platform_origin text NOT NULL,
  kind text NOT NULL CHECK (kind IN ('job','internship')),
  source_url text NOT NULL UNIQUE,
  application_url text NOT NULL,
  title text NOT NULL,
  company text NOT NULL,
  location text,
  work_mode text CHECK (work_mode IN ('onsite','remote','hybrid')),
  tags text[] NOT NULL DEFAULT '{}',
  content text NOT NULL,
  content_hash text NOT NULL,
  embedding vector(768),
  search_tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', coalesce(title,'') || ' ' || coalesce(company,'') || ' ' || coalesce(location,'') || ' ' || coalesce(content,''))) STORED,
  status text NOT NULL DEFAULT 'published' CHECK (status IN ('draft','published','archived')),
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
  category text NOT NULL DEFAULT 'umum' CHECK (category IN ('teknologi','bisnis','riset_kti','desain_media','sains_teknik','sosial_humaniora','umum')),
  team_mode text CHECK (team_mode IN ('individual','team','both')),
  tags text[] NOT NULL DEFAULT '{}',
  fee_text text,
  prize_text text,
  content text NOT NULL,
  eligibility text,
  eligibility_quote text,
  campus_eligible boolean NOT NULL DEFAULT false,
  ai_confidence numeric(3,2) CHECK (ai_confidence IS NULL OR ai_confidence BETWEEN 0 AND 1),
  discovered_keyword text,
  poster_url text,
  guidebook_url text,
  opens_at timestamptz,
  deadline_at timestamptz,
  content_hash text NOT NULL,
  embedding vector(768),
  search_tsv tsvector GENERATED ALWAYS AS (to_tsvector('simple', coalesce(title,'') || ' ' || coalesce(organizer,'') || ' ' || coalesce(category,'') || ' ' || coalesce(eligibility,'') || ' ' || coalesce(content,''))) STORED,
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published','rejected','archived')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  CHECK (opens_at IS NULL OR deadline_at IS NULL OR opens_at < deadline_at),
  CHECK (status <> 'published' OR (campus_eligible AND NULLIF(btrim(eligibility),'') IS NOT NULL AND COALESCE(registration_url,source_url) IS NOT NULL AND deadline_at IS NOT NULL))
);
CREATE INDEX competitions_published_deadline ON competitions (deadline_at) WHERE status = 'published';
CREATE INDEX competitions_search_tsv_idx ON competitions USING GIN (search_tsv) WHERE status = 'published';

CREATE TABLE whatsapp_broadcasts (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  competition_id uuid NOT NULL UNIQUE REFERENCES competitions(id) ON DELETE CASCADE,
  target_group_id text NOT NULL,
  delivery_mode text NOT NULL DEFAULT 'manual' CHECK (delivery_mode IN ('bot','manual')),
  status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','sending','sent','failed','skipped')),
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

CREATE TABLE chat_sessions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title text NOT NULL DEFAULT 'Obrolan Baru',
  messages jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(messages) = 'array'),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_chat_sessions_user_updated ON chat_sessions(user_id, updated_at DESC);

CREATE TABLE agent_pending_actions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  action_type text NOT NULL CHECK (action_type IN ('update_profile')),
  proposed_payload jsonb NOT NULL,
  summary text NOT NULL,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected','expired')),
  created_at timestamptz NOT NULL DEFAULT now(),
  resolved_at timestamptz,
  CHECK (status = 'pending' OR resolved_at IS NOT NULL)
);
```

`competitions.status='published'` wajib memiliki eligibility non-kosong, kelayakan kampus, URL daftar/sumber, dan deadline. `opens_at` boleh null. `whatsapp_broadcasts.competition_id` unik sehingga tiap lomba memiliki paling banyak satu broadcast. Perubahan profil yang diusulkan tetap di `agent_pending_actions` sampai pemilik menyetujui. `academic_master.claimed_by_user_id` unik dan `ON DELETE SET NULL`; `role` pada master dibatasi `('student','lecturer')` dan tidak dipercaya dari client saat klaim. `whatsapp_contact` pada `students`/`lecturers` hanya tampil ke guest/publik jika `show_whatsapp_to_public=true`. `profile_items` pada kedua profil berbentuk array objek `{id, type, title, organization, period, description, project_url?, attachment_url?, attachment_label?}`; `type` adalah `experience|project|achievement|publication`. Bukti opsional berupa file sertifikat/PDF atau URL proyek/DOI/Google Scholar menempel pada item yang sama. Proyeksi guest tidak menyertakan `profile_items`; pencarian terautentikasi/AI hanya mengutip item sesuai izin dan `open_to_discovery`.

## Bagian 2 — Ekstensi Pasca-Kompetisi (Produksi Kampus)

Produksi dapat menambahkan `audit_events` untuk mencatat aktor, jenis tindakan, subjek, dan waktu tanpa menyalin isi profil atau transkrip chat. Integrasi SIAKAD hanya dilakukan setelah ada API resmi, izin, dan pemetaan field yang disepakati; MVP memakai seed sintetis dan tidak mengklaim sinkronisasi SIAKAD.

## Bagian 3 — Seed Data Dummy (`db/seeds/`)

Gunakan data sintetis untuk `study_programs`, `academic_master`, `users`, `students`, dan `lecturers`: profil beragam, beberapa profil kosong untuk cold-start, beberapa `open_to_discovery=true` dengan item `profile_items` berisi project/publication dan bukti opsional, dan WhatsApp publik nonaktif secara default (`show_whatsapp_to_public=false`). Semua akun mahasiswa/dosen demo yang aktif memiliki baris `academic_master` terkait dengan `claimed_by_user_id` terisi dan `users.is_active=true`; tambahkan minimal 1 mahasiswa dummy dan 1 dosen dummy di `academic_master` yang belum diklaim (`claimed_by_user_id=NULL`) untuk demo alur klaim akun. Sertakan dosen dengan `open_to_supervision=true`, satu stakeholder demo aktif dan satu menunggu persetujuan, akun `admin_cdc`, serta sumber awal `crawl_sources`. Jangan gunakan data pribadi nyata atau password default massal.

Master akademik (`academic_master`) menyimpan identitas akademik (`academic_id`) dan email kampus (`campus_email`) untuk validasi klaim sebelum `users` dibuat. Profil mahasiswa/dosen menaut ke record master via `claimed_by_user_id`; validasi produksi dapat mengganti sumber tabel dummy dengan API SIAKAD/SSO tanpa mengubah alur UI.

## Bagian 4 — Uji Singkat Constraint SQL

Jalankan pada database uji setelah schema dibuat. Blok transaksi di-rollback dan tidak meninggalkan data.

```sql
BEGIN;
DO $$
DECLARE
  c uuid;
  a uuid;
BEGIN
  INSERT INTO competitions (source_url,title,content,content_hash,status)
  VALUES ('https://example.test/draft','Draft','Konten','h1','draft') RETURNING id INTO c;
  BEGIN
    UPDATE competitions SET status='published' WHERE id=c;
    RAISE EXCEPTION 'Draft tidak valid lolos publish';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  INSERT INTO competitions (source_url,registration_url,title,content,content_hash,status,campus_eligible,eligibility,deadline_at)
  VALUES ('https://example.test/valid','https://example.test/apply','Valid','Konten','h2','published',true,'Mahasiswa aktif',now()+interval '7 days') RETURNING id INTO c;
  BEGIN
    INSERT INTO whatsapp_broadcasts (competition_id,target_group_id,status,rendered_message)
    VALUES (c,'demo','sent','Pesan');
    RAISE EXCEPTION 'sent tanpa sent_at lolos';
  EXCEPTION WHEN check_violation THEN NULL;
  END;
  INSERT INTO whatsapp_broadcasts (competition_id,target_group_id,rendered_message) VALUES (c,'demo','Pesan');
  BEGIN
    INSERT INTO whatsapp_broadcasts (competition_id,target_group_id,rendered_message) VALUES (c,'demo','Duplikat');
    RAISE EXCEPTION 'Broadcast duplikat lolos';
  EXCEPTION WHEN unique_violation THEN NULL;
  END;

  INSERT INTO users (email,password_hash,role,is_active) VALUES ('test@example.test','x','student',true) RETURNING id INTO a;
  BEGIN
    INSERT INTO chat_sessions (user_id,messages) VALUES (a,'{}'::jsonb);
    RAISE EXCEPTION 'chat_sessions menerima messages non-array';
  EXCEPTION WHEN check_violation THEN NULL;
  END;
  INSERT INTO agent_pending_actions (user_id,action_type,proposed_payload,summary,status,resolved_at)
  VALUES (a,'update_profile','{}','Uji','approved',NULL);
  RAISE EXCEPTION 'Action resolved tanpa resolved_at lolos';
  EXCEPTION WHEN check_violation THEN NULL;
  INSERT INTO chat_sessions (user_id) VALUES (a);
  DELETE FROM users WHERE id = a;
  IF EXISTS (SELECT 1 FROM chat_sessions WHERE user_id = a) THEN
    RAISE EXCEPTION 'chat_sessions tidak terhapus cascade';
  END IF;
END $$;

DO $$
DECLARE
  u uuid;
BEGIN
  -- academic_master: role CHECK melarang nilai di luar ('student','lecturer')
  BEGIN
    INSERT INTO academic_master (role, academic_id, campus_email, full_name, department)
    VALUES ('stakeholder','BADID','bad@example.test','X','Y');
    RAISE EXCEPTION 'academic_master.role CHECK lolos untuk stakeholder';
  EXCEPTION WHEN check_violation THEN NULL;
  END;

  -- academic_master: academic_id unik
  INSERT INTO academic_master (role, academic_id, campus_email, full_name, department)
  VALUES ('student','AMID-1','am1@example.test','Amir Dummy','Fakultas Teknik') RETURNING id INTO u;
  BEGIN
    INSERT INTO academic_master (role, academic_id, campus_email, full_name, department)
    VALUES ('student','AMID-1','am1b@example.test','Budi Dummy','Fakultas Teknik');
    RAISE EXCEPTION 'academic_master.academic_id duplikat lolos';
  EXCEPTION WHEN unique_violation THEN NULL;
  END;

  -- academic_master: campus_email unik
  BEGIN
    INSERT INTO academic_master (role, academic_id, campus_email, full_name, department)
    VALUES ('lecturer','AMID-2','am1@example.test','Citra Dummy','Fakultas Teknik');
    RAISE EXCEPTION 'academic_master.campus_email duplikat lolos';
  EXCEPTION WHEN unique_violation THEN NULL;
  END;

  -- academic_master: claimed_by_user_id unik (satu user hanya mengklaim satu master)
  INSERT INTO users (email,password_hash,role,is_active) VALUES ('claimer@example.test','x','student',true) RETURNING id INTO u;
  UPDATE academic_master SET claimed_by_user_id = u, claimed_at = now() WHERE academic_id = 'AMID-1';
  BEGIN
    INSERT INTO academic_master (role, academic_id, campus_email, full_name, department, claimed_by_user_id, claimed_at)
    VALUES ('student','AMID-3','am3@example.test','Dewi Dummy','Fakultas Teknik', u, now());
    RAISE EXCEPTION 'academic_master.claimed_by_user_id duplikat lolos';
  EXCEPTION WHEN unique_violation THEN NULL;
  END;

  -- academic_master: claimed_by_user_id REFERENCES users(id) ON DELETE SET NULL
  DELETE FROM users WHERE id = u;
  SELECT claimed_by_user_id INTO u FROM academic_master WHERE academic_id = 'AMID-1';
  IF u IS NOT NULL THEN
    RAISE EXCEPTION 'ON DELETE SET NULL pada academic_master.claimed_by_user_id tidak berjalan';
  END IF;
END $$;

DO $$
DECLARE
  s uuid;
  l uuid;
  b boolean;
BEGIN
  -- students: show_whatsapp_to_public default false
  INSERT INTO users (email,password_hash,role,is_active) VALUES ('wa-student@example.test','x','student',true) RETURNING id INTO s;
  INSERT INTO students (user_id, nim, full_name, study_program_id, semester)
  SELECT s, 'DUMMYWA1', 'WA Test Mhs', p.id, 5 FROM study_programs p WHERE p.code = 'IF-S1' LIMIT 1;
  SELECT show_whatsapp_to_public INTO b FROM students WHERE user_id = s;
  IF b IS DISTINCT FROM false THEN
    RAISE EXCEPTION 'students.show_whatsapp_to_public default bukan false';
  END IF;

  -- lecturers: show_whatsapp_to_public default false
  INSERT INTO users (email,password_hash,role,is_active) VALUES ('wa-lecturer@example.test','x','lecturer',true) RETURNING id INTO l;
  INSERT INTO lecturers (user_id, campus_staff_id, full_name)
  VALUES (l, 'DUMMYWA-L1', 'WA Test Dosen');
  SELECT show_whatsapp_to_public INTO b FROM lecturers WHERE user_id = l;
  IF b IS DISTINCT FROM false THEN
    RAISE EXCEPTION 'lecturers.show_whatsapp_to_public default bukan false';
  END IF;
END $$;
ROLLBACK;
```

## Bagian 3 — Rancangan Migrasi `003` (Scheduler, Pengaturan Admin & Pemakaian Token)

Acuan skema untuk implementasi `db/migrations/003_add_admin_ops.sql` agar backend dan engine tidak perlu menebak nama kolom:

```sql
CREATE TABLE crawler_schedulers (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  target_type text NOT NULL CHECK (target_type IN ('job','competition')),
  source_slug text REFERENCES crawl_sources(slug) ON DELETE SET NULL,
  keywords text[] NOT NULL DEFAULT '{}',
  limit_per_source integer NOT NULL DEFAULT 10 CHECK (limit_per_source BETWEEN 1 AND 100),
  interval_minutes integer NOT NULL DEFAULT 360 CHECK (interval_minutes >= 15),
  is_enabled boolean NOT NULL DEFAULT false,
  next_run_at timestamptz,
  last_run_at timestamptz,
  created_by uuid REFERENCES users(id) ON DELETE SET NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE crawl_jobs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  scheduler_id uuid REFERENCES crawler_schedulers(id) ON DELETE SET NULL,
  name text NOT NULL,
  target_type text NOT NULL CHECK (target_type IN ('job','competition')),
  source_slug text REFERENCES crawl_sources(slug) ON DELETE SET NULL,
  keywords text[] NOT NULL DEFAULT '{}',
  limit_per_source integer NOT NULL DEFAULT 10,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','running','completed','failed','cancelled')),
  cancel_requested boolean NOT NULL DEFAULT false,
  progress_done integer NOT NULL DEFAULT 0,
  progress_total integer NOT NULL DEFAULT 0,
  summary_json jsonb NOT NULL DEFAULT '{}'::jsonb,
  error_message text,
  triggered_by uuid REFERENCES users(id) ON DELETE SET NULL,
  started_at timestamptz,
  finished_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_crawl_jobs_status_created ON crawl_jobs(status, created_at);

CREATE TABLE system_settings (
  id smallint PRIMARY KEY DEFAULT 1 CHECK (id = 1),
  llm_base_url text,
  llm_model text,
  llm_api_key_encrypted text,
  llm_api_key_hint text,
  llm_timeout_seconds integer CHECK (llm_timeout_seconds BETWEEN 5 AND 180),
  auto_publish_threshold numeric(3,2) CHECK (auto_publish_threshold BETWEEN 0.50 AND 1.00),
  wa_require_approval boolean,
  wa_delivery_mode text CHECK (wa_delivery_mode IN ('manual','bot')),
  crawler_max_items_per_run integer CHECK (crawler_max_items_per_run BETWEEN 1 AND 100),
  updated_by uuid REFERENCES users(id) ON DELETE SET NULL,
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE llm_usage_logs (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  feature text NOT NULL CHECK (feature IN ('chat','crawler_competition','crawler_job','embedding','test')),
  model text NOT NULL,
  prompt_tokens integer NOT NULL DEFAULT 0,
  completion_tokens integer NOT NULL DEFAULT 0,
  total_tokens integer NOT NULL DEFAULT 0,
  status text NOT NULL CHECK (status IN ('ok','error')),
  error_message text,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_llm_usage_logs_created ON llm_usage_logs(created_at DESC);
```
