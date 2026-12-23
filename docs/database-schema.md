# Schema Database CampusGrow-in

Database tunggal PostgreSQL dengan ekstensi pgvector. SQL berikut adalah rancangan schema inti; migrasi disimpan di `db/migrations/`. Vektor memakai dimensi 768 yang harus sama dengan `EMBEDDING_DIM`. Kolom array `interests`, `skills`, `tags`, dan `expertise` sengaja berupa `text[]`; entitas program studi dan sumber crawler dinormalisasi.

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
  experiences text,
  portfolio_links jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(portfolio_links) = 'array'),
  certificates jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(certificates) = 'array'),
  public_contact text,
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
  experiences text,
  public_contact text,
  open_to_supervision boolean NOT NULL DEFAULT false,
  profile_hash text,
  profile_embedding vector(768),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE crawl_sources (
  id smallint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  slug text UNIQUE NOT NULL,
  name text NOT NULL,
  target_type text NOT NULL CHECK (target_type IN ('job','competition')),
  adapter_type text NOT NULL CHECK (adapter_type IN ('search_api','json_api','rss','html_scraper','manual')),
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

`competitions.status='published'` wajib memiliki eligibility non-kosong, kelayakan kampus, URL daftar/sumber, dan deadline. `opens_at` boleh null. `whatsapp_broadcasts.competition_id` unik sehingga tiap lomba memiliki paling banyak satu broadcast. Perubahan profil yang diusulkan tetap di `agent_pending_actions` sampai pemilik menyetujui.

## Bagian 2 — Ekstensi Pasca-Kompetisi (Produksi Kampus)

Produksi dapat menambahkan `audit_events` untuk mencatat aktor, jenis tindakan, subjek, dan waktu tanpa menyalin isi profil atau transkrip chat. Integrasi SIAKAD hanya dilakukan setelah ada API resmi, izin, dan pemetaan field yang disepakati; MVP memakai seed sintetis dan tidak mengklaim sinkronisasi SIAKAD.

## Bagian 3 — Seed Data Dummy (`db/seeds/`)

Gunakan data sintetis untuk `study_programs`, `users`, dan `students`: profil beragam, beberapa profil kosong untuk cold-start, dan beberapa `open_to_discovery=true` dengan portfolio links serta certificates. Sertakan dosen dengan `open_to_supervision=true`, satu stakeholder demo aktif dan satu menunggu persetujuan, akun `admin_cdc`, serta sumber awal `crawl_sources`. Jangan gunakan data pribadi nyata.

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
  INSERT INTO agent_pending_actions (user_id,action_type,proposed_payload,summary,status,resolved_at)
  VALUES (a,'update_profile','{}','Uji','approved',NULL);
  RAISE EXCEPTION 'Action resolved tanpa resolved_at lolos';
EXCEPTION WHEN check_violation THEN NULL;
END $$;
ROLLBACK;
```
